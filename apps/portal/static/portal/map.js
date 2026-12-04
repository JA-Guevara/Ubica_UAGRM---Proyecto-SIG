(function () {
    const mapElement = document.getElementById('office-map');
    const dataElement = document.getElementById('office-map-data');
    if (!mapElement || !dataElement) return;

    if (!window.L) {
        const status = document.createElement('p');
        status.className = 'map-load-error';
        status.textContent = 'No se pudo cargar el mapa. Comprueba tu conexión a internet e inténtalo nuevamente.';
        mapElement.appendChild(status);
        return;
    }

    const offices = JSON.parse(dataElement.textContent);
    const map = window.L.map(mapElement, { zoomControl: false, scrollWheelZoom: false })
        .setView([-17.7833, -63.1821], 16);
    const tileOptions = {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    };
    const tileUrl = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
    const darkTiles = window.L.tileLayer(tileUrl, Object.assign({ className: 'map-tiles-dark' }, tileOptions));
    const lightTiles = window.L.tileLayer(tileUrl, tileOptions);
    let isDark = true;
    let userMarker = null;
    darkTiles.addTo(map);

    const colors = ['#8bb8ff', '#e77b9c', '#5f91de', '#bc5275', '#b6d0ff', '#f0a3b8'];
    const categoryColors = new Map();
    const markers = new Map();
    const bounds = [];
    const categoryFor = function (office) {
        return office.category || 'Sin área asignada';
    };
    const colorFor = function (category) {
        if (!categoryColors.has(category)) {
            categoryColors.set(category, colors[categoryColors.size % colors.length]);
        }
        return categoryColors.get(category);
    };

    offices.forEach(function (office) {
        const latitude = Number(office.latitude);
        const longitude = Number(office.longitude);
        if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return;

        const markerColor = colorFor(categoryFor(office));
        const marker = window.L.circleMarker([latitude, longitude], {
            radius: 9,
            color: '#ffffff',
            weight: 3,
            fillColor: markerColor,
            fillOpacity: 1,
        }).addTo(map);
        const popup = document.createElement('div');
        popup.className = 'map-popup';
        const title = document.createElement('strong');
        title.textContent = office.name;
        popup.appendChild(title);
        if (office.category) {
            const category = document.createElement('span');
            category.textContent = office.category;
            popup.appendChild(category);
        }
        if (office.address) {
            const address = document.createElement('small');
            address.textContent = office.address;
            popup.appendChild(address);
        }
        if (office.description) {
            const description = document.createElement('small');
            description.textContent = office.description;
            popup.appendChild(description);
        }
        marker.bindPopup(popup);
        markers.set(String(office.id), marker);
        bounds.push([latitude, longitude]);
    });

    if (bounds.length > 1) {
        map.fitBounds(bounds, { paddingTopLeft: [430, 50], paddingBottomRight: [310, 50], maxZoom: 17 });
    } else if (bounds.length === 1) {
        map.setView(bounds[0], 17);
    }

    document.querySelectorAll('[data-office-card]').forEach(function (card) {
        const category = card.dataset.category || 'Sin área asignada';
        const markerColor = colorFor(category);
        const mark = card.querySelector('[data-office-mark]');
        if (mark) mark.style.setProperty('--office-color', markerColor);

        card.addEventListener('click', function () {
            const marker = markers.get(card.dataset.officeId);
            if (!marker) return;
            map.setView(marker.getLatLng(), 18, { animate: true });
            marker.openPopup();
        });
    });

    const search = document.getElementById('office-search');
    const noSearchResults = document.getElementById('no-search-results');
    if (search) {
        search.addEventListener('input', function () {
            const query = search.value.trim().toLocaleLowerCase();
            let visibleCount = 0;
            document.querySelectorAll('[data-office-card]').forEach(function (card) {
                const searchable = [
                    card.dataset.name,
                    card.dataset.category,
                    card.dataset.address,
                ].join(' ').toLocaleLowerCase();
                const visible = searchable.includes(query);
                const marker = markers.get(card.dataset.officeId);
                card.hidden = !visible;
                if (visible) {
                    visibleCount += 1;
                    if (marker) marker.addTo(map);
                } else if (marker) {
                    map.removeLayer(marker);
                }
            });
            if (noSearchResults) noSearchResults.hidden = query.length === 0 || visibleCount !== 0;
        });
    }

    document.querySelectorAll('[data-panel-tab]').forEach(function (tab) {
        tab.addEventListener('click', function () {
            document.querySelectorAll('[data-panel-tab]').forEach(function (otherTab) {
                const selected = otherTab === tab;
                otherTab.classList.toggle('is-active', selected);
                otherTab.setAttribute('aria-selected', String(selected));
            });
            document.querySelectorAll('[data-panel-pane]').forEach(function (pane) {
                pane.hidden = pane.id !== tab.dataset.panelTab;
            });
        });
    });

    const locationStatus = document.getElementById('location-status');
    const locateButtons = [
        document.getElementById('locate-me'),
        document.getElementById('locate-map'),
    ].filter(Boolean);

    function locateUser() {
        if (!navigator.geolocation) {
            if (locationStatus) locationStatus.textContent = 'Este navegador no permite compartir la ubicación.';
            return;
        }
        if (offices.length === 0) {
            if (locationStatus) locationStatus.textContent = 'Todavía no hay oficinas publicadas para calcular distancias.';
            return;
        }
        if (locationStatus) locationStatus.textContent = 'Buscando tu ubicación…';

        navigator.geolocation.getCurrentPosition(function (position) {
            const userLocation = [
                position.coords.latitude,
                position.coords.longitude,
            ];
            if (userMarker) map.removeLayer(userMarker);
            userMarker = window.L.circleMarker(userLocation, {
                radius: 8,
                color: '#ffffff',
                weight: 3,
                fillColor: '#4388ff',
                fillOpacity: 1,
            }).addTo(map).bindPopup('Tu ubicación');
            map.setView(userLocation, 17, { animate: true });
            userMarker.openPopup();

            const nearest = offices.reduce(function (closest, office) {
                const distance = map.distance(userLocation, [
                    Number(office.latitude),
                    Number(office.longitude),
                ]);
                return !closest || distance < closest.distance
                    ? { office: office, distance: distance }
                    : closest;
            }, null);
            if (locationStatus && nearest) {
                const distance = nearest.distance < 1000
                    ? `${Math.round(nearest.distance)} m`
                    : `${(nearest.distance / 1000).toFixed(1)} km`;
                locationStatus.textContent = `La oficina más cercana es ${nearest.office.name}, a ${distance} en línea recta.`;
            }
        }, function () {
            if (locationStatus) {
                locationStatus.textContent = 'No se pudo obtener tu ubicación. Revisa los permisos del navegador.';
            }
        }, { enableHighAccuracy: true, timeout: 10000 });
    }

    locateButtons.forEach(function (button) {
        button.addEventListener('click', locateUser);
    });

    const zoomIn = document.getElementById('zoom-in');
    const zoomOut = document.getElementById('zoom-out');
    if (zoomIn) zoomIn.addEventListener('click', function () { map.zoomIn(); });
    if (zoomOut) zoomOut.addEventListener('click', function () { map.zoomOut(); });

    const basemapToggle = document.getElementById('basemap-toggle');
    if (basemapToggle) {
        basemapToggle.addEventListener('click', function () {
            isDark = !isDark;
            if (isDark) {
                map.removeLayer(lightTiles);
                darkTiles.addTo(map);
            } else {
                map.removeLayer(darkTiles);
                lightTiles.addTo(map);
            }
            basemapToggle.setAttribute('aria-pressed', String(!isDark));
            basemapToggle.title = isDark ? 'Cambiar a mapa claro' : 'Cambiar a mapa oscuro';
        });
    }

    const legend = document.getElementById('legend-items');
    if (legend) {
        categoryColors.forEach(function (color, category) {
            const row = document.createElement('div');
            row.className = 'legend-item';
            const dot = document.createElement('span');
            dot.style.setProperty('--office-color', color);
            const label = document.createElement('span');
            label.textContent = category;
            row.append(dot, label);
            legend.appendChild(row);
        });
        if (categoryColors.size === 0) {
            const empty = document.createElement('span');
            empty.className = 'legend-empty';
            empty.textContent = 'Aún no hay oficinas publicadas';
            legend.appendChild(empty);
        }
    }

    const legendToggle = document.getElementById('legend-toggle');
    const legendContent = document.getElementById('legend-content');
    if (legendToggle && legendContent) {
        legendToggle.addEventListener('click', function () {
            const expanded = legendToggle.getAttribute('aria-expanded') === 'true';
            legendToggle.setAttribute('aria-expanded', String(!expanded));
            legendContent.hidden = expanded;
        });
    }
})();
