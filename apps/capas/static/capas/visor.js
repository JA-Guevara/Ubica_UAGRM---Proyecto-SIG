(function () {
    "use strict";

    var app = document.getElementById("visor-app");
    var mapaEl = document.getElementById("visor-mapa");
    if (!app || !mapaEl || !window.L) return;

    var puedeEditar = app.dataset.puedeEditar === "true";
    var esAdmin = app.dataset.esAdmin === "true";
    var capasInicial = JSON.parse(document.getElementById("visor-capas-inicial").textContent || "[]");
    var mapasBase = JSON.parse(document.getElementById("mapas-base").textContent || "{}");

    function getCookie(nombre) {
        var match = document.cookie.match(new RegExp("(?:^|; )" + nombre + "=([^;]*)"));
        if (match) return decodeURIComponent(match[1]);
        if (nombre === "csrftoken") {
            var el = document.getElementById("csrf-token-input");
            if (el && el.value) return el.value;
        }
        return "";
    }

    function postJson(url, cuerpo) {
        return fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCookie("csrftoken"),
            },
            body: JSON.stringify(cuerpo),
        }).then(function (r) {
            return r.json().then(function (d) {
                if (!r.ok) throw new Error(d.error || "Error en la operación.");
                return d;
            });
        });
    }

    function avisar(texto, esError) {
        var banner = document.getElementById("visor-banner");
        if (!banner) return;
        banner.hidden = false;
        banner.textContent = texto;
        banner.style.color = esError ? "var(--color-error)" : "var(--color-acento)";
    }

    var mapa = window.L.map(mapaEl, { zoomControl: true }).setView([-17.78, -63.185], 16);
    window.L.control.scale({ imperial: false, metric: true, position: "bottomleft" }).addTo(mapa);
    var cfgCalles = mapasBase.calles || {};
    var cfgSatelite = mapasBase.satelite || cfgCalles;
    var layerCalles = cfgCalles.url
        ? window.L.tileLayer(cfgCalles.url, { maxZoom: Number(cfgCalles.zoom_max) || 19, attribution: cfgCalles.atribucion || "" }).addTo(mapa)
        : null;
    var layerSat = cfgSatelite.url
        ? window.L.tileLayer(cfgSatelite.url, { maxZoom: Number(cfgSatelite.zoom_max) || 19, attribution: cfgSatelite.atribucion || "" })
        : null;
    var baseActiva = layerCalles;

    var mapaWrap = document.getElementById("visor-mapa-wrap");
    document.querySelectorAll("[data-base]").forEach(function (btn) {
        var key = btn.dataset.base;
        if (mapasBase[key] && mapasBase[key].nombre) btn.textContent = mapasBase[key].nombre;
        btn.addEventListener("click", function () {
            document.querySelectorAll("[data-base]").forEach(function (b) { b.classList.toggle("is-active", b === btn); });
            if (mapaWrap) mapaWrap.classList.toggle("mapa-modo-calles", key !== "satelite");
            if (baseActiva) mapa.removeLayer(baseActiva);
            baseActiva = key === "satelite" ? layerSat : layerCalles;
            if (baseActiva) baseActiva.addTo(mapa);
        });
    });

    function latLonAUtm20S(lat, lon) {
        var a = 6378137.0, f = 1 / 298.257223563, k0 = 0.9996;
        var e2 = f * (2 - f), ep2 = e2 / (1 - e2);
        var phi = lat * Math.PI / 180, lam = lon * Math.PI / 180, lam0 = -63.0 * Math.PI / 180;
        var sPhi = Math.sin(phi), cPhi = Math.cos(phi), tPhi = Math.tan(phi);
        var N = a / Math.sqrt(1 - e2 * sPhi * sPhi);
        var T = tPhi * tPhi, C = ep2 * cPhi * cPhi, A = cPhi * (lam - lam0);
        var M = a * (
            (1 - e2 / 4 - 3 * e2 * e2 / 64 - 5 * e2 * e2 * e2 / 256) * phi
            - (3 * e2 / 8 + 3 * e2 * e2 / 32 + 45 * e2 * e2 * e2 / 1024) * Math.sin(2 * phi)
            + (15 * e2 * e2 / 256 + 45 * e2 * e2 * e2 / 1024) * Math.sin(4 * phi)
            - (35 * e2 * e2 * e2 / 3072) * Math.sin(6 * phi)
        );
        var este = k0 * N * (A + (1 - T + C) * Math.pow(A, 3) / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * Math.pow(A, 5) / 120) + 500000.0;
        var norte = k0 * (M + N * tPhi * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * Math.pow(A, 4) / 24 + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * Math.pow(A, 6) / 720));
        if (lat < 0) norte += 10000000.0;
        return { este: este, norte: norte };
    }

    function actualizarBarraCoordsWgs84(lat, lon) {
        var c = document.getElementById("visor-coords");
        if (!c) return;
        var utm = latLonAUtm20S(lat, lon);
        c.textContent = "WGS 84 (EPSG:4326): " + lat.toFixed(6) + "°, " + lon.toFixed(6)
            + "° | UTM 20S: E " + utm.este.toFixed(1) + ", N " + utm.norte.toFixed(1);
    }

    mapa.on("mousemove", function (e) {
        actualizarBarraCoordsWgs84(e.latlng.lat, e.latlng.lng);
    });
    actualizarBarraCoordsWgs84(mapa.getCenter().lat, mapa.getCenter().lng);

    var capaGrillaWgs84 = window.L.layerGroup().addTo(mapa);

    var estado = {
        capas: capasInicial,
        datos: {},       // key -> FeatureCollection
        leaflet: {},     // key -> L.GeoJSON
        seleccion: {},   // key -> Set(ids)
        opacidad: {},    // key -> 0.1..1
        etiquetasPerm: {}, // key -> bool
        calor: {},       // key -> bool
        capasCalor: {},  // key -> L.Layer
        identificar: true,
        grillaWgs84: true,
        modoBuffer: false,
        modoMasCercana: false,
        ultimoCentroBuffer: null,
        modoMedir: null,
        modoRutaAB: false,
        puntosRutaAB: [],
        tablaSoloSel: false,
        tablaOrdenCol: "",
        tablaOrdenAsc: true,
        editando: false,
        pendientes: [],  // {tipo: 'crear'|'geom'|'eliminar', capa, id, geometry, atributos, layer}
    };

    var capaCampusOverlay = null;
    var campusEl = document.getElementById("visor-campus-data");
    if (campusEl) {
        try {
            var campusFc = JSON.parse(campusEl.textContent || "{}");
            if (campusFc && campusFc.features && campusFc.features.length) {
                capaCampusOverlay = window.L.geoJSON(campusFc, {
                    interactive: false,
                    style: {
                        color: "#8f1629",
                        weight: 2.5,
                        dashArray: "8 5",
                        fillColor: "#143560",
                        fillOpacity: 0.06,
                    },
                }).addTo(mapa);
            }
        } catch (e) {}
    }

    var capaBufferOverlay = window.L.layerGroup().addTo(mapa);
    var capaMedicion = window.L.layerGroup().addTo(mapa);
    var capaGeoOverlay = window.L.layerGroup().addTo(mapa);
    var capaRutaOverlay = window.L.layerGroup().addTo(mapa);
    var capaXyOverlay = window.L.layerGroup().addTo(mapa);
    var puntosMedir = [];

    function dibujarGrillaWgs84() {
        capaGrillaWgs84.clearLayers();
        if (!estado.grillaWgs84) return;
        var b = mapa.getBounds();
        var z = mapa.getZoom();
        var step = z >= 17 ? 0.001 : (z === 16 ? 0.002 : (z >= 14 ? 0.005 : (z >= 12 ? 0.02 : 0.1)));
        var s = b.getSouth(), n = b.getNorth(), w = b.getWest(), e = b.getEast();
        var latSpan = n - s, lonSpan = e - w;
        var latStart = Math.ceil(s / step) * step;
        var lonStart = Math.ceil(w / step) * step;
        var count = 0;
        for (var lat = latStart; lat <= n && count < 24; lat += step, count++) {
            var latFix = Number(lat.toFixed(6));
            window.L.polyline([[latFix, w], [latFix, e]], {
                color: "#143560", weight: 1, opacity: 0.25, dashArray: "4 4", interactive: false,
            }).addTo(capaGrillaWgs84);
            window.L.marker([latFix, w + lonSpan * 0.015], {
                interactive: false,
                icon: window.L.divIcon({
                    className: "wgs84-tick-label",
                    html: latFix.toFixed(4) + "°",
                    iconSize: null,
                }),
            }).addTo(capaGrillaWgs84);
        }
        count = 0;
        for (var lon = lonStart; lon <= e && count < 24; lon += step, count++) {
            var lonFix = Number(lon.toFixed(6));
            window.L.polyline([[s, lonFix], [n, lonFix]], {
                color: "#143560", weight: 1, opacity: 0.25, dashArray: "4 4", interactive: false,
            }).addTo(capaGrillaWgs84);
            window.L.marker([n - latSpan * 0.11, lonFix], {
                interactive: false,
                icon: window.L.divIcon({
                    className: "wgs84-tick-label",
                    html: lonFix.toFixed(4) + "°",
                    iconSize: null,
                }),
            }).addTo(capaGrillaWgs84);
        }
    }
    mapa.on("moveend zoomend", dibujarGrillaWgs84);
    dibujarGrillaWgs84();

    function crearCapaCalorCanvas(fc) {
        var puntos = [];
        (fc.features || []).forEach(function (f) {
            if (!f.geometry) return;
            var g = f.geometry;
            if (g.type === "Point" && Array.isArray(g.coordinates)) {
                puntos.push([g.coordinates[1], g.coordinates[0]]);
            } else if (f.properties && f.properties.lat && f.properties.lon) {
                puntos.push([f.properties.lat, f.properties.lon]);
            }
        });
        var HeatLayer = window.L.Layer.extend({
            onAdd: function (map) {
                this._map = map;
                var canvas = document.createElement("canvas");
                canvas.style.position = "absolute";
                canvas.style.top = "0";
                canvas.style.left = "0";
                canvas.style.pointerEvents = "none";
                this._canvas = canvas;
                map.getPanes().overlayPane.appendChild(canvas);
                map.on("moveend zoomend viewreset", this._redraw, this);
                this._redraw();
            },
            onRemove: function (map) {
                if (this._canvas && this._canvas.parentNode) this._canvas.parentNode.removeChild(this._canvas);
                map.off("moveend zoomend viewreset", this._redraw, this);
            },
            _redraw: function () {
                if (!this._map || !this._canvas) return;
                var sz = this._map.getSize();
                var topLeft = this._map.containerPointToLayerPoint([0, 0]);
                window.L.DomUtil.setPosition(this._canvas, topLeft);
                this._canvas.width = sz.x;
                this._canvas.height = sz.y;
                var ctx = this._canvas.getContext("2d");
                ctx.clearRect(0, 0, sz.x, sz.y);
                var radio = 34;
                puntos.forEach(function (ll) {
                    var pt = this._map.latLngToContainerPoint(ll);
                    if (pt.x < -radio || pt.y < -radio || pt.x > sz.x + radio || pt.y > sz.y + radio) return;
                    var grad = ctx.createRadialGradient(pt.x, pt.y, 2, pt.x, pt.y, radio);
                    grad.addColorStop(0, "rgba(185, 28, 45, 0.72)");
                    grad.addColorStop(0.5, "rgba(217, 119, 6, 0.40)");
                    grad.addColorStop(1, "rgba(20, 53, 96, 0)");
                    ctx.fillStyle = grad;
                    ctx.beginPath();
                    ctx.arc(pt.x, pt.y, radio, 0, Math.PI * 2);
                    ctx.fill();
                }, this);
            }
        });
        return new HeatLayer();
    }

    function colorParaFeature(meta, feat) {
        var props = feat.properties || {};
        var sim = meta.simbologia || {};
        if (sim.modo === "categoria" && sim.campo && sim.colores) {
            var val = String(props[sim.campo] || "");
            if (sim.colores[val]) return sim.colores[val];
        }
        return props.color || sim.color || "#1F6FEB";
    }

    function urlGoogleMaps(lat, lon) {
        return "https://www.google.com/maps/dir/?api=1&destination="
            + encodeURIComponent(Number(lat).toFixed(6) + "," + Number(lon).toFixed(6));
    }

    function centroDeFeature(feat) {
        if (!feat) return null;
        var p = feat.properties || {};
        if (p.lat !== undefined && p.lon !== undefined && p.lat !== null && p.lon !== null) {
            return { lat: Number(p.lat), lng: Number(p.lon) };
        }
        if (feat.geometry) {
            if (feat.geometry.type === "Point" && Array.isArray(feat.geometry.coordinates)) {
                return { lat: Number(feat.geometry.coordinates[1]), lng: Number(feat.geometry.coordinates[0]) };
            }
            var b = window.L.geoJSON(feat).getBounds();
            if (b && b.isValid()) return b.getCenter();
        }
        return null;
    }

    function abrirFicha(meta, feat) {
        var dlg = document.getElementById("dlg-ficha");
        var tit = document.getElementById("dlg-ficha-titulo");
        var body = document.getElementById("dlg-ficha-body");
        var link = document.getElementById("dlg-ficha-enlace");
        var editLink = document.getElementById("dlg-ficha-editar");
        if (!dlg || !body) return;
        var props = feat.properties || {};
        var etiquetas = {};
        (meta.campos || []).forEach(function (c) { etiquetas[c.nombre] = c.etiqueta || c.nombre; });
        tit.textContent = (props.nombre || props.codigo || meta.nombre) + " (" + meta.nombre + ")";
        body.replaceChildren();
        Object.keys(props).forEach(function (k) {
            if (k === "color" || k === "url_ficha" || k === "grupo_id" || k === "id") return;
            var row = document.createElement("div");
            row.className = "ficha-detalle-row";
            var b = document.createElement("strong");
            b.textContent = etiquetas[k] || k;
            var s = document.createElement("span");
            var val = props[k];
            s.textContent = (val === null || val === undefined || val === "") ? "—" : (Array.isArray(val) ? val.join(", ") : String(val));
            row.appendChild(b);
            row.appendChild(s);
            body.appendChild(row);
        });

        // Si es edificio, mostrar oficinas contenidas en ese edificio (estilo SIG_appweb)
        if (meta.key === "sys:edificios" && props.codigo && estado.datos["sys:ambientes"]) {
            var ofEd = (estado.datos["sys:ambientes"].features || []).filter(function (a) {
                return a.properties && a.properties.edificio === props.codigo;
            });
            var rowEd = document.createElement("div");
            rowEd.className = "ficha-detalle-row";
            var lblEd = document.createElement("strong");
            lblEd.textContent = "Oficinas (" + ofEd.length + ")";
            var listEd = document.createElement("div");
            listEd.style.display = "flex";
            listEd.style.flexWrap = "wrap";
            listEd.style.gap = "6px";
            if (!ofEd.length) {
                var spVacio = document.createElement("span");
                spVacio.textContent = "Sin oficinas publicadas en este edificio";
                listEd.appendChild(spVacio);
            } else {
                var ambMeta = estado.capas.find(function (c) { return c.key === "sys:ambientes"; });
                ofEd.forEach(function (ofFeat) {
                    var btnOf = document.createElement("button");
                    btnOf.type = "button";
                    btnOf.className = "btn-mini";
                    btnOf.textContent = ofFeat.properties.nombre + " (P" + (ofFeat.properties.piso ?? 0) + ")";
                    btnOf.addEventListener("click", function () {
                        if (ofFeat.properties.lat && ofFeat.properties.lon) {
                            mapa.flyTo([ofFeat.properties.lat, ofFeat.properties.lon], 18);
                        }
                        if (ambMeta) abrirFicha(ambMeta, ofFeat);
                    });
                    listEd.appendChild(btnOf);
                });
            }
            rowEd.appendChild(lblEd);
            rowEd.appendChild(listEd);
            body.appendChild(rowEd);
        }

        if (props.url_ficha) {
            link.href = props.url_ficha;
            link.hidden = false;
        } else {
            link.hidden = true;
        }
        var gmapsLink = document.getElementById("dlg-ficha-gmaps");
        if (gmapsLink) {
            var centro = centroDeFeature(feat);
            if (centro && !Number.isNaN(centro.lat) && !Number.isNaN(centro.lng)) {
                gmapsLink.href = urlGoogleMaps(centro.lat, centro.lng);
                gmapsLink.hidden = false;
            } else {
                gmapsLink.hidden = true;
            }
        }
        if (editLink) {
            if (puedeEditar && meta.key === "sys:ambientes" && props.codigo) {
                editLink.href = "/panel/ambientes/" + encodeURIComponent(props.codigo) + "/editar/";
                editLink.hidden = false;
            } else {
                editLink.hidden = true;
            }
        }
        var editInlineBox = document.getElementById("dlg-ficha-edit-inline");
        var editInlineBtn = document.getElementById("dlg-ficha-editar-inline-btn");
        if (editInlineBox && editInlineBtn) {
            editInlineBox.hidden = true;
            editInlineBox.replaceChildren();
            if (puedeEditar && (!meta.es_sistema || meta.key === "sys:puntos" || meta.key === "sys:areas" || meta.key === "sys:vias")) {
                editInlineBtn.hidden = false;
                editInlineBtn.onclick = function () {
                    editInlineBox.replaceChildren();
                    editInlineBox.hidden = false;
                    var camposEdit = (meta.campos || []).filter(function (c) {
                        return c.nombre !== "area_m2" && c.nombre !== "longitud_m" && c.nombre !== "codigo";
                    });
                    var inputsMap = {};
                    camposEdit.forEach(function (c) {
                        var lbl = document.createElement("label");
                        lbl.className = "campo-etiqueta";
                        lbl.textContent = c.etiqueta || c.nombre;
                        var inp = document.createElement("input");
                        inp.className = "campo";
                        inp.type = (c.tipo === "entero" || c.tipo === "decimal") ? "number" : "text";
                        inp.step = "any";
                        inp.value = (props[c.nombre] !== null && props[c.nombre] !== undefined) ? String(props[c.nombre]) : "";
                        lbl.appendChild(inp);
                        editInlineBox.appendChild(lbl);
                        inputsMap[c.nombre] = inp;
                    });
                    var guardarBtn = document.createElement("button");
                    guardarBtn.type = "button";
                    guardarBtn.className = "btn btn--primario btn--sm";
                    guardarBtn.textContent = "Guardar atributos";
                    guardarBtn.addEventListener("click", function () {
                        var cambios = {};
                        Object.keys(inputsMap).forEach(function (k) { cambios[k] = inputsMap[k].value; });
                        postJson("/api/sig/capas/" + encodeURIComponent(meta.key) + "/entidades/" + feat.id + "/editar/", {
                            atributos: cambios
                        }).then(function (resp) {
                            editInlineBox.hidden = true;
                            cargarCapa(meta.key);
                            if (resp && resp.feature) abrirFicha(meta, resp.feature);
                            avisar("Atributos actualizados en PostGIS.");
                        }).catch(function (err) { avisar(err.message, true); });
                    });
                    editInlineBox.appendChild(guardarBtn);
                };
            } else {
                editInlineBtn.hidden = true;
            }
        }
        dlg.showModal();
    }

    function renderCapaEnMapa(key) {
        var meta = estado.capas.find(function (c) { return c.key === key; });
        if (!meta) return;
        if (estado.leaflet[key]) {
            mapa.removeLayer(estado.leaflet[key]);
            delete estado.leaflet[key];
        }
        if (estado.capasCalor[key]) {
            mapa.removeLayer(estado.capasCalor[key]);
            delete estado.capasCalor[key];
        }
        if (!meta.visible) return;
        var fc = estado.datos[key];
        if (!fc || !fc.features) return;

        var selSet = estado.seleccion[key] || new Set();
        var sim = meta.simbologia || {};
        var campoEtiq = sim.campo_etiqueta || "";
        var opacidad = estado.opacidad[key] !== undefined ? Number(estado.opacidad[key]) : 1;
        var etiqPerm = Boolean(estado.etiquetasPerm[key]);

        if (estado.calor[key] && meta.tipo_geometria === "Point") {
            estado.capasCalor[key] = crearCapaCalorCanvas(fc).addTo(mapa);
        }

        var layer = window.L.geoJSON(fc, {
            pointToLayer: function (feat, latlng) {
                var seleccionado = selSet.has(feat.id);
                var c = colorParaFeature(meta, feat);
                return window.L.circleMarker(latlng, {
                    radius: seleccionado ? 10 : 7,
                    color: seleccionado ? "#D7B76B" : "#ffffff",
                    weight: seleccionado ? 3 : 2,
                    opacity: opacidad,
                    fillColor: c,
                    fillOpacity: Math.max(0.08, 0.95 * opacidad),
                });
            },
            style: function (feat) {
                var seleccionado = selSet.has(feat.id);
                var c = colorParaFeature(meta, feat);
                return {
                    color: seleccionado ? "#D7B76B" : c,
                    weight: seleccionado ? 4 : (meta.tipo_geometria === "LineString" ? 3 : 2),
                    opacity: opacidad,
                    fillColor: c,
                    fillOpacity: Math.max(0.05, (seleccionado ? 0.55 : 0.25) * opacidad),
                };
            },
            onEachFeature: function (feat, lyr) {
                lyr.feature = feat;
                lyr._capaKey = key;
                var txtEtiq = (campoEtiq && feat.properties && feat.properties[campoEtiq])
                    ? String(feat.properties[campoEtiq])
                    : (feat.properties && (feat.properties.nombre || feat.properties.codigo || ""));
                if (txtEtiq) {
                    lyr.bindTooltip(String(txtEtiq), {
                        direction: etiqPerm ? "center" : "top",
                        permanent: etiqPerm,
                        className: etiqPerm ? "etiqueta-capa-perm" : "",
                    });
                }
                lyr.on("click", function (ev) {
                    if (estado.modoBuffer || estado.modoMedir || estado.modoRutaAB || estado.editando) return;
                    window.L.DomEvent.stopPropagation(ev);
                    if (estado.identificar) abrirFicha(meta, feat);
                });
                if (estado.editando && lyr.pm && document.getElementById("edit-capa") && key === document.getElementById("edit-capa").value) {
                    lyr.pm.enable();
                    lyr.on("pm:edit", function () {
                        estado.pendientes.push({
                            tipo: "geom",
                            capa: key,
                            id: feat.id,
                            geometry: lyr.toGeoJSON().geometry,
                        });
                        actualizarPanelPendientes();
                    });
                }
            },
        });
        layer.addTo(mapa);
        estado.leaflet[key] = layer;
    }

    function actualizarEnlaceLayout() {
        var btn = document.getElementById("btn-abrir-layout");
        if (!btn) return;
        var visibles = estado.capas.filter(function (c) { return c.visible; }).map(function (c) { return c.key; });
        var b = mapa.getBounds();
        var bbox = [b.getWest().toFixed(5), b.getSouth().toFixed(5), b.getEast().toFixed(5), b.getNorth().toFixed(5)].join(",");
        btn.href = "/visor/layout/?capas=" + encodeURIComponent(visibles.join(",")) + "&bbox=" + encodeURIComponent(bbox);
    }

    function cargarCapa(key) {
        return fetch("/api/sig/capas/" + encodeURIComponent(key) + "/geojson/")
            .then(function (r) { return r.json(); })
            .then(function (fc) {
                estado.datos[key] = fc;
                if (fc && fc.capa) {
                    var i = estado.capas.findIndex(function (c) { return c.key === key; });
                    if (i >= 0) estado.capas[i] = fc.capa;
                }
                renderCapaEnMapa(key);
                renderListaCapas();
                llenarSelectores();
                renderLeyenda();
                if (document.getElementById("tabla-capa").value === key) renderTabla();
                actualizarEnlaceLayout();
                return fc;
            });
    }

    function capasVisiblesEnPanel() {
        return estado.capas.filter(function (c) {
            if (!puedeEditar && c.es_sistema && Number(c.total || 0) === 0) return false;
            return true;
        });
    }

    function renderLeyenda() {
        var cont = document.getElementById("visor-leyenda-items");
        if (!cont) return;
        cont.replaceChildren();
        capasVisiblesEnPanel().filter(function (c) { return c.visible && Number(c.total || 0) > 0; }).forEach(function (meta) {
            var sim = meta.simbologia || {};
            if (sim.modo === "categoria" && sim.colores && Object.keys(sim.colores).length) {
                Object.keys(sim.colores).forEach(function (cat) {
                    var row = document.createElement("div");
                    row.className = "leyenda-fila";
                    var sw = document.createElement("span");
                    sw.className = "capa-swatch";
                    sw.style.background = sim.colores[cat];
                    var txt = document.createElement("span");
                    txt.textContent = meta.nombre + " · " + cat;
                    row.appendChild(sw);
                    row.appendChild(txt);
                    cont.appendChild(row);
                });
            } else {
                var row = document.createElement("div");
                row.className = "leyenda-fila";
                var sw = document.createElement("span");
                sw.className = "capa-swatch";
                sw.style.background = sim.color || "#1F6FEB";
                var txt = document.createElement("span");
                txt.textContent = meta.nombre;
                row.appendChild(sw);
                row.appendChild(txt);
                cont.appendChild(row);
            }
        });
    }

    function llenarSelectores() {
        var todosSelects = [
            "attr-capa", "loc-objetivo", "loc-origen", "tabla-capa", "edit-capa",
            "geo-buf-capa", "geo-join-obj", "geo-int-in", "geo-ctr-capa",
        ];
        todosSelects.forEach(function (sid) {
            var sel = document.getElementById(sid);
            if (!sel) return;
            var previo = sel.value;
            sel.replaceChildren();
            capasVisiblesEnPanel().forEach(function (c) {
                var opt = document.createElement("option");
                opt.value = c.key;
                opt.textContent = c.nombre + " (" + (c.total || 0) + ")";
                sel.appendChild(opt);
            });
            if (previo && estado.capas.some(function (c) { return c.key === previo; })) sel.value = previo;
        });
        ["geo-join-pol", "geo-int-mask"].forEach(function (sid) {
            var sel = document.getElementById(sid);
            if (!sel) return;
            var previo = sel.value;
            sel.replaceChildren();
            capasVisiblesEnPanel().filter(function (c) { return c.tipo_geometria === "Polygon"; }).forEach(function (c) {
                var opt = document.createElement("option");
                opt.value = c.key;
                opt.textContent = c.nombre + " (" + (c.total || 0) + ")";
                sel.appendChild(opt);
            });
            if (previo && estado.capas.some(function (c) { return c.key === previo && c.tipo_geometria === "Polygon"; })) sel.value = previo;
        });
        var selBufCapa = document.getElementById("buffer-capa");
        if (selBufCapa) {
            var prevBuf = selBufCapa.value;
            selBufCapa.replaceChildren();
            var optTodas = document.createElement("option");
            optTodas.value = "";
            optTodas.textContent = "Todas las capas";
            selBufCapa.appendChild(optTodas);
            capasVisiblesEnPanel().forEach(function (c) {
                var opt = document.createElement("option");
                opt.value = c.key;
                opt.textContent = c.nombre + " (" + (c.total || 0) + ")";
                selBufCapa.appendChild(opt);
            });
            if (prevBuf && estado.capas.some(function (c) { return c.key === prevBuf; })) selBufCapa.value = prevBuf;
        }
        llenarSelectEdificios();
        actualizarCamposAtributos();
    }

    function llenarSelectEdificios() {
        var selEdif = document.getElementById("spatial-edif-list");
        if (!selEdif) return;
        var prev = selEdif.value;
        selEdif.replaceChildren();
        var optDef = document.createElement("option");
        optDef.value = "";
        optDef.textContent = "— Seleccionar edificio —";
        selEdif.appendChild(optDef);
        var fcEd = estado.datos["sys:edificios"];
        if (!fcEd || !fcEd.features) return;
        fcEd.features
            .slice()
            .sort(function (a, b) {
                var na = (a.properties && a.properties.nombre) || "";
                var nb = (b.properties && b.properties.nombre) || "";
                return na.localeCompare(nb, "es");
            })
            .forEach(function (f) {
                var p = f.properties || {};
                var opt = document.createElement("option");
                opt.value = String(f.id);
                opt.textContent = (p.nombre || "Edificio") + (p.codigo ? " (" + p.codigo + ")" : "");
                selEdif.appendChild(opt);
            });
        if (prev) selEdif.value = prev;
    }

    function actualizarCamposAtributos() {
        var key = document.getElementById("attr-capa").value;
        var campoSel = document.getElementById("attr-campo");
        if (!campoSel) return;
        campoSel.replaceChildren();
        var meta = estado.capas.find(function (c) { return c.key === key; });
        if (!meta) return;
        meta.campos.forEach(function (f) {
            var opt = document.createElement("option");
            opt.value = f.nombre;
            opt.textContent = f.etiqueta || f.nombre;
            campoSel.appendChild(opt);
        });
    }

    function renderListaCapas() {
        var cont = document.getElementById("visor-capas-lista");
        if (!cont) return;
        cont.replaceChildren();
        capasVisiblesEnPanel().forEach(function (meta) {
            var idx = estado.capas.indexOf(meta);
            var item = document.createElement("div");
            item.className = "capa-item";

            var cab = document.createElement("div");
            cab.className = "capa-item-cab";

            var lbl = document.createElement("label");
            lbl.className = "capa-item-titulo";
            var chk = document.createElement("input");
            chk.type = "checkbox";
            chk.checked = !!meta.visible;
            chk.addEventListener("change", function () {
                meta.visible = chk.checked;
                renderCapaEnMapa(meta.key);
                renderLeyenda();
                actualizarEnlaceLayout();
            });
            var sw = document.createElement("span");
            sw.className = "capa-swatch";
            sw.style.background = (meta.simbologia && meta.simbologia.color) || "#1F6FEB";
            var nombreSpan = document.createElement("span");
            var sufijoVacia = (meta.es_sistema && Number(meta.total || 0) === 0) ? " · vacía" : "";
            nombreSpan.textContent = meta.nombre + " (" + (meta.total || 0) + sufijoVacia + ")";
            lbl.appendChild(chk);
            lbl.appendChild(sw);
            lbl.appendChild(nombreSpan);
            cab.appendChild(lbl);

            if (esAdmin && !meta.es_sistema) {
                var estadoPill = document.createElement("span");
                estadoPill.className = meta.publicada ? "pill pill--publicado" : "pill pill--borrador";
                estadoPill.style.padding = "2px 7px";
                estadoPill.style.fontSize = "11px";
                estadoPill.textContent = meta.publicada ? "En Portal /" : "Solo Admin";
                cab.appendChild(estadoPill);
            }
            item.appendChild(cab);

            var acc = document.createElement("div");
            acc.className = "capa-item-acciones";

            function boton(texto, fn) {
                var b = document.createElement("button");
                b.type = "button";
                b.className = "btn-mini";
                b.textContent = texto;
                b.addEventListener("click", fn);
                return b;
            }

            acc.appendChild(boton("Zoom", function () {
                var lyr = estado.leaflet[meta.key];
                if (lyr && lyr.getBounds && lyr.getBounds().isValid()) {
                    mapa.fitBounds(lyr.getBounds(), { padding: [24, 24], maxZoom: 18 });
                }
            }));
            acc.appendChild(boton("↑", function () {
                if (idx === 0) return;
                var tmp = estado.capas[idx - 1];
                estado.capas[idx - 1] = meta;
                estado.capas[idx] = tmp;
                renderListaCapas();
                Object.keys(estado.leaflet).reverse().forEach(function (k) {
                    if (estado.leaflet[k].bringToFront) estado.leaflet[k].bringToFront();
                });
            }));
            acc.appendChild(boton("↓", function () {
                if (idx === estado.capas.length - 1) return;
                var tmp = estado.capas[idx + 1];
                estado.capas[idx + 1] = meta;
                estado.capas[idx] = tmp;
                renderListaCapas();
                Object.keys(estado.leaflet).forEach(function (k) {
                    if (estado.leaflet[k].bringToFront) estado.leaflet[k].bringToFront();
                });
            }));
            acc.appendChild(boton("Tabla", function () {
                document.getElementById("tabla-capa").value = meta.key;
                document.getElementById("visor-tabla-panel").hidden = false;
                renderTabla();
            }));
            if (puedeEditar) {
                var editSel = document.getElementById("edit-capa");
                var editandoEsta = Boolean(estado.editando && editSel && editSel.value === meta.key);
                var btnEditarCapa = boton(editandoEsta ? "Editando" : "Editar", function () {
                    if (typeof activarEdicionDeCapa === "function") activarEdicionDeCapa(meta.key);
                });
                btnEditarCapa.classList.toggle("is-active", editandoEsta);
                acc.appendChild(btnEditarCapa);
            }
            var btnEtiq = boton("Etiq", function () {
                estado.etiquetasPerm[meta.key] = !estado.etiquetasPerm[meta.key];
                btnEtiq.classList.toggle("is-active", Boolean(estado.etiquetasPerm[meta.key]));
                renderCapaEnMapa(meta.key);
            });
            btnEtiq.classList.toggle("is-active", Boolean(estado.etiquetasPerm[meta.key]));
            acc.appendChild(btnEtiq);

            acc.appendChild(boton("Stats", function () { abrirEstadisticasCapa(meta); }));

            if (meta.tipo_geometria === "Point") {
                var btnCalor = boton("Calor", function () {
                    estado.calor[meta.key] = !estado.calor[meta.key];
                    btnCalor.classList.toggle("is-active", Boolean(estado.calor[meta.key]));
                    renderCapaEnMapa(meta.key);
                });
                btnCalor.classList.toggle("is-active", Boolean(estado.calor[meta.key]));
                acc.appendChild(btnCalor);
            }

            var wrapOp = document.createElement("label");
            wrapOp.className = "capa-opacidad-wrap";
            wrapOp.title = "Opacidad de la capa";
            var opActual = estado.opacidad[meta.key] !== undefined ? Number(estado.opacidad[meta.key]) : 1;
            var opValTxt = document.createElement("span");
            opValTxt.textContent = Math.round(opActual * 100) + "%";
            var sliderOp = document.createElement("input");
            sliderOp.type = "range";
            sliderOp.className = "capa-opacidad-slider";
            sliderOp.min = "15";
            sliderOp.max = "100";
            sliderOp.step = "5";
            sliderOp.value = String(Math.round(opActual * 100));
            sliderOp.addEventListener("input", function () {
                var v = Number(sliderOp.value) / 100;
                estado.opacidad[meta.key] = v;
                opValTxt.textContent = sliderOp.value + "%";
                var lyr = estado.leaflet[meta.key];
                if (lyr && lyr.setStyle) {
                    var isPt = meta.tipo_geometria === "Point";
                    lyr.setStyle(function () {
                        return {
                            opacity: v,
                            fillOpacity: isPt ? Math.max(0.08, 0.95 * v) : Math.max(0.05, 0.25 * v),
                        };
                    });
                }
            });
            wrapOp.append(sliderOp, opValTxt);
            acc.appendChild(wrapOp);
            if (esAdmin && !meta.es_sistema) {
                acc.appendChild(boton(meta.publicada ? "Ocultar de /" : "Publicar en /", function () {
                    var nuevoEstado = !meta.publicada;
                    postJson("/api/sig/capas/" + encodeURIComponent(meta.key) + "/propiedades/", {
                        publicada: nuevoEstado,
                        visible: nuevoEstado
                    }).then(function (d) {
                        var i = estado.capas.findIndex(function (c) { return c.key === meta.key; });
                        if (i >= 0) estado.capas[i] = d.capa;
                        renderListaCapas();
                        renderCapaEnMapa(meta.key);
                        renderLeyenda();
                        avisar(nuevoEstado
                            ? "Capa «" + meta.nombre + "» publicada en el Portal Global (/)."
                            : "Capa «" + meta.nombre + "» oculta del Portal Global (/).");
                    }).catch(function (e) { avisar(e.message, true); });
                }));
                acc.appendChild(boton("Estilo/Campos", function () { abrirPropiedadesCapa(meta); }));
                acc.appendChild(boton("Eliminar", function () {
                    if (!window.confirm("¿Eliminar permanentemente la capa «" + meta.nombre + "»?")) return;
                    postJson("/api/sig/capas/" + encodeURIComponent(meta.key) + "/eliminar/", {})
                        .then(function () {
                            if (estado.leaflet[meta.key]) mapa.removeLayer(estado.leaflet[meta.key]);
                            estado.capas = estado.capas.filter(function (c) { return c.key !== meta.key; });
                            delete estado.datos[meta.key];
                            renderListaCapas();
                            llenarSelectores();
                            renderLeyenda();
                            avisar("Capa «" + meta.nombre + "» eliminada.");
                        })
                        .catch(function (e) { avisar(e.message, true); });
                }));
            }
            item.appendChild(acc);
            cont.appendChild(item);
        });
    }

    function renderTabla() {
        var key = document.getElementById("tabla-capa").value;
        var meta = estado.capas.find(function (c) { return c.key === key; });
        var fc = estado.datos[key];
        var thead = document.querySelector("#visor-tabla thead");
        var tbody = document.querySelector("#visor-tabla tbody");
        var badge = document.getElementById("tabla-contador");
        if (!meta || !fc || !thead || !tbody) return;

        var selSet = estado.seleccion[key] || new Set();
        var filtro = (document.getElementById("tabla-filtro").value || "").toLowerCase();
        var filas = fc.features.filter(function (feat) {
            if (estado.tablaSoloSel && !selSet.has(feat.id)) return false;
            if (!filtro) return true;
            return JSON.stringify(feat.properties || {}).toLowerCase().indexOf(filtro) !== -1;
        });

        if (estado.tablaOrdenCol) {
            var col = estado.tablaOrdenCol;
            var dir = estado.tablaOrdenAsc ? 1 : -1;
            filas.sort(function (a, b) {
                var va = (a.properties || {})[col] || "";
                var vb = (b.properties || {})[col] || "";
                return va > vb ? dir : (va < vb ? -dir : 0);
            });
        }

        badge.textContent = selSet.size + " de " + fc.features.length + " seleccionados";
        document.getElementById("btn-exp-geojson").href = "/api/sig/capas/" + encodeURIComponent(key) + "/exportar/geojson/" + (selSet.size ? "?ids=" + Array.from(selSet).join(",") : "");
        document.getElementById("btn-exp-csv").href = "/api/sig/capas/" + encodeURIComponent(key) + "/exportar/csv/" + (selSet.size ? "?ids=" + Array.from(selSet).join(",") : "");
        document.getElementById("btn-exp-shp").href = "/api/sig/capas/" + encodeURIComponent(key) + "/exportar/shp/" + (selSet.size ? "?ids=" + Array.from(selSet).join(",") : "");

        var cols = ["id"].concat((meta.campos || []).map(function (c) { return c.nombre; }));
        thead.replaceChildren();
        var trHead = document.createElement("tr");
        cols.forEach(function (c) {
            var th = document.createElement("th");
            th.textContent = c;
            th.addEventListener("click", function () {
                if (estado.tablaOrdenCol === c) estado.tablaOrdenAsc = !estado.tablaOrdenAsc;
                else { estado.tablaOrdenCol = c; estado.tablaOrdenAsc = true; }
                renderTabla();
            });
            trHead.appendChild(th);
        });
        thead.appendChild(trHead);

        tbody.replaceChildren();
        filas.forEach(function (feat) {
            var tr = document.createElement("tr");
            if (selSet.has(feat.id)) tr.className = "is-selected";
            cols.forEach(function (col) {
                var td = document.createElement("td");
                var val = col === "id" ? feat.id : (feat.properties || {})[col];
                td.textContent = (val === null || val === undefined || val === "") ? "" : String(val);
                if (puedeEditar && col !== "id" && col !== "area_m2" && col !== "longitud_m") {
                    td.title = "Doble clic para editar celda";
                    td.addEventListener("dblclick", function (ev) {
                        ev.stopPropagation();
                        var input = document.createElement("input");
                        input.value = td.textContent;
                        td.replaceChildren(input);
                        input.focus();
                        function guardarCelda() {
                            var nuevo = input.value;
                            var cuerpo = {};
                            cuerpo[col] = nuevo;
                            postJson("/api/sig/capas/" + encodeURIComponent(key) + "/entidades/" + feat.id + "/editar/", { atributos: cuerpo })
                                .then(function (resp) {
                                    feat.properties = resp.feature.properties;
                                    renderCapaEnMapa(key);
                                    renderTabla();
                                    avisar("Atributo «" + col + "» actualizado.");
                                })
                                .catch(function (err) {
                                    avisar(err.message, true);
                                    renderTabla();
                                });
                        }
                        input.addEventListener("keydown", function (k) {
                            if (k.key === "Enter") guardarCelda();
                            if (k.key === "Escape") renderTabla();
                        });
                        input.addEventListener("blur", function () { renderTabla(); });
                    });
                }
                tr.appendChild(td);
            });
            tr.addEventListener("click", function (ev) {
                if (!estado.seleccion[key]) estado.seleccion[key] = new Set();
                if (!ev.ctrlKey && !ev.metaKey) estado.seleccion[key].clear();
                estado.seleccion[key].add(feat.id);
                renderCapaEnMapa(key);
                renderTabla();
                var props = feat.properties || {};
                if (props.lat && props.lon) mapa.flyTo([props.lat, props.lon], 18);
            });
            tbody.appendChild(tr);
        });
    }

    // Tabs sidebar
    document.querySelectorAll(".visor-tab").forEach(function (tab) {
        tab.addEventListener("click", function () {
            document.querySelectorAll(".visor-tab").forEach(function (t) { t.classList.toggle("is-active", t === tab); });
            document.querySelectorAll(".visor-tab-body").forEach(function (p) { p.hidden = p.dataset.pane !== tab.dataset.tab; });
        });
    });

    // Botones barra superior del mapa
    var fitAllBtn = document.getElementById("btn-fit-all");
    if (fitAllBtn) {
        fitAllBtn.addEventListener("click", function () {
            var grupo = window.L.featureGroup(Object.keys(estado.leaflet).map(function (k) { return estado.leaflet[k]; }));
            if (grupo.getBounds().isValid()) mapa.fitBounds(grupo.getBounds(), { padding: [24, 24], maxZoom: 18 });
        });
    }

    var grillaBtn = document.getElementById("btn-grilla-wgs84");
    if (grillaBtn) {
        grillaBtn.addEventListener("click", function () {
            estado.grillaWgs84 = !estado.grillaWgs84;
            this.classList.toggle("is-active", estado.grillaWgs84);
            dibujarGrillaWgs84();
            avisar(estado.grillaWgs84 ? "Grilla geográfica WGS 84 (EPSG:4326) activada." : "Grilla WGS 84 oculta.");
        });
    }

    document.getElementById("btn-identificar").addEventListener("click", function () {
        estado.identificar = !estado.identificar;
        this.textContent = "Identificar: " + (estado.identificar ? "ON" : "OFF");
    });
    document.getElementById("btn-toggle-tabla").addEventListener("click", function () {
        var panel = document.getElementById("visor-tabla-panel");
        panel.hidden = !panel.hidden;
        if (!panel.hidden) renderTabla();
    });
    document.getElementById("btn-limpiar-sel").addEventListener("click", function () {
        estado.seleccion = {};
        estado.modoRutaAB = false;
        estado.modoBuffer = false;
        estado.modoMasCercana = false;
        estado.ultimoCentroBuffer = null;
        estado.puntosRutaAB = [];
        capaBufferOverlay.clearLayers();
        capaMedicion.clearLayers();
        capaGeoOverlay.clearLayers();
        capaRutaOverlay.clearLayers();
        capaXyOverlay.clearLayers();
        var bufRes = document.getElementById("buffer-resultado");
        if (bufRes) bufRes.replaceChildren();
        var btnLimBuf = document.getElementById("btn-limpiar-buffer");
        if (btnLimBuf) btnLimBuf.hidden = true;
        var edRes = document.getElementById("spatial-edif-resultado");
        if (edRes) edRes.replaceChildren();
        var edSel = document.getElementById("spatial-edif-list");
        if (edSel) edSel.value = "";
        var btnLimEsp = document.getElementById("btn-limpiar-espacial");
        if (btnLimEsp) btnLimEsp.hidden = true;
        estado.capas.forEach(function (c) { renderCapaEnMapa(c.key); });
        renderTabla();
        avisar("Selección y capas temporales limpias.");
    });

    document.getElementById("tabla-capa").addEventListener("change", renderTabla);
    document.getElementById("tabla-filtro").addEventListener("input", renderTabla);
    document.getElementById("btn-tabla-todos").addEventListener("click", function () { estado.tablaSoloSel = false; renderTabla(); });
    document.getElementById("btn-tabla-sel").addEventListener("click", function () { estado.tablaSoloSel = true; renderTabla(); });
    document.getElementById("btn-zoom-sel").addEventListener("click", function () {
        var key = document.getElementById("tabla-capa").value;
        var sel = estado.seleccion[key];
        var lyr = estado.leaflet[key];
        if (!sel || !sel.size || !lyr) return;
        var grupo = window.L.featureGroup();
        lyr.eachLayer(function (sub) { if (sub.feature && sel.has(sub.feature.id)) grupo.addLayer(sub); });
        if (grupo.getBounds().isValid()) mapa.fitBounds(grupo.getBounds(), { padding: [30, 30], maxZoom: 18 });
    });

    var btnGmapsSel = document.getElementById("btn-gmaps-sel");
    if (btnGmapsSel) {
        btnGmapsSel.addEventListener("click", function () {
            var key = document.getElementById("tabla-capa").value;
            var sel = estado.seleccion[key];
            if (!sel || !sel.size) {
                key = Object.keys(estado.seleccion).find(function (k) {
                    return estado.seleccion[k] && estado.seleccion[k].size > 0;
                }) || "";
                sel = key ? estado.seleccion[key] : null;
            }
            var lyr = key ? estado.leaflet[key] : null;
            if (!sel || !sel.size || !lyr) {
                avisar("Selecciona primero un elemento en el mapa o en la tabla.", true);
                return;
            }
            var grupo = window.L.featureGroup();
            lyr.eachLayer(function (sub) { if (sub.feature && sel.has(sub.feature.id)) grupo.addLayer(sub); });
            if (grupo.getBounds().isValid()) {
                var c = grupo.getBounds().getCenter();
                window.open(urlGoogleMaps(c.lat, c.lng), "_blank", "noopener,noreferrer");
            }
        });
    }

    var btnTablaNuevaEnt = document.getElementById("btn-tabla-nueva-ent");
    if (btnTablaNuevaEnt) {
        btnTablaNuevaEnt.addEventListener("click", function () {
            var key = document.getElementById("tabla-capa").value;
            var meta = estado.capas.find(function (c) { return c.key === key; });
            if (!meta) return;
            if (meta.tipo_geometria !== "Point") {
                if (typeof activarEdicionDeCapa === "function") activarEdicionDeCapa(meta.key);
                avisar("Para dibujar polígonos o líneas en «" + meta.nombre + "», usa las herramientas de dibujo del mapa y pulsa Guardar cambios.");
                return;
            }
            var c = mapa.getCenter();
            abrirModalEntidad(meta, {
                modo: "directo",
                pedirCoords: true,
                lat: Number(c.lat.toFixed(6)),
                lon: Number(c.lng.toFixed(6)),
            });
        });
    }

    var btnTablaEliminarSel = document.getElementById("btn-tabla-eliminar-sel");
    if (btnTablaEliminarSel) {
        btnTablaEliminarSel.addEventListener("click", function () {
            var key = document.getElementById("tabla-capa").value;
            var meta = estado.capas.find(function (c) { return c.key === key; });
            var sel = Array.from(estado.seleccion[key] || []);
            if (!sel.length) { avisar("Primero selecciona filas en la tabla para eliminar.", true); return; }
            if (!window.confirm("¿Eliminar " + sel.length + " entidad(es) seleccionada(s) de «" + (meta ? meta.nombre : key) + "»?")) return;
            Promise.all(sel.map(function (id) {
                return postJson("/api/sig/capas/" + encodeURIComponent(key) + "/entidades/" + id + "/eliminar/", {});
            })).then(function () {
                estado.seleccion[key] = new Set();
                return cargarCapa(key);
            }).then(function () {
                avisar("Eliminadas " + sel.length + " entidad(es).");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    // Búsqueda global (RF-17)
    document.getElementById("btn-sig-buscar").addEventListener("click", function () {
        var q = document.getElementById("sig-buscar-q").value.trim();
        var cont = document.getElementById("sig-buscar-resultados");
        fetch("/api/sig/buscar/?q=" + encodeURIComponent(q))
            .then(function (r) { return r.json(); })
            .then(function (d) {
                cont.replaceChildren();
                if (d.error) { avisar(d.error.mensaje, true); return; }
                if (!d.resultados.length) { avisar("Sin resultados para «" + q + "».", false); return; }
                d.resultados.forEach(function (item) {
                    var div = document.createElement("div");
                    div.className = "resultado-item";
                    var s = document.createElement("span");
                    s.textContent = item.nombre + " (" + item.capa_nombre + ")";
                    div.appendChild(s);
                    div.addEventListener("click", function () {
                        if (item.lat && item.lon) mapa.flyTo([item.lat, item.lon], 18);
                        estado.seleccion[item.capa] = new Set([item.id]);
                        renderCapaEnMapa(item.capa);
                        var meta = estado.capas.find(function (c) { return c.key === item.capa; });
                        if (meta) abrirFicha(meta, { id: item.id, properties: item.properties });
                    });
                    cont.appendChild(div);
                });
            });
    });

    // Select by Attributes (RF-18 / RF-19) + Query Builder multi-regla
    document.getElementById("attr-capa").addEventListener("change", function () {
        actualizarCamposAtributos();
        var ex = document.getElementById("attr-extra-reglas");
        if (ex) ex.replaceChildren();
    });
    document.getElementById("btn-valores-unicos").addEventListener("click", function () {
        var capa = document.getElementById("attr-capa").value;
        var campo = document.getElementById("attr-campo").value;
        var sel = document.getElementById("attr-unicos-lista");
        fetch("/api/sig/capas/" + encodeURIComponent(capa) + "/valores/?campo=" + encodeURIComponent(campo))
            .then(function (r) { return r.json(); })
            .then(function (d) {
                sel.replaceChildren();
                (d.valores || []).forEach(function (v) {
                    var o = document.createElement("option");
                    o.value = String(v);
                    o.textContent = String(v);
                    sel.appendChild(o);
                });
                sel.hidden = !(d.valores && d.valores.length);
            });
    });
    document.getElementById("attr-unicos-lista").addEventListener("change", function () {
        document.getElementById("attr-valor").value = this.value;
    });
    var btnAddRegla = document.getElementById("btn-attr-add-regla");
    if (btnAddRegla) {
        btnAddRegla.addEventListener("click", function () {
            var cont = document.getElementById("attr-extra-reglas");
            var meta = estado.capas.find(function (c) { return c.key === document.getElementById("attr-capa").value; });
            if (!cont || !meta) return;
            var row = document.createElement("div");
            row.className = "attr-regla-extra";

            var selC = document.createElement("select");
            selC.className = "campo attr-ext-campo";
            (meta.campos || []).forEach(function (f) {
                var o = document.createElement("option");
                o.value = f.nombre;
                o.textContent = f.etiqueta || f.nombre;
                selC.appendChild(o);
            });

            var selOp = document.createElement("select");
            selOp.className = "campo attr-ext-op";
            ["=", "<>", ">", "<", "LIKE"].forEach(function (op) {
                var o = document.createElement("option");
                o.value = op;
                o.textContent = op;
                selOp.appendChild(o);
            });

            var inpV = document.createElement("input");
            inpV.type = "text";
            inpV.className = "campo attr-ext-val";
            inpV.placeholder = "Valor…";

            var btnDel = document.createElement("button");
            btnDel.type = "button";
            btnDel.className = "btn-mini";
            btnDel.textContent = "×";
            btnDel.addEventListener("click", function () { row.remove(); });

            row.append(selC, selOp, inpV, btnDel);
            cont.appendChild(row);
        });
    }
    document.getElementById("btn-ejecutar-attr").addEventListener("click", function () {
        var capa = document.getElementById("attr-capa").value;
        var reglas = [{
            campo: document.getElementById("attr-campo").value,
            operador: document.getElementById("attr-op").value,
            valor: document.getElementById("attr-valor").value,
        }];
        document.querySelectorAll("#attr-extra-reglas .attr-regla-extra").forEach(function (row) {
            reglas.push({
                campo: row.querySelector(".attr-ext-campo").value,
                operador: row.querySelector(".attr-ext-op").value,
                valor: row.querySelector(".attr-ext-val").value,
            });
        });
        var actual = Array.from(estado.seleccion[capa] || []);
        postJson("/api/sig/consultar/atributos/", {
            capa: capa,
            reglas: reglas,
            logica: document.getElementById("attr-logica").value,
            modo: document.getElementById("attr-modo").value,
            seleccion_actual: actual,
        }).then(function (d) {
            estado.seleccion[capa] = new Set(d.ids);
            renderCapaEnMapa(capa);
            document.getElementById("tabla-capa").value = capa;
            document.getElementById("visor-tabla-panel").hidden = false;
            renderTabla();
            avisar("Selección por atributos (" + reglas.length + " regla/s): " + d.ids.length + " entidad(es).");
        }).catch(function (e) { avisar(e.message, true); });
    });

    // Select by Location (RF-20)
    document.getElementById("btn-ejecutar-loc").addEventListener("click", function () {
        var obj = document.getElementById("loc-objetivo").value;
        var ori = document.getElementById("loc-origen").value;
        var soloSel = document.getElementById("loc-solo-sel").checked;
        var idsOrigen = soloSel ? Array.from(estado.seleccion[ori] || []) : null;
        postJson("/api/sig/consultar/ubicacion/", {
            capa_objetivo: obj,
            capa_origen: ori,
            predicado: document.getElementById("loc-predicado").value,
            distancia_m: document.getElementById("loc-distancia").value || 0,
            ids_origen: idsOrigen,
            modo: document.getElementById("loc-modo").value,
            seleccion_actual: Array.from(estado.seleccion[obj] || []),
        }).then(function (d) {
            estado.seleccion[obj] = new Set(d.ids);
            renderCapaEnMapa(obj);
            document.getElementById("tabla-capa").value = obj;
            document.getElementById("visor-tabla-panel").hidden = false;
            renderTabla();
            avisar("Selección espacial: " + d.ids.length + " entidad(es) en " + obj + ".");
        }).catch(function (e) { avisar(e.message, true); });
    });

    // Buffer por Radio + Entidad más cercana (RF-22) + Edificio contenedor + Medición (RF-24)
    function enfocarEntidadConsulta(capaKey, entId, lat, lon, fallbackProps) {
        if (lat && lon) mapa.flyTo([lat, lon], 18);
        estado.seleccion[capaKey] = new Set([entId]);
        renderCapaEnMapa(capaKey);
        var meta = estado.capas.find(function (c) { return c.key === capaKey; });
        var fc = estado.datos[capaKey];
        var feat = fc && fc.features ? fc.features.find(function (f) { return f.id === entId; }) : null;
        if (meta && feat) {
            abrirFicha(meta, feat);
        } else if (meta && fallbackProps) {
            abrirFicha(meta, { id: entId, properties: fallbackProps });
        }
        var tabPanel = document.getElementById("visor-tabla-panel");
        if (tabPanel && !tabPanel.hidden) {
            document.getElementById("tabla-capa").value = capaKey;
            renderTabla();
        }
    }

    function crearCardResultadoConsulta(titulo, subtitulo, distanciaM, destacado, onClick) {
        var row = document.createElement("div");
        row.className = "resultado-item" + (destacado ? " resultado-item--destacado" : "");
        var info = document.createElement("span");
        info.textContent = subtitulo ? (titulo + " (" + subtitulo + ")") : titulo;
        row.appendChild(info);
        if (distanciaM !== null && distanciaM !== undefined) {
            var badge = document.createElement("span");
            badge.className = "resultado-dist-pill";
            badge.textContent = distanciaM + " m";
            row.appendChild(badge);
        }
        if (onClick) row.addEventListener("click", onClick);
        return row;
    }

    function ejecutarConsultaBuffer(lat, lon, soloMasCercana, etiquetaOrigen) {
        var inpRadio = document.getElementById("buffer-radio");
        var radio = soloMasCercana ? 3000 : Math.max(5, Math.min(5000, Number(inpRadio.value || 100)));
        var capaFiltroEl = document.getElementById("buffer-capa");
        var capaFiltro = capaFiltroEl ? capaFiltroEl.value : "";
        estado.ultimoCentroBuffer = {
            lat: lat, lon: lon, soloMasCercana: Boolean(soloMasCercana),
            titulo: etiquetaOrigen || "Punto de consulta",
        };
        postJson("/api/sig/consultar/buffer/", {
            lat: lat,
            lon: lon,
            radio_m: radio,
            capas: capaFiltro ? [capaFiltro] : null,
        }).then(function (d) {
            capaBufferOverlay.clearLayers();
            window.L.circleMarker([lat, lon], {
                radius: 7, color: "#ffffff", weight: 2.5, fillColor: "#8f1629", fillOpacity: 1,
            }).bindTooltip(
                (etiquetaOrigen || "Centro") + " · WGS84: " + lat.toFixed(5) + "°, " + lon.toFixed(5) + "°",
                { direction: "top" }
            ).addTo(capaBufferOverlay);

            if (!soloMasCercana && d.buffer_geojson) {
                var lyrBuf = window.L.geoJSON(d.buffer_geojson, {
                    style: { color: "#1F6FEB", weight: 2.5, fillColor: "#1F6FEB", fillOpacity: 0.14 },
                }).addTo(capaBufferOverlay);
                if (lyrBuf.getBounds().isValid()) {
                    mapa.fitBounds(lyrBuf.getBounds(), { padding: [32, 32], maxZoom: 18 });
                }
            }
            if (d.mas_cercana) {
                window.L.polyline([[lat, lon], [d.mas_cercana.lat, d.mas_cercana.lon]], {
                    color: "#D1242F", weight: 2.5, dashArray: "6 5",
                }).addTo(capaBufferOverlay);
                window.L.circleMarker([d.mas_cercana.lat, d.mas_cercana.lon], {
                    radius: 10, color: "#D1242F", weight: 2.5, fillColor: "#D1242F", fillOpacity: 0.2,
                }).addTo(capaBufferOverlay);
            }

            var cont = document.getElementById("buffer-resultado");
            cont.replaceChildren();
            if (d.mas_cercana) {
                cont.appendChild(crearCardResultadoConsulta(
                    "★ Más cercana: " + d.mas_cercana.nombre,
                    d.mas_cercana.capa_nombre,
                    d.mas_cercana.distancia_m,
                    true,
                    function () {
                        enfocarEntidadConsulta(d.mas_cercana.capa, d.mas_cercana.id, d.mas_cercana.lat, d.mas_cercana.lon, { nombre: d.mas_cercana.nombre, codigo: d.mas_cercana.codigo });
                    }
                ));
            }
            if (!soloMasCercana) {
                var idsPorCapa = {};
                d.resultados.forEach(function (r) {
                    if (!idsPorCapa[r.capa]) idsPorCapa[r.capa] = new Set();
                    idsPorCapa[r.capa].add(r.id);
                    cont.appendChild(crearCardResultadoConsulta(
                        r.nombre,
                        r.capa_nombre,
                        r.distancia_m,
                        false,
                        function () {
                            enfocarEntidadConsulta(r.capa, r.id, r.lat, r.lon, { nombre: r.nombre, codigo: r.codigo });
                        }
                    ));
                });
                if (!d.resultados.length) {
                    var vacio = document.createElement("p");
                    vacio.className = "visor-ayuda";
                    vacio.textContent = "Sin entidades dentro de " + radio + " m. Prueba ampliar el radio.";
                    cont.appendChild(vacio);
                } else {
                    Object.keys(idsPorCapa).forEach(function (k) {
                        estado.seleccion[k] = idsPorCapa[k];
                        renderCapaEnMapa(k);
                    });
                }
            }
            var btnLim = document.getElementById("btn-limpiar-buffer");
            if (btnLim) btnLim.hidden = false;
            avisar(soloMasCercana
                ? (d.mas_cercana ? "Más cercana: " + d.mas_cercana.nombre + " (" + d.mas_cercana.distancia_m + " m)." : "Sin entidades cercanas.")
                : ("Radio " + radio + " m (WGS84): " + d.total + " entidad(es) encontrada(s)."));
        }).catch(function (e) { avisar(e.message, true); });
    }

    document.querySelectorAll(".radio-chip").forEach(function (chip) {
        chip.addEventListener("click", function () {
            document.querySelectorAll(".radio-chip").forEach(function (c) { c.classList.toggle("is-active", c === chip); });
            var inp = document.getElementById("buffer-radio");
            if (inp) inp.value = chip.dataset.radio;
            if (estado.ultimoCentroBuffer && !estado.ultimoCentroBuffer.soloMasCercana) {
                ejecutarConsultaBuffer(
                    estado.ultimoCentroBuffer.lat,
                    estado.ultimoCentroBuffer.lon,
                    false,
                    estado.ultimoCentroBuffer.titulo
                );
            }
        });
    });

    var inpRadioManual = document.getElementById("buffer-radio");
    if (inpRadioManual) {
        inpRadioManual.addEventListener("change", function () {
            var val = String(inpRadioManual.value || "");
            document.querySelectorAll(".radio-chip").forEach(function (c) {
                c.classList.toggle("is-active", c.dataset.radio === val);
            });
        });
    }

    document.getElementById("btn-modo-buffer").addEventListener("click", function () {
        estado.modoBuffer = !estado.modoBuffer;
        estado.modoMasCercana = false;
        estado.modoMedir = null;
        avisar(estado.modoBuffer ? "Haz clic en el mapa para trazar la consulta por radio (WGS84)." : "Modo radio desactivado.");
    });

    var btnMasCercana = document.getElementById("btn-mas-cercana");
    if (btnMasCercana) {
        btnMasCercana.addEventListener("click", function () {
            estado.modoMasCercana = !estado.modoMasCercana;
            estado.modoBuffer = false;
            estado.modoMedir = null;
            avisar(estado.modoMasCercana ? "Haz clic en el mapa para encontrar la entidad más cercana." : "Búsqueda de entidad más cercana desactivada.");
        });
    }

    var btnBufGps = document.getElementById("btn-buffer-gps");
    if (btnBufGps) {
        btnBufGps.addEventListener("click", function () {
            if (window.isSecureContext && navigator.geolocation) {
                avisar("Obteniendo coordenadas GPS WGS84…");
                navigator.geolocation.getCurrentPosition(
                    function (pos) { ejecutarConsultaBuffer(pos.coords.latitude, pos.coords.longitude, false, "Tu GPS WGS84"); },
                    function () { ejecutarConsultaBuffer(-17.7763, -63.1945, false, "Campus Central UAGRM"); },
                    { enableHighAccuracy: true, timeout: 6000 }
                );
            } else {
                ejecutarConsultaBuffer(-17.7763, -63.1945, false, "Campus Central UAGRM");
            }
        });
    }

    var btnLimBuf = document.getElementById("btn-limpiar-buffer");
    if (btnLimBuf) {
        btnLimBuf.addEventListener("click", function () {
            capaBufferOverlay.clearLayers();
            estado.ultimoCentroBuffer = null;
            var res = document.getElementById("buffer-resultado");
            if (res) res.replaceChildren();
            btnLimBuf.hidden = true;
            avisar("Consulta por radio limpia.");
        });
    }

    var selSpatialEdif = document.getElementById("spatial-edif-list");
    if (selSpatialEdif) {
        selSpatialEdif.addEventListener("change", function () {
            var idStr = selSpatialEdif.value;
            var cont = document.getElementById("spatial-edif-resultado");
            var btnLim = document.getElementById("btn-limpiar-espacial");
            if (!idStr) {
                if (cont) cont.replaceChildren();
                if (btnLim) btnLim.hidden = true;
                return;
            }
            var idNum = Number(idStr);
            var fcEd = estado.datos["sys:edificios"];
            var featEd = fcEd && fcEd.features ? fcEd.features.find(function (f) { return f.id === idNum; }) : null;
            estado.seleccion["sys:edificios"] = new Set([idNum]);
            renderCapaEnMapa("sys:edificios");
            var lyrEd = estado.leaflet["sys:edificios"];
            if (lyrEd) {
                lyrEd.eachLayer(function (sub) {
                    if (sub.feature && sub.feature.id === idNum && sub.getBounds) {
                        mapa.fitBounds(sub.getBounds(), { padding: [55, 55], maxZoom: 18 });
                    }
                });
            }
            postJson("/api/sig/consultar/ubicacion/", {
                capa_objetivo: "sys:ambientes",
                capa_origen: "sys:edificios",
                predicado: "dentro_de",
                ids_origen: [idNum],
                modo: "nueva",
            }).then(function (d) {
                var idsOf = new Set(d.ids || []);
                estado.seleccion["sys:ambientes"] = idsOf;
                renderCapaEnMapa("sys:ambientes");
                if (cont) {
                    cont.replaceChildren();
                    var pEd = (featEd && featEd.properties) || {};
                    var infoArea = pEd.area_m2 ? (" · " + Number(pEd.area_m2).toFixed(0) + " m²") : "";
                    cont.appendChild(crearCardResultadoConsulta(
                        (pEd.nombre || "Edificio") + infoArea,
                        idsOf.size + " oficina(s) dentro",
                        null,
                        true,
                        null
                    ));
                    var fcAmb = estado.datos["sys:ambientes"];
                    var dentro = (fcAmb && fcAmb.features)
                        ? fcAmb.features.filter(function (f) { return idsOf.has(f.id); })
                        : [];
                    if (!dentro.length) {
                        var vac = document.createElement("p");
                        vac.className = "visor-ayuda";
                        vac.textContent = "Sin oficinas registradas dentro de este edificio.";
                        cont.appendChild(vac);
                    } else {
                        dentro.forEach(function (ofFeat) {
                            var op = ofFeat.properties || {};
                            var coords = ofFeat.geometry && ofFeat.geometry.coordinates;
                            cont.appendChild(crearCardResultadoConsulta(
                                op.nombre || op.codigo || ("Oficina #" + ofFeat.id),
                                op.unidad || (op.piso !== undefined && op.piso !== null ? "Piso " + op.piso : ""),
                                null,
                                false,
                                function () {
                                    enfocarEntidadConsulta("sys:ambientes", ofFeat.id, coords ? coords[1] : null, coords ? coords[0] : null, op);
                                }
                            ));
                        });
                    }
                }
                if (btnLim) btnLim.hidden = false;
                avisar("Punto en polígono (PostGIS): " + idsOf.size + " oficina(s) dentro del edificio.");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnLimEsp = document.getElementById("btn-limpiar-espacial");
    if (btnLimEsp) {
        btnLimEsp.addEventListener("click", function () {
            estado.seleccion["sys:edificios"] = new Set();
            estado.seleccion["sys:ambientes"] = new Set();
            renderCapaEnMapa("sys:edificios");
            renderCapaEnMapa("sys:ambientes");
            if (selSpatialEdif) selSpatialEdif.value = "";
            var cont = document.getElementById("spatial-edif-resultado");
            if (cont) cont.replaceChildren();
            btnLimEsp.hidden = true;
            avisar("Consulta espacial de edificio limpia.");
        });
    }

    document.getElementById("btn-medir-dist").addEventListener("click", function () {
        estado.modoMedir = "distancia";
        estado.modoBuffer = false;
        estado.modoMasCercana = false;
        puntosMedir = [];
        capaMedicion.clearLayers();
        avisar("Clic en el mapa para medir distancia (doble clic o botón de nuevo para reiniciar).");
    });
    document.getElementById("btn-medir-area").addEventListener("click", function () {
        estado.modoMedir = "area";
        estado.modoBuffer = false;
        estado.modoMasCercana = false;
        puntosMedir = [];
        capaMedicion.clearLayers();
        avisar("Clic en al menos 3 puntos para medir área geodésica.");
    });

    function areaEsfericaM2(latlngs) {
        if (latlngs.length < 3) return 0;
        var R = 6378137, total = 0;
        for (var i = 0; i < latlngs.length; i++) {
            var p1 = latlngs[i];
            var p2 = latlngs[(i + 1) % latlngs.length];
            total += ((p2.lng - p1.lng) * Math.PI / 180) * (2 + Math.sin(p1.lat * Math.PI / 180) + Math.sin(p2.lat * Math.PI / 180));
        }
        return Math.abs(total * R * R / 2);
    }

    mapa.on("click", function (ev) {
        if (estado.modoBuffer || estado.modoMasCercana) {
            var soloCerc = estado.modoMasCercana;
            estado.modoBuffer = false;
            estado.modoMasCercana = false;
            ejecutarConsultaBuffer(ev.latlng.lat, ev.latlng.lng, soloCerc, "Punto elegido en mapa");
            return;
        }
        if (estado.modoMedir) {
            puntosMedir.push(ev.latlng);
            capaMedicion.clearLayers();
            var res = document.getElementById("medicion-resultado");
            res.hidden = false;
            if (estado.modoMedir === "distancia") {
                window.L.polyline(puntosMedir, { color: "#BC4C00", weight: 3 }).addTo(capaMedicion);
                var dist = 0;
                for (var i = 1; i < puntosMedir.length; i++) dist += mapa.distance(puntosMedir[i - 1], puntosMedir[i]);
                res.textContent = "Distancia total: " + dist.toFixed(1) + " m";
            } else {
                window.L.polygon(puntosMedir, { color: "#1A7F37", fillOpacity: 0.2 }).addTo(capaMedicion);
                var area = areaEsfericaM2(puntosMedir);
                res.textContent = "Área estimada: " + area.toFixed(1) + " m² (" + (area / 10000).toFixed(3) + " ha)";
            }
            return;
        }
        if (estado.modoRutaAB) {
            estado.puntosRutaAB.push(ev.latlng);
            if (estado.puntosRutaAB.length === 1) {
                capaRutaOverlay.clearLayers();
                window.L.circleMarker(ev.latlng, { radius: 7, color: "#fff", weight: 2, fillColor: "#1c7c54", fillOpacity: 1 }).bindTooltip("Origen (A)", { permanent: true, direction: "top" }).addTo(capaRutaOverlay);
                avisar("Origen (A) fijado. Ahora haz clic en el Destino (B).");
                return;
            }
            var ptA = estado.puntosRutaAB[0];
            var ptB = estado.puntosRutaAB[1];
            estado.modoRutaAB = false;
            estado.puntosRutaAB = [];
            window.L.circleMarker(ptB, { radius: 7, color: "#fff", weight: 2, fillColor: "#8f1629", fillOpacity: 1 }).bindTooltip("Destino (B)", { permanent: true, direction: "top" }).addTo(capaRutaOverlay);
            var soloAcc = Boolean(document.getElementById("ruta-accesible") && document.getElementById("ruta-accesible").checked);
            postJson("/api/sig/ruta/", {
                origen_lat: ptA.lat,
                origen_lon: ptA.lng,
                destino_lat: ptB.lat,
                destino_lon: ptB.lng,
                solo_accesibles: soloAcc,
            }).then(function (d) {
                window.L.geoJSON(d.geojson, {
                    style: { color: "#8f1629", weight: 4, dashArray: d.modo === "red_peatonal" ? "" : "7 5" }
                }).addTo(capaRutaOverlay);
                var boxRuta = document.getElementById("ruta-ab-res");
                if (boxRuta) {
                    boxRuta.replaceChildren();
                    var r1 = document.createElement("div");
                    r1.className = "resultado-item";
                    r1.textContent = "Distancia: " + d.distancia_m + " m · ~" + d.tiempo_min + " min a pie";
                    var r2 = document.createElement("div");
                    r2.className = "resultado-item";
                    r2.textContent = d.modo === "red_peatonal"
                        ? ("Vías: " + (d.tramos_usados.length ? d.tramos_usados.join(" → ") : "Senderos internos"))
                        : "Modo: trayecto geodésico directo (sin senderos en rango)";
                    boxRuta.append(r1, r2);
                }
                avisar("Ruta calculada: " + d.distancia_m + " m (" + d.tiempo_min + " min).");
            }).catch(function (e) { avisar(e.message, true); });
        }
    });

    // Crear capa desde selección (RF-23)
    var btnDesdeSel = document.getElementById("btn-capa-desde-sel");
    if (btnDesdeSel) {
        btnDesdeSel.addEventListener("click", function () {
            var key = document.getElementById("tabla-capa").value;
            var ids = Array.from(estado.seleccion[key] || []);
            if (!ids.length) { avisar("Primero selecciona entidades en la tabla o consulta.", true); return; }
            var nombre = window.prompt("Nombre para la nueva capa desde la selección:", "Selección de " + key);
            if (!nombre) return;
            postJson("/api/sig/capas/desde-seleccion/", { nombre: nombre, capa_origen: key, ids: ids })
                .then(function (d) {
                    estado.capas.push(d.capa);
                    renderListaCapas();
                    llenarSelectores();
                    renderLeyenda();
                    return cargarCapa(d.capa.key);
                })
                .then(function () { avisar("Nueva capa creada desde selección."); })
                .catch(function (e) { avisar(e.message, true); });
        });
    }

    // Constructor visual de columnas/campos (compartido por + Capa vacía y Propiedades)
    function agregarFilaCampoVisual(cont, campo) {
        if (!cont) return;
        var row = document.createElement("div");
        row.className = "campo-builder-row";

        var inpNom = document.createElement("input");
        inpNom.type = "text";
        inpNom.className = "campo cb-nombre";
        inpNom.placeholder = "campo";
        inpNom.value = (campo && campo.nombre) || "";

        var selTipo = document.createElement("select");
        selTipo.className = "campo cb-tipo";
        ["texto", "entero", "decimal", "booleano", "fecha"].forEach(function (t) {
            var o = document.createElement("option");
            o.value = t;
            o.textContent = t;
            selTipo.appendChild(o);
        });
        selTipo.value = (campo && campo.tipo) || "texto";

        var inpDom = document.createElement("input");
        inpDom.type = "text";
        inpDom.className = "campo cb-dominio";
        inpDom.placeholder = "opc1,opc2 (opc.)";
        inpDom.value = (campo && Array.isArray(campo.dominio)) ? campo.dominio.join(",") : "";

        var lblOblig = document.createElement("label");
        lblOblig.title = "Obligatorio";
        lblOblig.style.fontSize = "11px";
        lblOblig.style.display = "inline-flex";
        lblOblig.style.alignItems = "center";
        lblOblig.style.gap = "2px";
        var chkOblig = document.createElement("input");
        chkOblig.type = "checkbox";
        chkOblig.className = "cb-obligatorio";
        chkOblig.checked = Boolean(campo && campo.obligatorio);
        lblOblig.append(chkOblig, document.createTextNode("Req"));

        var btnDel = document.createElement("button");
        btnDel.type = "button";
        btnDel.className = "btn-mini";
        btnDel.textContent = "×";
        btnDel.addEventListener("click", function () { row.remove(); });

        row.append(inpNom, selTipo, inpDom, lblOblig, btnDel);
        cont.appendChild(row);
    }

    function renderConstructorCampos(cont, campos) {
        if (!cont) return;
        cont.replaceChildren();
        (campos || []).forEach(function (c) { agregarFilaCampoVisual(cont, c); });
    }

    function leerConstructorCampos(cont) {
        var campos = [];
        if (!cont) return campos;
        cont.querySelectorAll(".campo-builder-row").forEach(function (row) {
            var nom = (row.querySelector(".cb-nombre").value || "").trim().replace(/[^a-zA-Z0-9_]/g, "_");
            if (!nom) return;
            var domRaw = row.querySelector(".cb-dominio").value || "";
            campos.push({
                nombre: nom,
                etiqueta: nom,
                tipo: row.querySelector(".cb-tipo").value || "texto",
                obligatorio: Boolean(row.querySelector(".cb-obligatorio").checked),
                dominio: domRaw.split(",").map(function (s) { return s.trim(); }).filter(Boolean),
            });
        });
        return campos;
    }

    // Crear / Importar / Propiedades de capa (Admin RF-01..RF-06)
    var btnNueva = document.getElementById("btn-nueva-capa");
    if (btnNueva) {
        var boxCamposNueva = document.getElementById("nueva-capa-campos-visual");
        var selPlantillaNueva = document.getElementById("dlg-capa-plantilla");
        var btnAddCampoNueva = document.getElementById("btn-nueva-capa-add-campo");
        if (btnAddCampoNueva) {
            btnAddCampoNueva.addEventListener("click", function () {
                agregarFilaCampoVisual(boxCamposNueva, { nombre: "", tipo: "texto", dominio: [], obligatorio: false });
            });
        }
        if (selPlantillaNueva) {
            selPlantillaNueva.addEventListener("change", function () {
                var usaPl = Boolean(selPlantillaNueva.value);
                document.getElementById("dlg-capa-geom").disabled = usaPl;
                if (usaPl) {
                    renderConstructorCampos(boxCamposNueva, []);
                } else {
                    renderConstructorCampos(boxCamposNueva, [
                        { nombre: "codigo", tipo: "texto", dominio: [], obligatorio: false },
                        { nombre: "nombre", tipo: "texto", dominio: [], obligatorio: true },
                    ]);
                }
            });
        }
        btnNueva.addEventListener("click", function () {
            document.getElementById("form-nueva-capa").reset();
            document.getElementById("dlg-capa-geom").disabled = false;
            renderConstructorCampos(boxCamposNueva, [
                { nombre: "codigo", tipo: "texto", dominio: [], obligatorio: false },
                { nombre: "nombre", tipo: "texto", dominio: [], obligatorio: true },
            ]);
            document.getElementById("dlg-capa").showModal();
        });
        document.getElementById("dlg-capa-cerrar").addEventListener("click", function () { document.getElementById("dlg-capa").close(); });
        document.getElementById("form-nueva-capa").addEventListener("submit", function (ev) {
            ev.preventDefault();
            var campos = leerConstructorCampos(boxCamposNueva);
            var pubChk = document.getElementById("dlg-capa-publicar");
            var editLuego = document.getElementById("dlg-capa-editar-luego");
            postJson("/api/sig/capas/crear/", {
                plantilla: selPlantillaNueva ? (selPlantillaNueva.value || null) : null,
                nombre: document.getElementById("dlg-capa-nombre").value,
                codigo: document.getElementById("dlg-capa-codigo").value,
                tipo_geometria: document.getElementById("dlg-capa-geom").value,
                campos: campos.length ? campos : null,
                publicada: pubChk ? pubChk.checked : true,
                visible: true,
            }).then(function (d) {
                document.getElementById("dlg-capa").close();
                estado.capas.push(d.capa);
                renderListaCapas();
                llenarSelectores();
                renderLeyenda();
                return cargarCapa(d.capa.key).then(function () {
                    avisar("Capa «" + d.capa.nombre + "» creada en WGS84.");
                    if (editLuego && editLuego.checked && typeof activarEdicionDeCapa === "function") {
                        activarEdicionDeCapa(d.capa.key);
                    }
                });
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnImp = document.getElementById("btn-importar-capa");
    if (btnImp) {
        var impDestino = document.getElementById("imp-destino");
        var impArchivo = document.getElementById("imp-archivo");
        var wrapNombre = document.getElementById("wrap-imp-nombre");
        var familiaArchivo = null;

        function detectarFamiliaGeoJson(archivo, cb) {
            familiaArchivo = null;
            if (!archivo || !/\.(geojson|json)$/i.test(archivo.name)) { cb(null); return; }
            var reader = new FileReader();
            reader.onload = function () {
                try {
                    var obj = JSON.parse(String(reader.result || "{}"));
                    var feats = obj.type === "FeatureCollection" ? (obj.features || []) : (obj.type === "Feature" ? [obj] : []);
                    var gtype = feats[0] && feats[0].geometry && feats[0].geometry.type;
                    if (gtype === "Point" || gtype === "MultiPoint") cb("Point");
                    else if (gtype === "LineString" || gtype === "MultiLineString") cb("LineString");
                    else if (gtype === "Polygon" || gtype === "MultiPolygon") cb("Polygon");
                    else cb(null);
                } catch (e) { cb(null); }
            };
            reader.onerror = function () { cb(null); };
            reader.readAsText(archivo);
        }

        function poblarDestinosImportacion() {
            if (!impDestino) return;
            var previo = impDestino.value || "";
            impDestino.replaceChildren();
            var o0 = document.createElement("option");
            o0.value = "";
            o0.textContent = "Crear como capa nueva independiente";
            impDestino.appendChild(o0);
            estado.capas.forEach(function (c) {
                var opt = document.createElement("option");
                opt.value = c.key;
                var compatible = !familiaArchivo || c.tipo_geometria === familiaArchivo;
                opt.disabled = !compatible;
                opt.textContent = "Adicionar (Append) a: " + c.nombre + " (" + c.tipo_geometria + ")" + (compatible ? "" : " — incompatible");
                impDestino.appendChild(opt);
            });
            var opcionValida = previo && Array.from(impDestino.options).some(function (o) { return o.value === previo && !o.disabled; });
            impDestino.value = opcionValida ? previo : "";
            if (wrapNombre) wrapNombre.hidden = Boolean(impDestino.value);
        }
        if (impDestino) {
            impDestino.addEventListener("change", function () {
                if (wrapNombre) wrapNombre.hidden = Boolean(impDestino.value);
            });
        }
        if (impArchivo) {
            impArchivo.addEventListener("change", function () {
                detectarFamiliaGeoJson(impArchivo.files && impArchivo.files[0], function (fam) {
                    familiaArchivo = fam;
                    poblarDestinosImportacion();
                });
            });
        }
        btnImp.addEventListener("click", function () {
            document.getElementById("form-importar-capa").reset();
            familiaArchivo = null;
            if (impDestino) impDestino.value = "";
            poblarDestinosImportacion();
            document.getElementById("dlg-importar").showModal();
        });
        document.getElementById("dlg-imp-cerrar").addEventListener("click", function () { document.getElementById("dlg-importar").close(); });
        document.getElementById("form-importar-capa").addEventListener("submit", function (ev) {
            ev.preventDefault();
            var fd = new FormData();
            fd.append("archivo", document.getElementById("imp-archivo").files[0]);
            fd.append("nombre", document.getElementById("imp-nombre").value);
            fd.append("srid", document.getElementById("imp-srid").value || "4326");
            if (impDestino && impDestino.value) fd.append("capa_destino", impDestino.value);
            var impPub = document.getElementById("imp-publicar");
            fd.append("publicar", (impPub && !impPub.checked) ? "0" : "1");
            fetch("/api/sig/capas/importar/", {
                method: "POST",
                headers: { "X-CSRFToken": getCookie("csrftoken") },
                body: fd,
            }).then(function (r) {
                return r.json().then(function (d) {
                    if (!r.ok) throw new Error(d.error || "Error al importar.");
                    return d;
                });
            }).then(function (d) {
                document.getElementById("dlg-importar").close();
                var idxExist = estado.capas.findIndex(function (c) { return c.key === d.capa.key; });
                if (idxExist >= 0) estado.capas[idxExist] = d.capa;
                else estado.capas.push(d.capa);
                renderListaCapas();
                llenarSelectores();
                renderLeyenda();
                cargarCapa(d.capa.key);
                avisar((d.anexadas ? "Adicionadas " : "Importadas ") + d.importadas + " entidades en «" + d.capa.nombre + "».");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    function abrirPropiedadesCapa(meta) {
        var dlg = document.getElementById("dlg-propiedades");
        document.getElementById("prop-capa-key").value = meta.key;
        document.getElementById("prop-nombre").value = meta.nombre;
        var propPubEl = document.getElementById("prop-publicada");
        if (propPubEl) propPubEl.checked = meta.publicada !== false;
        var sim = meta.simbologia || {};
        document.getElementById("prop-modo").value = sim.modo || "unico";
        document.getElementById("prop-color").value = sim.color || "#1F6FEB";
        var selCat = document.getElementById("prop-campo-cat");
        var selEt = document.getElementById("prop-campo-etiq");
        selCat.replaceChildren();
        selEt.replaceChildren();
        var optVacio = document.createElement("option");
        optVacio.value = "";
        optVacio.textContent = "— Ninguno —";
        selEt.appendChild(optVacio.cloneNode(true));
        selCat.appendChild(optVacio);
        (meta.campos || []).forEach(function (c) {
            var o = document.createElement("option");
            o.value = c.nombre;
            o.textContent = c.etiqueta || c.nombre;
            selCat.appendChild(o.cloneNode(true));
            selEt.appendChild(o);
        });
        selCat.value = sim.campo || "";
        selEt.value = sim.campo_etiqueta || "";
        document.getElementById("prop-admin-campos").hidden = !esAdmin;
        renderConstructorCampos(document.getElementById("prop-campos-visual"), meta.campos || []);
        dlg.showModal();
    }

    var btnAddCampoProp = document.getElementById("btn-prop-add-campo");
    if (btnAddCampoProp) {
        btnAddCampoProp.addEventListener("click", function () {
            agregarFilaCampoVisual(document.getElementById("prop-campos-visual"), { nombre: "", tipo: "texto", dominio: [], obligatorio: false });
        });
    }

    var btnPropCerrar = document.getElementById("dlg-prop-cerrar");
    var formProp = document.getElementById("form-prop-capa");
    if (btnPropCerrar) {
        btnPropCerrar.addEventListener("click", function () { document.getElementById("dlg-propiedades").close(); });
    }
    if (formProp) {
        formProp.addEventListener("submit", function (ev) {
            ev.preventDefault();
            var key = document.getElementById("prop-capa-key").value;
            var campos = leerConstructorCampos(document.getElementById("prop-campos-visual"));
            var propPubChk = document.getElementById("prop-publicada");
            postJson("/api/sig/capas/" + encodeURIComponent(key) + "/propiedades/", {
                nombre: document.getElementById("prop-nombre").value,
                publicada: propPubChk ? propPubChk.checked : true,
                visible: propPubChk ? propPubChk.checked : true,
                campos: campos,
                simbologia: {
                    modo: document.getElementById("prop-modo").value,
                    color: document.getElementById("prop-color").value,
                    campo: document.getElementById("prop-campo-cat").value,
                    campo_etiqueta: document.getElementById("prop-campo-etiq").value,
                },
            }).then(function (d) {
                document.getElementById("dlg-propiedades").close();
                var idx = estado.capas.findIndex(function (c) { return c.key === key; });
                if (idx >= 0) estado.capas[idx] = d.capa;
                renderListaCapas();
                llenarSelectores();
                renderCapaEnMapa(key);
                renderLeyenda();
                avisar("Propiedades y columnas actualizadas.");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    // Edición Geoman (RF-11..RF-16) + Formulario dinámico de entidad
    function actualizarPanelPendientes() {
        var box = document.getElementById("edicion-pendientes");
        var cnt = document.getElementById("edicion-conteo");
        if (!box || !cnt) return;
        cnt.textContent = String(estado.pendientes.length);
        box.hidden = estado.pendientes.length === 0;
    }

    var contextoEntidadDlg = null;
    function abrirModalEntidad(meta, opciones) {
        var dlg = document.getElementById("dlg-entidad-form");
        var tit = document.getElementById("entidad-dlg-titulo");
        var coordsRow = document.getElementById("entidad-coords-row");
        var wrap = document.getElementById("entidad-campos-wrap");
        if (!dlg || !wrap) return;
        contextoEntidadDlg = { meta: meta, opciones: opciones || {} };
        tit.textContent = "Nueva entidad · " + meta.nombre + " (" + meta.tipo_geometria + ")";
        coordsRow.hidden = !(opciones && opciones.pedirCoords);
        if (opciones && opciones.pedirCoords) {
            document.getElementById("entidad-lat").value = opciones.lat !== undefined ? opciones.lat : "";
            document.getElementById("entidad-lon").value = opciones.lon !== undefined ? opciones.lon : "";
        }

        wrap.replaceChildren();
        var campos = (meta.campos || []).filter(function (c) {
            return c.nombre !== "area_m2" && c.nombre !== "longitud_m" && c.nombre !== "id" && c.nombre !== "lat" && c.nombre !== "lon";
        });
        if (!campos.length) {
            campos = [{ nombre: "nombre", etiqueta: "Nombre / Descripción", tipo: "texto", obligatorio: false, dominio: [] }];
        }
        campos.forEach(function (c) {
            var lbl = document.createElement("label");
            lbl.className = "campo-etiqueta";
            lbl.textContent = (c.etiqueta || c.nombre) + (c.obligatorio ? " *" : "");
            var ctrl;
            if (c.dominio && c.dominio.length) {
                ctrl = document.createElement("select");
                ctrl.className = "campo ent-dlg-campo";
                if (!c.obligatorio) {
                    var o0 = document.createElement("option");
                    o0.value = "";
                    o0.textContent = "— Seleccionar —";
                    ctrl.appendChild(o0);
                }
                c.dominio.forEach(function (valDom) {
                    var o = document.createElement("option");
                    o.value = valDom;
                    o.textContent = valDom;
                    ctrl.appendChild(o);
                });
            } else if (c.tipo === "booleano") {
                ctrl = document.createElement("select");
                ctrl.className = "campo ent-dlg-campo";
                [["false", "No"], ["true", "Sí"]].forEach(function (par) {
                    var o = document.createElement("option");
                    o.value = par[0];
                    o.textContent = par[1];
                    ctrl.appendChild(o);
                });
            } else {
                ctrl = document.createElement("input");
                ctrl.className = "campo ent-dlg-campo";
                ctrl.type = (c.tipo === "entero" || c.tipo === "decimal") ? "number" : (c.tipo === "fecha" ? "date" : "text");
                if (c.tipo === "decimal") ctrl.step = "any";
                if (c.nombre === "codigo") {
                    ctrl.value = (opciones && opciones.codigoSugerido) || ("SIG-" + Date.now().toString().slice(-6));
                }
            }
            ctrl.dataset.campoNombre = c.nombre;
            ctrl.dataset.campoTipo = c.tipo || "texto";
            if (c.obligatorio) ctrl.required = true;
            lbl.appendChild(ctrl);
            wrap.appendChild(lbl);
        });
        dlg.showModal();
    }

    var formEntDlg = document.getElementById("form-entidad-dlg");
    var btnEntCancel = document.getElementById("btn-entidad-dlg-cancelar");
    if (btnEntCancel) {
        btnEntCancel.addEventListener("click", function () {
            if (contextoEntidadDlg && contextoEntidadDlg.opciones && contextoEntidadDlg.opciones.layer) {
                mapa.removeLayer(contextoEntidadDlg.opciones.layer);
            }
            contextoEntidadDlg = null;
            document.getElementById("dlg-entidad-form").close();
        });
    }
    if (formEntDlg) {
        formEntDlg.addEventListener("submit", function (ev) {
            ev.preventDefault();
            if (!contextoEntidadDlg) return;
            var meta = contextoEntidadDlg.meta;
            var ops = contextoEntidadDlg.opciones;
            var attrs = {};
            formEntDlg.querySelectorAll(".ent-dlg-campo").forEach(function (ctrl) {
                var nom = ctrl.dataset.campoNombre;
                var val = ctrl.value;
                if (ctrl.dataset.campoTipo === "booleano") {
                    attrs[nom] = val === "true";
                } else if (val !== "") {
                    attrs[nom] = val;
                }
            });
            document.getElementById("dlg-entidad-form").close();

            if (ops.modo === "geoman") {
                estado.pendientes.push({
                    tipo: "crear",
                    capa: meta.key,
                    geometry: ops.geometry,
                    atributos: attrs,
                    layer: ops.layer,
                });
                actualizarPanelPendientes();
                avisar("Entidad dibujada en «" + meta.nombre + "». Pulsa «Guardar cambios» para confirmar en PostGIS.");
            } else {
                var latVal = ops.pedirCoords ? Number(document.getElementById("entidad-lat").value) : ops.lat;
                var lonVal = ops.pedirCoords ? Number(document.getElementById("entidad-lon").value) : ops.lon;
                postJson("/api/sig/capas/" + encodeURIComponent(meta.key) + "/entidades/", {
                    lat: latVal,
                    lon: lonVal,
                    atributos: attrs,
                }).then(function () {
                    return cargarCapa(meta.key);
                }).then(function () {
                    avisar("Entidad guardada en «" + meta.nombre + "».");
                }).catch(function (e) { avisar(e.message, true); });
            }
            contextoEntidadDlg = null;
        });
    }

    function configurarHerramientasEdicion() {
        if (!puedeEditar || !mapa.pm) return;
        var btnEdit = document.getElementById("btn-toggle-edicion");
        if (btnEdit) btnEdit.textContent = estado.editando ? "Desactivar edición" : "Activar edición";
        mapa.pm.removeControls();
        if (estado.editando) {
            var key = document.getElementById("edit-capa").value;
            var meta = estado.capas.find(function (c) { return c.key === key; });
            var snap = document.getElementById("chk-snapping").checked;
            mapa.pm.addControls({
                position: "topleft",
                drawMarker: meta && meta.tipo_geometria === "Point",
                drawPolyline: meta && meta.tipo_geometria === "LineString",
                drawPolygon: meta && meta.tipo_geometria === "Polygon",
                drawCircle: false,
                drawRectangle: false,
                drawCircleMarker: false,
                drawText: false,
                editMode: true,
                dragMode: true,
                removalMode: true,
            });
            mapa.pm.setGlobalOptions({ snappable: snap, snapDistance: 15 });
            if (meta) {
                avisar("Edición activa sobre «" + meta.nombre + "» (" + meta.tipo_geometria + "). Dibuja en el mapa y pulsa Guardar cambios.");
            }
        }
        renderListaCapas();
        estado.capas.forEach(function (c) { renderCapaEnMapa(c.key); });
    }

    function activarEdicionDeCapa(capaKey) {
        if (!puedeEditar) return;
        var tabEd = document.querySelector('.visor-tab[data-tab="edicion"]');
        if (tabEd) tabEd.click();
        var meta = estado.capas.find(function (c) { return c.key === capaKey; });
        if (meta && !meta.visible) meta.visible = true;
        var sel = document.getElementById("edit-capa");
        if (sel) sel.value = capaKey;
        estado.editando = true;
        configurarHerramientasEdicion();
    }

    if (puedeEditar && mapa.pm) {
        var btnEdit = document.getElementById("btn-toggle-edicion");
        var selEditCapa = document.getElementById("edit-capa");
        if (selEditCapa) {
            selEditCapa.addEventListener("change", function () {
                if (estado.editando) configurarHerramientasEdicion();
            });
        }
        btnEdit.addEventListener("click", function () {
            estado.editando = !estado.editando;
            configurarHerramientasEdicion();
        });

        mapa.on("pm:create", function (e) {
            var key = document.getElementById("edit-capa").value;
            var meta = estado.capas.find(function (c) { return c.key === key; });
            if (!meta) { mapa.removeLayer(e.layer); return; }
            abrirModalEntidad(meta, {
                modo: "geoman",
                layer: e.layer,
                geometry: e.layer.toGeoJSON().geometry,
            });
        });

        mapa.on("pm:remove", function (e) {
            if (e.layer && e.layer.feature && e.layer._capaKey) {
                estado.pendientes.push({
                    tipo: "eliminar",
                    capa: e.layer._capaKey,
                    id: e.layer.feature.id,
                });
                actualizarPanelPendientes();
            }
        });

        document.getElementById("btn-guardar-edicion").addEventListener("click", function () {
            var promesas = estado.pendientes.map(function (op) {
                if (op.tipo === "crear") {
                    return postJson("/api/sig/capas/" + encodeURIComponent(op.capa) + "/entidades/", {
                        geometry: op.geometry,
                        atributos: op.atributos,
                    });
                }
                if (op.tipo === "geom") {
                    return postJson("/api/sig/capas/" + encodeURIComponent(op.capa) + "/entidades/" + op.id + "/editar/", {
                        geometry: op.geometry,
                    });
                }
                return postJson("/api/sig/capas/" + encodeURIComponent(op.capa) + "/entidades/" + op.id + "/eliminar/", {});
            });
            Promise.all(promesas).then(function () {
                estado.pendientes.forEach(function (op) { if (op.layer) mapa.removeLayer(op.layer); });
                estado.pendientes = [];
                actualizarPanelPendientes();
                return Promise.all(estado.capas.map(function (c) { return cargarCapa(c.key); }));
            }).then(function () {
                avisar("Cambios guardados en PostGIS con historial.");
            }).catch(function (e) { avisar(e.message, true); });
        });

        document.getElementById("btn-descartar-edicion").addEventListener("click", function () {
            estado.pendientes.forEach(function (op) { if (op.layer) mapa.removeLayer(op.layer); });
            estado.pendientes = [];
            actualizarPanelPendientes();
            Promise.all(estado.capas.map(function (c) { return cargarCapa(c.key); }));
            avisar("Cambios descartados.");
        });

        document.getElementById("btn-crear-gps").addEventListener("click", function () {
            if (!navigator.geolocation) { avisar("GPS no disponible.", true); return; }
            var key = document.getElementById("edit-capa").value;
            var meta = estado.capas.find(function (c) { return c.key === key; });
            if (!meta) return;
            navigator.geolocation.getCurrentPosition(function (pos) {
                abrirModalEntidad(meta, {
                    modo: "directo",
                    lat: pos.coords.latitude,
                    lon: pos.coords.longitude,
                    codigoSugerido: "GPS-" + Date.now().toString().slice(-6),
                });
            }, function () { avisar("No se obtuvo permiso de ubicación GPS.", true); });
        });

        document.getElementById("btn-cargar-historial").addEventListener("click", function () {
            var key = document.getElementById("edit-capa").value;
            var cont = document.getElementById("visor-historial-lista");
            fetch("/api/sig/capas/" + encodeURIComponent(key) + "/historial/")
                .then(function (r) { return r.json(); })
                .then(function (d) {
                    cont.replaceChildren();
                    (d.historial || []).forEach(function (h) {
                        var row = document.createElement("div");
                        row.className = "resultado-item";
                        row.textContent = h.fecha + " · " + h.usuario + " · " + h.accion + " (" + h.entidad + ")";
                        cont.appendChild(row);
                    });
                });
        });
    }

    document.getElementById("dlg-ficha-cerrar").addEventListener("click", function () { document.getElementById("dlg-ficha").close(); });

    // ==================== ESTADÍSTICAS ESPACIALES POR CAPA ====================
    function abrirEstadisticasCapa(meta) {
        var dlg = document.getElementById("dlg-estadisticas");
        var tit = document.getElementById("dlg-stats-titulo");
        var body = document.getElementById("dlg-stats-body");
        if (!dlg || !body) return;
        tit.textContent = "Estadísticas · " + meta.nombre;
        body.replaceChildren();
        var carg = document.createElement("p");
        carg.className = "visor-ayuda";
        carg.textContent = "Calculando métricas PostGIS…";
        body.appendChild(carg);
        dlg.showModal();

        fetch("/api/sig/capas/" + encodeURIComponent(meta.key) + "/estadisticas/")
            .then(function (r) { return r.json(); })
            .then(function (d) {
                body.replaceChildren();
                if (d.error) { carg.textContent = d.error; body.appendChild(carg); return; }

                var kpis = document.createElement("div");
                kpis.className = "stats-kpis";
                function addKpi(val, lbl) {
                    var card = document.createElement("div");
                    card.className = "stats-kpi";
                    var s = document.createElement("strong");
                    s.textContent = String(val);
                    var sp = document.createElement("span");
                    sp.textContent = lbl;
                    card.append(s, sp);
                    kpis.appendChild(card);
                }
                addKpi(d.total, "Entidades totales");
                addKpi(d.tipo_geometria, "Geometría");
                var m = d.metricas || {};
                if (m.area_total_m2 !== undefined) {
                    addKpi(m.area_total_m2.toLocaleString("es-BO") + " m²", "Área total (" + m.area_total_ha + " ha)");
                    addKpi(m.area_promedio_m2.toLocaleString("es-BO") + " m²", "Área promedio");
                }
                if (m.longitud_total_m !== undefined) {
                    addKpi(m.longitud_total_m.toLocaleString("es-BO") + " m", "Longitud total");
                    addKpi(m.longitud_promedio_m.toLocaleString("es-BO") + " m", "Longitud media");
                }
                if (m.total_pisos !== undefined) {
                    addKpi(m.total_pisos + " (máx " + m.max_pisos + ")", "Pisos acumulados");
                }
                body.appendChild(kpis);

                if (d.bbox_wgs84) {
                    var bboxP = document.createElement("p");
                    bboxP.className = "visor-ayuda";
                    bboxP.textContent = "BBOX WGS84: [" + d.bbox_wgs84.join(", ") + "]";
                    body.appendChild(bboxP);
                }

                if (d.distribucion && d.distribucion.length) {
                    var sub = document.createElement("strong");
                    sub.textContent = "Distribución por «" + (d.campo_distribucion || "categoría") + "»";
                    body.appendChild(sub);

                    var maxC = Math.max.apply(null, d.distribucion.map(function (x) { return x.cantidad; })) || 1;
                    var list = document.createElement("div");
                    list.className = "stats-barras";
                    d.distribucion.forEach(function (row) {
                        var f = document.createElement("div");
                        f.className = "stats-barra-fila";
                        var l = document.createElement("span");
                        l.textContent = row.valor;
                        var pista = document.createElement("div");
                        pista.className = "stats-barra-pista";
                        var rel = document.createElement("div");
                        rel.className = "stats-barra-relleno";
                        rel.style.width = Math.round((row.cantidad / maxC) * 100) + "%";
                        pista.appendChild(rel);
                        var cnt = document.createElement("strong");
                        cnt.textContent = String(row.cantidad);
                        f.append(l, pista, cnt);
                        list.appendChild(f);
                    });
                    body.appendChild(list);
                }
            }).catch(function (e) { avisar(e.message, true); });
    }
    var btnStatsCerrar = document.getElementById("dlg-stats-cerrar");
    if (btnStatsCerrar) btnStatsCerrar.addEventListener("click", function () { document.getElementById("dlg-estadisticas").close(); });

    // ==================== IR A COORDENADAS (WGS84 / UTM 20S) ====================
    var btnIrXy = document.getElementById("btn-ir-xy");
    var dlgXy = document.getElementById("dlg-ir-xy");
    if (btnIrXy && dlgXy) {
        var selSrid = document.getElementById("xy-srid");
        var lblA = document.getElementById("xy-lbl-a");
        var lblB = document.getElementById("xy-lbl-b");
        var valA = document.getElementById("xy-val-a");
        var valB = document.getElementById("xy-val-b");
        selSrid.addEventListener("change", function () {
            var esUtm = selSrid.value === "32720";
            lblA.firstChild.textContent = esUtm ? "Este (X en metros)" : "Latitud (Y)";
            lblB.firstChild.textContent = esUtm ? "Norte (Y en metros)" : "Longitud (X)";
            valA.placeholder = esUtm ? "479828" : "-17.777439";
            valB.placeholder = esUtm ? "8034427" : "-63.190317";
        });
        btnIrXy.addEventListener("click", function () { dlgXy.showModal(); });
        document.getElementById("dlg-xy-cerrar").addEventListener("click", function () { dlgXy.close(); });
        document.getElementById("form-ir-xy").addEventListener("submit", function (ev) {
            ev.preventDefault();
            var srid = selSrid.value;
            var xParam = srid === "4326" ? valB.value : valA.value;
            var yParam = srid === "4326" ? valA.value : valB.value;
            postJson("/api/sig/coordenadas/transformar/", {
                x: Number(xParam),
                y: Number(yParam),
                srid: Number(srid),
            }).then(function (d) {
                var lat = d.wgs84.lat, lon = d.wgs84.lon;
                capaXyOverlay.clearLayers();
                var m = window.L.circleMarker([lat, lon], {
                    radius: 8, color: "#D7B76B", weight: 3, fillColor: "#143560", fillOpacity: 0.95,
                }).addTo(capaXyOverlay);
                m.bindPopup("WGS84: " + lat + ", " + lon + " | UTM 20S: E " + d.utm20s.este_m + ", N " + d.utm20s.norte_m).openPopup();
                mapa.flyTo([lat, lon], 18);
                var box = document.getElementById("xy-resultado");
                box.hidden = false;
                box.textContent = "WGS84: " + lat + ", " + lon + " | UTM 20S (EPSG:32720): E " + d.utm20s.este_m + " m, N " + d.utm20s.norte_m + " m";
                avisar("Coordenada ubicada en mapa.");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    // ==================== GEOPROCESAMIENTO POSTGIS (ArcToolbox) ====================
    function mostrarResultadoGeoproceso(fc, colorBorder, alGuardar) {
        capaGeoOverlay.clearLayers();
        var lyr = window.L.geoJSON(fc, {
            pointToLayer: function (f, ll) {
                return window.L.circleMarker(ll, { radius: 7, color: "#ffffff", weight: 2, fillColor: colorBorder, fillOpacity: 0.92 });
            },
            style: function () {
                return { color: colorBorder, weight: 2.5, fillColor: colorBorder, fillOpacity: 0.24 };
            },
            onEachFeature: function (f, l) {
                var p = f.properties || {};
                var msg = (p.nombre || p.codigo || "Resultado");
                if (p.conteo !== undefined) msg += " · Conteo: " + p.conteo;
                if (p.area_m2 !== undefined && p.area_m2 !== null) msg += " · Área: " + p.area_m2 + " m²";
                l.bindPopup(msg);
            },
        }).addTo(capaGeoOverlay);
        if (lyr.getBounds && lyr.getBounds().isValid()) mapa.fitBounds(lyr.getBounds(), { padding: [26, 26], maxZoom: 18 });
        if (alGuardar && fc.capa_guardada) {
            estado.capas.push(fc.capa_guardada);
            renderListaCapas();
            llenarSelectores();
            renderLeyenda();
            cargarCapa(fc.capa_guardada.key);
        }
    }

    var btnGeoBuf = document.getElementById("btn-geo-buffer");
    if (btnGeoBuf) {
        btnGeoBuf.addEventListener("click", function () {
            var capa = document.getElementById("geo-buf-capa").value;
            var soloSel = document.getElementById("geo-buf-sel").checked;
            var radio = Number(document.getElementById("geo-buf-radio").value || 50);
            var disolver = document.getElementById("geo-buf-disolver").checked;
            var guardarEl = document.getElementById("geo-buf-guardar");
            var guardar = guardarEl ? guardarEl.value.trim() : "";
            var ids = soloSel ? Array.from(estado.seleccion[capa] || []) : null;
            postJson("/api/sig/geoprocesos/buffer/", {
                capa: capa, radio_m: radio, ids: ids, disolver: disolver, guardar_como: guardar,
            }).then(function (d) {
                mostrarResultadoGeoproceso(d, "#1F6FEB", true);
                avisar("Buffer vectorial (" + radio + " m): " + d.total + " polígono(s)." + (d.capa_guardada ? " Guardada como «" + d.capa_guardada.nombre + "»." : ""));
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnGeoUnion = document.getElementById("btn-geo-union");
    if (btnGeoUnion) {
        btnGeoUnion.addEventListener("click", function () {
            var pol = document.getElementById("geo-join-pol").value;
            var obj = document.getElementById("geo-join-obj").value;
            var guardarEl = document.getElementById("geo-join-guardar");
            var guardar = guardarEl ? guardarEl.value.trim() : "";
            postJson("/api/sig/geoprocesos/union-espacial/", {
                capa_poligonos: pol, capa_objetivo: obj, guardar_como: guardar,
            }).then(function (d) {
                mostrarResultadoGeoproceso(d, "#8f1629", true);
                var cont = document.getElementById("geo-join-res");
                if (cont) {
                    cont.replaceChildren();
                    (d.tabla || []).forEach(function (r) {
                        var row = document.createElement("div");
                        row.className = "resultado-item";
                        row.textContent = r.nombre + " · " + r.conteo + " ent. (" + r.area_m2 + " m²)";
                        cont.appendChild(row);
                    });
                }
                avisar("Unión espacial: " + d.total_coincidencias + " coincidencia(s) en " + d.total_zonas + " zona(s).");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnGeoInt = document.getElementById("btn-geo-interseccion");
    if (btnGeoInt) {
        btnGeoInt.addEventListener("click", function () {
            var entrada = document.getElementById("geo-int-in").value;
            var mask = document.getElementById("geo-int-mask").value;
            var modo = document.getElementById("geo-int-modo").value;
            var guardarEl = document.getElementById("geo-int-guardar");
            var guardar = guardarEl ? guardarEl.value.trim() : "";
            postJson("/api/sig/geoprocesos/interseccion/", {
                capa_entrada: entrada, capa_mascara: mask, modo: modo, guardar_como: guardar,
            }).then(function (d) {
                mostrarResultadoGeoproceso(d, "#8250DF", true);
                avisar("Superposición (" + modo + "): " + d.total + " entidad(es).");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnGeoCtr = document.getElementById("btn-geo-centroides");
    if (btnGeoCtr) {
        btnGeoCtr.addEventListener("click", function () {
            var capa = document.getElementById("geo-ctr-capa").value;
            var guardarEl = document.getElementById("geo-ctr-guardar");
            var guardar = guardarEl ? guardarEl.value.trim() : "";
            postJson("/api/sig/geoprocesos/centroides/", {
                capa: capa, guardar_como: guardar,
            }).then(function (d) {
                mostrarResultadoGeoproceso(d, "#2DA44E", true);
                avisar("Centroides generados: " + d.total + " punto(s).");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnRutaAB = document.getElementById("btn-ruta-ab");
    if (btnRutaAB) {
        btnRutaAB.addEventListener("click", function () {
            estado.modoRutaAB = true;
            estado.modoBuffer = false;
            estado.modoMedir = null;
            estado.puntosRutaAB = [];
            avisar("Haz clic en el punto de Origen (A) en el mapa.");
        });
    }

    var btnLimpiarGeo = document.getElementById("btn-limpiar-geo");
    if (btnLimpiarGeo) {
        btnLimpiarGeo.addEventListener("click", function () {
            capaGeoOverlay.clearLayers();
            capaRutaOverlay.clearLayers();
            capaXyOverlay.clearLayers();
            estado.modoRutaAB = false;
            estado.puntosRutaAB = [];
            var jr = document.getElementById("geo-join-res");
            if (jr) jr.replaceChildren();
            var rr = document.getElementById("ruta-ab-res");
            if (rr) rr.replaceChildren();
            avisar("Capas temporales de geoproceso limpias.");
        });
    }

    // ==================== AUDITORÍA TOPOLÓGICA POSTGIS ====================
    var btnTopoAuditar = document.getElementById("btn-topo-auditar");
    if (btnTopoAuditar) {
        function cargarAuditoriaTopo() {
            var cont = document.getElementById("topo-resultados");
            fetch("/api/sig/topologia/auditar/")
                .then(function (r) { return r.json().then(function (d) { if (!r.ok) throw new Error(d.error || "Error"); return d; }); })
                .then(function (d) {
                    cont.replaceChildren();
                    var badge = document.createElement("p");
                    badge.className = d.total_hallazgos === 0 ? "topo-badge-ok" : "topo-badge-warn";
                    badge.textContent = d.total_hallazgos === 0
                        ? "✓ Topología limpia (0 hallazgos en PostGIS)."
                        : "⚠ " + d.total_hallazgos + " hallazgo(s) topológico(s) detectado(s):";
                    cont.appendChild(badge);

                    function addHallazgo(titulo, items) {
                        items.forEach(function (it) {
                            var row = document.createElement("div");
                            row.className = "resultado-item";
                            row.textContent = titulo + ": " + (it.codigo || it.entidad_a || it.capa) + (it.edificio ? " → " + it.edificio : "") + (it.distancia_m !== undefined ? " (" + it.distancia_m + " m)" : "");
                            if (it.lat && it.lon) {
                                row.addEventListener("click", function () { mapa.flyTo([it.lat, it.lon], 19); });
                            }
                            cont.appendChild(row);
                        });
                    }
                    addHallazgo("Geometría inválida", d.geometrias_invalidas || []);
                    addHallazgo("Solapamiento", d.solapamientos || []);
                    addHallazgo("Oficina desfasada", d.oficinas_desfasadas || []);
                    addHallazgo("Oficina sin edificio", d.oficinas_sin_edificio || []);
                    addHallazgo("Duplicado cercano", d.duplicados || []);
                }).catch(function (e) { avisar(e.message, true); });
        }
        btnTopoAuditar.addEventListener("click", cargarAuditoriaTopo);

        var btnRepGeom = document.getElementById("btn-topo-reparar-geom");
        if (btnRepGeom) {
            btnRepGeom.addEventListener("click", function () {
                postJson("/api/sig/topologia/reparar/", { accion: "reparar_geometrias" })
                    .then(function (d) {
                        avisar("Geometrías reparadas con ST_MakeValid: " + d.reparadas + ".");
                        cargarAuditoriaTopo();
                    }).catch(function (e) { avisar(e.message, true); });
            });
        }
        var btnVincOf = document.getElementById("btn-topo-vincular-of");
        if (btnVincOf) {
            btnVincOf.addEventListener("click", function () {
                postJson("/api/sig/topologia/reparar/", { accion: "vincular_oficinas_edificio" })
                    .then(function (d) {
                        avisar("Oficinas auto-vinculadas a su edificio contenedor: " + d.reparadas + ".");
                        cargarCapa("sys:ambientes");
                        cargarAuditoriaTopo();
                    }).catch(function (e) { avisar(e.message, true); });
            });
        }
    }

    renderListaCapas();
    llenarSelectores();
    renderLeyenda();
    Promise.all(estado.capas.map(function (c) { return cargarCapa(c.key); })).then(function () {
        llenarSelectEdificios();
        var qs = new URLSearchParams(window.location.search);
        var capaInicial = qs.get("capa");
        if (capaInicial && estado.capas.some(function (c) { return c.key === capaInicial; })) {
            document.getElementById("tabla-capa").value = capaInicial;
            document.getElementById("visor-tabla-panel").hidden = false;
            renderTabla();
            if (qs.get("editar") === "1" && puedeEditar && typeof activarEdicionDeCapa === "function") {
                activarEdicionDeCapa(capaInicial);
            }
            var lyrIni = estado.leaflet[capaInicial];
            if (lyrIni && lyrIni.getBounds && lyrIni.getBounds().isValid()) {
                mapa.fitBounds(lyrIni.getBounds(), { padding: [24, 24], maxZoom: 18 });
            }
        } else {
            var grupo = window.L.featureGroup(Object.keys(estado.leaflet).map(function (k) { return estado.leaflet[k]; }));
            if (grupo.getBounds().isValid()) mapa.fitBounds(grupo.getBounds(), { padding: [24, 24], maxZoom: 18 });
        }
        actualizarEnlaceLayout();
    });
}());
