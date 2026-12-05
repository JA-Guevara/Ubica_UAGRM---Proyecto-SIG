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

    mapa.on("mousemove", function (e) {
        var c = document.getElementById("visor-coords");
        if (c) c.textContent = "WGS84 · Lat " + e.latlng.lat.toFixed(6) + ", Lon " + e.latlng.lng.toFixed(6);
    });

    var estado = {
        capas: capasInicial,
        datos: {},       // key -> FeatureCollection
        leaflet: {},     // key -> L.GeoJSON
        seleccion: {},   // key -> Set(ids)
        identificar: true,
        modoBuffer: false,
        modoMedir: null,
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
    var puntosMedir = [];

    function colorParaFeature(meta, feat) {
        var props = feat.properties || {};
        var sim = meta.simbologia || {};
        if (sim.modo === "categoria" && sim.campo && sim.colores) {
            var val = String(props[sim.campo] || "");
            if (sim.colores[val]) return sim.colores[val];
        }
        return props.color || sim.color || "#1F6FEB";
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
        if (!meta.visible) return;
        var fc = estado.datos[key];
        if (!fc || !fc.features) return;

        var selSet = estado.seleccion[key] || new Set();
        var sim = meta.simbologia || {};
        var campoEtiq = sim.campo_etiqueta || "";

        var layer = window.L.geoJSON(fc, {
            pointToLayer: function (feat, latlng) {
                var seleccionado = selSet.has(feat.id);
                var c = colorParaFeature(meta, feat);
                return window.L.circleMarker(latlng, {
                    radius: seleccionado ? 10 : 7,
                    color: seleccionado ? "#D7B76B" : "#ffffff",
                    weight: seleccionado ? 3 : 2,
                    fillColor: c,
                    fillOpacity: 0.95,
                });
            },
            style: function (feat) {
                var seleccionado = selSet.has(feat.id);
                var c = colorParaFeature(meta, feat);
                return {
                    color: seleccionado ? "#D7B76B" : c,
                    weight: seleccionado ? 4 : (meta.tipo_geometria === "LineString" ? 3 : 2),
                    fillColor: c,
                    fillOpacity: seleccionado ? 0.55 : 0.25,
                };
            },
            onEachFeature: function (feat, lyr) {
                lyr.feature = feat;
                lyr._capaKey = key;
                if (campoEtiq && feat.properties && feat.properties[campoEtiq]) {
                    lyr.bindTooltip(String(feat.properties[campoEtiq]), { direction: "top" });
                }
                lyr.on("click", function (ev) {
                    if (estado.modoBuffer || estado.modoMedir || estado.editando) return;
                    window.L.DomEvent.stopPropagation(ev);
                    if (estado.identificar) abrirFicha(meta, feat);
                });
                if (estado.editando && lyr.pm) {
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
                renderCapaEnMapa(key);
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
        ["attr-capa", "loc-objetivo", "loc-origen", "tabla-capa", "edit-capa"].forEach(function (sid) {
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
        actualizarCamposAtributos();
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
        capaBufferOverlay.clearLayers();
        capaMedicion.clearLayers();
        estado.capas.forEach(function (c) { renderCapaEnMapa(c.key); });
        renderTabla();
        avisar("Selección limpia.");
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

    // Select by Attributes (RF-18 / RF-19)
    document.getElementById("attr-capa").addEventListener("change", actualizarCamposAtributos);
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
    document.getElementById("btn-ejecutar-attr").addEventListener("click", function () {
        var capa = document.getElementById("attr-capa").value;
        var regla = {
            campo: document.getElementById("attr-campo").value,
            operador: document.getElementById("attr-op").value,
            valor: document.getElementById("attr-valor").value,
        };
        var actual = Array.from(estado.seleccion[capa] || []);
        postJson("/api/sig/consultar/atributos/", {
            capa: capa,
            reglas: [regla],
            logica: document.getElementById("attr-logica").value,
            modo: document.getElementById("attr-modo").value,
            seleccion_actual: actual,
        }).then(function (d) {
            estado.seleccion[capa] = new Set(d.ids);
            renderCapaEnMapa(capa);
            document.getElementById("tabla-capa").value = capa;
            document.getElementById("visor-tabla-panel").hidden = false;
            renderTabla();
            avisar("Selección por atributos: " + d.ids.length + " entidad(es).");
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

    // Buffer + más cercana (RF-22) y Medición (RF-24)
    document.getElementById("btn-modo-buffer").addEventListener("click", function () {
        estado.modoBuffer = !estado.modoBuffer;
        estado.modoMedir = null;
        avisar(estado.modoBuffer ? "Haz clic en el mapa para calcular el buffer." : "Buffer desactivado.");
    });
    document.getElementById("btn-medir-dist").addEventListener("click", function () {
        estado.modoMedir = "distancia";
        estado.modoBuffer = false;
        puntosMedir = [];
        capaMedicion.clearLayers();
        avisar("Clic en el mapa para medir distancia (doble clic o botón de nuevo para reiniciar).");
    });
    document.getElementById("btn-medir-area").addEventListener("click", function () {
        estado.modoMedir = "area";
        estado.modoBuffer = false;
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
        if (estado.modoBuffer) {
            estado.modoBuffer = false;
            var radio = Number(document.getElementById("buffer-radio").value || 100);
            postJson("/api/sig/consultar/buffer/", {
                lat: ev.latlng.lat,
                lon: ev.latlng.lng,
                radio_m: radio,
            }).then(function (d) {
                capaBufferOverlay.clearLayers();
                window.L.geoJSON(d.buffer_geojson, { style: { color: "#1F6FEB", fillOpacity: 0.14 } }).addTo(capaBufferOverlay);
                if (d.mas_cercana) {
                    window.L.polyline([[ev.latlng.lat, ev.latlng.lng], [d.mas_cercana.lat, d.mas_cercana.lon]], {
                        color: "#D1242F", weight: 2.5, dashArray: "6 5",
                    }).addTo(capaBufferOverlay);
                }
                var cont = document.getElementById("buffer-resultado");
                cont.replaceChildren();
                if (d.mas_cercana) {
                    var top = document.createElement("div");
                    top.className = "resultado-item";
                    top.textContent = "Más cercana: " + d.mas_cercana.nombre + " (" + d.mas_cercana.distancia_m + " m)";
                    cont.appendChild(top);
                }
                d.resultados.forEach(function (r) {
                    var row = document.createElement("div");
                    row.className = "resultado-item";
                    row.textContent = r.nombre + " · " + r.distancia_m + " m";
                    cont.appendChild(row);
                });
                avisar("Buffer " + radio + " m: " + d.total + " entidades dentro.");
            }).catch(function (e) { avisar(e.message, true); });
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

    // Crear / Importar / Propiedades de capa (Admin RF-01..RF-06)
    var btnNueva = document.getElementById("btn-nueva-capa");
    if (btnNueva) {
        btnNueva.addEventListener("click", function () { document.getElementById("dlg-capa").showModal(); });
        document.getElementById("dlg-capa-cerrar").addEventListener("click", function () { document.getElementById("dlg-capa").close(); });
        document.getElementById("form-nueva-capa").addEventListener("submit", function (ev) {
            ev.preventDefault();
            var campos = [];
            document.getElementById("dlg-capa-campos").value.split("\n").forEach(function (linea) {
                var txt = linea.trim();
                if (!txt) return;
                var partes = txt.split(":");
                campos.push({
                    nombre: partes[0].trim(),
                    etiqueta: partes[0].trim(),
                    tipo: (partes[1] || "texto").trim(),
                    obligatorio: false,
                    dominio: partes[2] ? partes[2].split(",").map(function (s) { return s.trim(); }) : [],
                });
            });
            postJson("/api/sig/capas/crear/", {
                plantilla: document.getElementById("dlg-capa-plantilla").value || null,
                nombre: document.getElementById("dlg-capa-nombre").value,
                codigo: document.getElementById("dlg-capa-codigo").value,
                tipo_geometria: document.getElementById("dlg-capa-geom").value,
                campos: campos.length ? campos : null,
            }).then(function (d) {
                document.getElementById("dlg-capa").close();
                estado.capas.push(d.capa);
                renderListaCapas();
                llenarSelectores();
                renderLeyenda();
                cargarCapa(d.capa.key);
                avisar("Capa «" + d.capa.nombre + "» creada en WGS84.");
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    var btnImp = document.getElementById("btn-importar-capa");
    if (btnImp) {
        var impDestino = document.getElementById("imp-destino");
        var wrapNombre = document.getElementById("wrap-imp-nombre");
        function poblarDestinosImportacion() {
            if (!impDestino) return;
            impDestino.replaceChildren();
            var o0 = document.createElement("option");
            o0.value = "";
            o0.textContent = "Crear como capa nueva independiente";
            impDestino.appendChild(o0);
            estado.capas.forEach(function (c) {
                var opt = document.createElement("option");
                opt.value = c.key;
                opt.textContent = "Adicionar (Append) a: " + c.nombre + " (" + c.tipo_geometria + ")";
                impDestino.appendChild(opt);
            });
            if (wrapNombre) wrapNombre.hidden = Boolean(impDestino.value);
        }
        if (impDestino) {
            impDestino.addEventListener("change", function () {
                if (wrapNombre) wrapNombre.hidden = Boolean(impDestino.value);
            });
        }
        btnImp.addEventListener("click", function () {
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
        document.getElementById("prop-campos-texto").value = (meta.campos || []).map(function (c) {
            return c.nombre + ":" + c.tipo + (c.dominio && c.dominio.length ? ":" + c.dominio.join(",") : "");
        }).join("\n");
        dlg.showModal();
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
            var campos = [];
            document.getElementById("prop-campos-texto").value.split("\n").forEach(function (linea) {
                var t = linea.trim();
                if (!t) return;
                var p = t.split(":");
                campos.push({
                    nombre: p[0].trim(),
                    etiqueta: p[0].trim(),
                    tipo: (p[1] || "texto").trim(),
                    obligatorio: false,
                    dominio: p[2] ? p[2].split(",").map(function (s) { return s.trim(); }) : [],
                });
            });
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
                renderCapaEnMapa(key);
                renderLeyenda();
            }).catch(function (e) { avisar(e.message, true); });
        });
    }

    // Edición Geoman (RF-11..RF-16)
    function actualizarPanelPendientes() {
        var box = document.getElementById("edicion-pendientes");
        var cnt = document.getElementById("edicion-conteo");
        if (!box || !cnt) return;
        cnt.textContent = String(estado.pendientes.length);
        box.hidden = estado.pendientes.length === 0;
    }

    if (puedeEditar && mapa.pm) {
        var btnEdit = document.getElementById("btn-toggle-edicion");
        btnEdit.addEventListener("click", function () {
            estado.editando = !estado.editando;
            btnEdit.textContent = estado.editando ? "Desactivar edición" : "Activar edición";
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
            } else {
                mapa.pm.removeControls();
            }
            estado.capas.forEach(function (c) { renderCapaEnMapa(c.key); });
        });

        mapa.on("pm:create", function (e) {
            var key = document.getElementById("edit-capa").value;
            var meta = estado.capas.find(function (c) { return c.key === key; });
            var attrs = {};
            if (meta && meta.campos && meta.campos.length) {
                var nombreVal = window.prompt("Nombre / descripción para la nueva entidad en " + meta.nombre + ":", "");
                if (nombreVal === null) { mapa.removeLayer(e.layer); return; }
                attrs.nombre = nombreVal;
                if (meta.campos.some(function (c) { return c.nombre === "codigo"; })) {
                    attrs.codigo = "SIG-" + Date.now().toString().slice(-6);
                }
            }
            estado.pendientes.push({
                tipo: "crear",
                capa: key,
                geometry: e.layer.toGeoJSON().geometry,
                atributos: attrs,
                layer: e.layer,
            });
            actualizarPanelPendientes();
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
            navigator.geolocation.getCurrentPosition(function (pos) {
                var nom = window.prompt("Nombre del punto en tu ubicación GPS:", "Punto GPS");
                if (nom === null) return;
                postJson("/api/sig/capas/" + encodeURIComponent(key) + "/entidades/", {
                    lat: pos.coords.latitude,
                    lon: pos.coords.longitude,
                    atributos: { nombre: nom, codigo: "GPS-" + Date.now().toString().slice(-6) },
                }).then(function () {
                    cargarCapa(key);
                    avisar("Punto GPS guardado en «" + key + "».");
                }).catch(function (e) { avisar(e.message, true); });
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

    renderListaCapas();
    llenarSelectores();
    renderLeyenda();
    Promise.all(estado.capas.map(function (c) { return cargarCapa(c.key); })).then(function () {
        var grupo = window.L.featureGroup(Object.keys(estado.leaflet).map(function (k) { return estado.leaflet[k]; }));
        if (grupo.getBounds().isValid()) mapa.fitBounds(grupo.getBounds(), { padding: [24, 24], maxZoom: 18 });
        actualizarEnlaceLayout();
    });
}());
