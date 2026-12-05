(function () {
    var mapElement = document.getElementById('panel-editar-mapa');
    var dataElement = document.getElementById('edificios-data');
    var latInput = document.querySelector('input[name="lat"]');
    var lonInput = document.querySelector('input[name="lon"]');
    var edificioSelect = document.querySelector('select[name="edificio"]');
    var pisosSpan = document.querySelector('[data-pisos]');
    if (!mapElement || !dataElement || !latInput || !lonInput || !window.L) return;

    var geojson = JSON.parse(dataElement.textContent);
    var lat = Number(latInput.value);
    var lon = Number(lonInput.value);
    var map = window.L.map(mapElement, { zoomControl: true }).setView([lat || -17.7833, lon || -63.1821], 17);
    var mapasBaseEl = document.getElementById('mapas-base');
    var mapasBase = mapasBaseEl ? JSON.parse(mapasBaseEl.textContent) : {};
    var cfgCalles = mapasBase.calles || {};
    if (cfgCalles.url) {
        window.L.tileLayer(cfgCalles.url, {
            maxZoom: Number(cfgCalles.zoom_max) || 19,
            attribution: cfgCalles.atribucion || ''
        }).addTo(map);
    }

    var edificios = window.L.geoJSON(geojson, {
        style: function (feature) {
            var seleccionado = edificioSelect && feature.properties.codigo === edificioSelect.value;
            return {
                color: seleccionado ? 'var(--color-acento)' : 'var(--mapa-edificio-borde)',
                fillColor: 'var(--mapa-edificio)',
                weight: seleccionado ? 2.5 : 1.5,
                fillOpacity: seleccionado ? 0.35 : 0.16
            };
        }
    }).addTo(map);
    var bounds = edificios.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [20, 20], maxZoom: 18 });

    var marker = window.L.marker([lat, lon], { draggable: true }).addTo(map);
    var warning = document.getElementById('panel-ubicacion-alerta');
    var lineaAlerta = null;

    function edificioSeleccionado() {
        if (!edificioSelect || !edificioSelect.value) return null;
        return geojson.features.find(function (feature) {
            return feature.properties.codigo === edificioSelect.value;
        }) || null;
    }

    function actualizarPisos() {
        if (!pisosSpan) return;
        var feature = edificioSeleccionado();
        pisosSpan.textContent = feature && feature.properties.pisos ? feature.properties.pisos : 1;
    }

    function puntoEnAnillo(punto, anillo) {
        var x = punto[0], y = punto[1], dentro = false;
        for (var i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
            var xi = anillo[i][0], yi = anillo[i][1];
            var xj = anillo[j][0], yj = anillo[j][1];
            var intersecta = ((yi > y) !== (yj > y)) &&
                (x < (xj - xi) * (y - yi) / ((yj - yi) || 1) + xi);
            if (intersecta) dentro = !dentro;
        }
        return dentro;
    }

    function puntoEnEdificio(punto, feature) {
        var geometria = feature.geometry;
        if (!geometria) return false;
        var coordenadas = geometria.type === 'Polygon' ? [geometria.coordinates] : geometria.coordinates;
        for (var i = 0; i < coordenadas.length; i++) {
            if (puntoEnAnillo(punto, coordenadas[i][0])) return true;
        }
        return false;
    }

    function puntoMasCercano(latitud, longitud, feature) {
        var geometria = feature.geometry;
        if (!geometria) return null;
        var coordenadas = geometria.type === 'Polygon' ? [geometria.coordinates] : geometria.coordinates;
        var mejor = null;
        var menorDist = Infinity;
        for (var i = 0; i < coordenadas.length; i++) {
            var anillo = coordenadas[i][0];
            for (var k = 0; k < anillo.length; k++) {
                var vLat = anillo[k][1];
                var vLon = anillo[k][0];
                var d = map.distance([latitud, longitud], [vLat, vLon]);
                if (d < menorDist) {
                    menorDist = d;
                    mejor = [vLat, vLon];
                }
            }
        }
        return mejor;
    }

    function actualizar(latitud, longitud) {
        latInput.value = Number(latitud).toFixed(6);
        lonInput.value = Number(longitud).toFixed(6);
        var seleccionado = edificioSeleccionado();
        var fuera = false;
        if (seleccionado) {
            fuera = !puntoEnEdificio([Number(longitud), Number(latitud)], seleccionado);
        } else if (geojson.features.length > 0) {
            fuera = !geojson.features.some(function (feature) {
                return puntoEnEdificio([Number(longitud), Number(latitud)], feature);
            });
        }
        if (lineaAlerta) {
            map.removeLayer(lineaAlerta);
            lineaAlerta = null;
        }
        if (fuera && seleccionado) {
            var destino = puntoMasCercano(latitud, longitud, seleccionado);
            if (destino) {
                lineaAlerta = window.L.polyline(
                    [[Number(latitud), Number(longitud)], destino],
                    { color: 'var(--color-error)', weight: 2.5, dashArray: '6 5' }
                ).addTo(map);
            }
        }
        if (warning) {
            warning.hidden = !fuera;
            warning.textContent = fuera ? 'El punto está fuera del edificio seleccionado.' : '';
        }
    }

    if (edificioSelect) {
        edificioSelect.addEventListener('change', function () {
            actualizarPisos();
            edificios.setStyle(function (feature) {
                var seleccionado = feature.properties.codigo === edificioSelect.value;
                return {
                    color: seleccionado ? 'var(--color-acento)' : 'var(--mapa-edificio-borde)',
                    fillColor: 'var(--mapa-edificio)',
                    weight: seleccionado ? 2.5 : 1.5,
                    fillOpacity: seleccionado ? 0.35 : 0.16
                };
            });
            var pos = marker.getLatLng();
            actualizar(pos.lat, pos.lng);
        });
    }

    marker.on('dragend', function () {
        var punto = marker.getLatLng();
        actualizar(punto.lat, punto.lng);
    });
    map.on('click', function (evento) {
        marker.setLatLng(evento.latlng);
        actualizar(evento.latlng.lat, evento.latlng.lng);
    });
    actualizarPisos();
    actualizar(lat, lon);

    var formulario = document.querySelector('.editar-formulario');
    if (formulario) formulario.addEventListener('submit', function () {
        var boton = formulario.querySelector('button[type="submit"]');
        if (boton) {
            boton.disabled = true;
            boton.textContent = 'Guardando…';
        }
    });
}());
