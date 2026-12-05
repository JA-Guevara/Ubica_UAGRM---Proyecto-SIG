(function () {
    "use strict";

    const contenedor = document.getElementById("office-map");
    const lista = document.getElementById("office-list");
    const buscador = document.getElementById("office-search");
    const ayuda = document.getElementById("search-help");
    const estadoMapa = document.getElementById("map-status");
    const fueraVista = document.getElementById("outside-view");
    if (!contenedor) return;

    let mapa = null;
    let capaMapa = null;
    let capaCampus = null;
    let capaEdificios = null;
    let capaMarcadores = null;
    let capaSeleccion = null;
    let capaRutaPortal = null;
    let capaRadioPortal = null;
    let radioPortalM = 300;
    const capasExtraLeaflet = new Map();
    let ubicacionUsuario = null;
    let modoElegirUbicacion = false;
    let ambientes = [];
    let edificiosLista = [];
    let marcadores = new Map();
    let seleccion = null;
    let sedeActual = "";
    let unidadActual = "";
    let edificioActual = "";

    function crearEstadoError() {
        if (estadoMapa) {
            estadoMapa.hidden = false;
            estadoMapa.textContent = "No se pudo cargar el mapa.";
            const boton = document.createElement("button");
            boton.type = "button";
            boton.textContent = "Reintentar";
            boton.addEventListener("click", function () { window.location.reload(); });
            estadoMapa.appendChild(document.createTextNode(" "));
            estadoMapa.appendChild(boton);
        }
        if (lista) {
            lista.replaceChildren();
            const error = document.createElement("div");
            error.className = "estado-error";
            error.textContent = "No se pudo cargar el mapa. ";
            const boton = document.createElement("button");
            boton.type = "button";
            boton.className = "btn btn--primario btn--sm";
            boton.textContent = "Reintentar";
            boton.addEventListener("click", function () { window.location.reload(); });
            error.appendChild(boton);
            lista.appendChild(error);
        }
    }

    if (!window.L) {
        crearEstadoError();
        return;
    }

    mapa = window.L.map(contenedor, {
        zoomControl: false,
        attributionControl: true,
    }).setView([-17.7826, -63.1821], 16);

    [".mapa-controles-izq", ".mapa-controles-der", ".mapa-leyenda", ".fuera-vista", ".mapa-status"].forEach(function (sel) {
        var ctrlEl = contenedor.querySelector(sel);
        if (ctrlEl && window.L.DomEvent) {
            window.L.DomEvent.disableClickPropagation(ctrlEl);
            window.L.DomEvent.disableScrollPropagation(ctrlEl);
        }
    });

    const mapasBaseEl = document.getElementById("mapas-base");
    const mapasBase = mapasBaseEl ? JSON.parse(mapasBaseEl.textContent) : {};
    const portalCfgEl = document.getElementById("portal-config");
    const portalCfg = portalCfgEl ? JSON.parse(portalCfgEl.textContent || "{}") : {};
    const cfgCalles = mapasBase.calles || {};
    const cfgSatelite = mapasBase.satelite || cfgCalles;

    const mapaBase = window.L.tileLayer(cfgCalles.url || "", {
        maxZoom: Number(cfgCalles.zoom_max) || 19,
        attribution: cfgCalles.atribucion || "",
    });
    const satelite = window.L.tileLayer(cfgSatelite.url || "", {
        maxZoom: Number(cfgSatelite.zoom_max) || 19,
        attribution: cfgSatelite.atribucion || "",
    });
    const iniciaSatelite = portalCfg.mapa_base_inicial === "satelite";
    if (iniciaSatelite && cfgSatelite.url) {
        satelite.addTo(mapa);
        capaMapa = satelite;
        contenedor.classList.remove("mapa-modo-calles");
    } else {
        if (cfgCalles.url) mapaBase.addTo(mapa);
        capaMapa = mapaBase;
    }

    document.querySelectorAll("[data-base]").forEach(function (boton) {
        const claveBase = (boton.dataset.base === "satellite" || boton.dataset.base === "satelite")
            ? "satelite"
            : "calles";
        if (mapasBase[claveBase] && mapasBase[claveBase].nombre) {
            boton.textContent = mapasBase[claveBase].nombre;
        }
        boton.classList.toggle("is-active", iniciaSatelite ? claveBase === "satelite" : claveBase === "calles");
        boton.addEventListener("click", function () {
            document.querySelectorAll("[data-base]").forEach(function (otro) {
                otro.classList.toggle("is-active", otro === boton);
            });
            if (claveBase === "satelite") {
                contenedor.classList.remove("mapa-modo-calles");
                mapa.removeLayer(capaMapa);
                satelite.addTo(mapa);
                capaMapa = satelite;
            } else {
                contenedor.classList.add("mapa-modo-calles");
                mapa.removeLayer(capaMapa);
                mapaBase.addTo(mapa);
                capaMapa = mapaBase;
            }
        });
    });

    const zoomIn = document.getElementById("zoom-in");
    const zoomOut = document.getElementById("zoom-out");
    if (zoomIn) zoomIn.addEventListener("click", function () { mapa.zoomIn(); });
    if (zoomOut) zoomOut.addEventListener("click", function () { mapa.zoomOut(); });

    function distanciaLineaRecta(origen, destino) {
        return mapa.distance(origen, destino);
    }

    const locateBtn = document.getElementById("locate-map");

    function desactivarModoPunto() {
        modoElegirUbicacion = false;
        contenedor.classList.remove("mapa-eligiendo-punto");
        if (locateBtn) locateBtn.classList.remove("is-active");
    }

    function mostrarMensajeEstado(texto, botones) {
        if (!estadoMapa) return;
        estadoMapa.hidden = false;
        estadoMapa.replaceChildren(document.createTextNode(texto));
        (botones || []).forEach(function (item) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.textContent = item.label;
            btn.style.marginLeft = "8px";
            btn.addEventListener("click", item.onClick);
            estadoMapa.appendChild(btn);
        });
    }

    function fijarUbicacionUsuario(lat, lon, tituloOrigen) {
        desactivarModoPunto();
        const punto = [lat, lon];
        if (ubicacionUsuario) mapa.removeLayer(ubicacionUsuario);
        if (capaRadioPortal) capaRadioPortal.clearLayers();
        else capaRadioPortal = window.L.layerGroup().addTo(mapa);

        ubicacionUsuario = window.L.circleMarker(punto, {
            radius: 8,
            color: "var(--color-fondo)",
            weight: 3,
            fillColor: "var(--color-foco)",
            fillOpacity: 1,
        }).addTo(mapa);
        ubicacionUsuario.bindTooltip(
            (tituloOrigen || "Tu ubicación") + " · WGS84 " + lat.toFixed(5) + "°, " + lon.toFixed(5) + "°",
            { direction: "top" }
        );

        const circulo = window.L.circle(punto, {
            radius: radioPortalM,
            color: "#1F6FEB",
            weight: 2,
            fillColor: "#1F6FEB",
            fillOpacity: 0.12,
            interactive: false,
        }).addTo(capaRadioPortal);

        const visibles = ambientesVisibles().filter(function (ambiente) {
            return ambiente.geometry && ambiente.geometry.coordinates;
        });
        const dentroRadio = [];
        let cercano = null;
        visibles.forEach(function (ambiente) {
            const coordenadas = ambiente.geometry.coordinates;
            const destino = [coordenadas[1], coordenadas[0]];
            const distancia = distanciaLineaRecta(punto, destino);
            if (!cercano || distancia < cercano.distancia) {
                cercano = { ambiente: ambiente, distancia: distancia };
            }
            if (distancia <= radioPortalM) {
                dentroRadio.push({ ambiente: ambiente, distancia: distancia });
            }
        });
        dentroRadio.sort(function (a, b) { return a.distancia - b.distancia; });

        if (circulo.getBounds().isValid()) {
            mapa.fitBounds(circulo.getBounds(), { padding: [45, 45], maxZoom: 18 });
        } else {
            mapa.setView(punto, Math.max(mapa.getZoom(), 17));
        }

        if (cercano && cercano.ambiente.geometry) {
            const cCerc = cercano.ambiente.geometry.coordinates;
            window.L.polyline([punto, [cCerc[1], cCerc[0]]], {
                color: "#D1242F",
                weight: 2.5,
                dashArray: "6 5",
                interactive: false,
            }).addTo(capaRadioPortal);
        }

        if (estadoMapa) {
            estadoMapa.hidden = false;
            estadoMapa.replaceChildren();
            const resumen = document.createElement("div");
            if (cercano) {
                const metros = cercano.distancia < 1000
                    ? Math.round(cercano.distancia) + " m"
                    : (cercano.distancia / 1000).toFixed(1) + " km";
                seleccionarAmbiente(cercano.ambiente, false);
                resumen.textContent = (tituloOrigen || "Tu ubicación")
                    + " · " + dentroRadio.length + " oficina(s) en " + radioPortalM + " m"
                    + " · Más cercana: «" + cercano.ambiente.properties.nombre + "» (" + metros + ").";
            } else {
                resumen.textContent = (tituloOrigen || "Ubicación") + ": sin oficinas en el filtro actual.";
            }
            estadoMapa.appendChild(resumen);

            const filaRadios = document.createElement("div");
            filaRadios.className = "portal-radio-fila";
            const etiRadio = document.createElement("span");
            etiRadio.textContent = "Radio:";
            etiRadio.style.fontSize = "11.5px";
            etiRadio.style.fontWeight = "700";
            filaRadios.appendChild(etiRadio);
            [150, 300, 500, 1000].forEach(function (rM) {
                const b = document.createElement("button");
                b.type = "button";
                b.className = "btn-portal-radio" + (radioPortalM === rM ? " is-active" : "");
                b.textContent = rM >= 1000 ? (rM / 1000) + " km" : rM + " m";
                b.addEventListener("click", function () {
                    radioPortalM = rM;
                    fijarUbicacionUsuario(lat, lon, tituloOrigen);
                });
                filaRadios.appendChild(b);
            });
            const btnLimpiar = document.createElement("button");
            btnLimpiar.type = "button";
            btnLimpiar.textContent = "Limpiar";
            btnLimpiar.style.marginLeft = "auto";
            btnLimpiar.addEventListener("click", function () {
                if (capaRadioPortal) capaRadioPortal.clearLayers();
                if (ubicacionUsuario) { mapa.removeLayer(ubicacionUsuario); ubicacionUsuario = null; }
                estadoMapa.hidden = true;
            });
            filaRadios.appendChild(btnLimpiar);
            estadoMapa.appendChild(filaRadios);

            if (dentroRadio.length) {
                const filaHits = document.createElement("div");
                filaHits.className = "portal-radio-fila";
                dentroRadio.slice(0, 5).forEach(function (hit) {
                    const hb = document.createElement("button");
                    hb.type = "button";
                    hb.className = "btn-portal-hit";
                    hb.textContent = hit.ambiente.properties.nombre + " (" + Math.round(hit.distancia) + " m)";
                    hb.addEventListener("click", function () {
                        seleccionarAmbiente(hit.ambiente, true);
                    });
                    filaHits.appendChild(hb);
                });
                estadoMapa.appendChild(filaHits);
            }
        }
    }

    function activarModoElegirUbicacion(razon) {
        contenedor.classList.add("mapa-eligiendo-punto");
        if (locateBtn) locateBtn.classList.add("is-active");
        mostrarMensajeEstado(
            (razon || "GPS bloqueado en HTTP:") + " haz clic en cualquier punto del mapa para calcular la oficina más cercana.",
            [
                {
                    label: "Usar centro del Campus",
                    onClick: function () { fijarUbicacionUsuario(-17.7763, -63.1945, "Campus Central UAGRM"); }
                },
                {
                    label: "Cancelar",
                    onClick: function () {
                        desactivarModoPunto();
                        if (estadoMapa) estadoMapa.hidden = true;
                    }
                }
            ]
        );
        window.setTimeout(function () { modoElegirUbicacion = true; }, 0);
    }

    mapa.on("click", function (ev) {
        if (!modoElegirUbicacion || !ev || !ev.latlng) return;
        fijarUbicacionUsuario(ev.latlng.lat, ev.latlng.lng, "Punto elegido en mapa");
    });

    function obtenerUbicacion(ev) {
        if (ev) {
            ev.preventDefault();
            ev.stopPropagation();
        }
        if (modoElegirUbicacion) {
            desactivarModoPunto();
            if (estadoMapa) estadoMapa.hidden = true;
            return;
        }
        if (!window.isSecureContext || !navigator.geolocation) {
            activarModoElegirUbicacion("GPS automático requiere HTTPS:");
            return;
        }
        mostrarMensajeEstado("Obteniendo tu ubicación...", [
            { label: "Elegir clic en mapa", onClick: function () { activarModoElegirUbicacion("Modo manual:"); } }
        ]);
        navigator.geolocation.getCurrentPosition(function (position) {
            fijarUbicacionUsuario(position.coords.latitude, position.coords.longitude, "Tu GPS");
        }, function () {
            activarModoElegirUbicacion("Sin permiso GPS:");
        }, { enableHighAccuracy: true, timeout: 6000 });
    }

    if (locateBtn) locateBtn.addEventListener("click", obtenerUbicacion);

    function urlGoogleMaps(lat, lon) {
        return "https://www.google.com/maps/dir/?api=1&destination="
            + encodeURIComponent(Number(lat).toFixed(6) + "," + Number(lon).toFixed(6));
    }

    function crearEnlaceGoogleMaps(lat, lon, texto, clase) {
        const enlace = document.createElement("a");
        enlace.href = urlGoogleMaps(lat, lon);
        enlace.target = "_blank";
        enlace.rel = "noopener noreferrer";
        if (clase) enlace.className = clase;
        enlace.textContent = texto || "Google Maps ↗";
        return enlace;
    }

    function trazarRutaHacia(ambiente) {
        if (!ambiente || !ambiente.geometry || !ambiente.geometry.coordinates) return;
        const destLon = ambiente.geometry.coordinates[0];
        const destLat = ambiente.geometry.coordinates[1];
        const usaUbicacionPropia = Boolean(ubicacionUsuario);
        const origLatLng = usaUbicacionPropia ? ubicacionUsuario.getLatLng() : { lat: -17.7763, lng: -63.1945 };
        if (!usaUbicacionPropia && mapa) {
            if (ubicacionUsuario) mapa.removeLayer(ubicacionUsuario);
            ubicacionUsuario = window.L.circleMarker([origLatLng.lat, origLatLng.lng], {
                radius: 7,
                color: "var(--color-fondo)",
                weight: 2.5,
                fillColor: "var(--color-foco)",
                fillOpacity: 1,
            }).addTo(mapa);
            ubicacionUsuario.bindTooltip("Campus Central (referencia)", { direction: "top" });
        }
        const qs = "?origen_lat=" + encodeURIComponent(origLatLng.lat)
            + "&origen_lon=" + encodeURIComponent(origLatLng.lng)
            + "&destino_lat=" + encodeURIComponent(destLat)
            + "&destino_lon=" + encodeURIComponent(destLon);
        fetch("/api/sig/ruta/" + qs)
            .then(function (r) { return r.json(); })
            .then(function (d) {
                if (d.error) throw new Error(d.error);
                if (capaRutaPortal) mapa.removeLayer(capaRutaPortal);
                capaRutaPortal = window.L.geoJSON(d.geojson, {
                    style: {
                        color: "var(--color-acento)",
                        weight: 4.5,
                        dashArray: d.modo === "red_peatonal" ? "" : "7 6",
                    },
                }).addTo(mapa);
                if (capaRutaPortal.getBounds && capaRutaPortal.getBounds().isValid()) {
                    mapa.fitBounds(capaRutaPortal.getBounds(), { padding: [55, 55], maxZoom: 18 });
                }
                const tramos = (d.tramos_usados && d.tramos_usados.length)
                    ? (" · Vías: " + d.tramos_usados.join(" → "))
                    : "";
                const origenTxt = usaUbicacionPropia ? "desde tu ubicación" : "desde Campus Central (usa ◎ para cambiar tu origen)";
                mostrarMensajeEstado(
                    "Ruta a «" + ambiente.properties.nombre + "» " + origenTxt + ": "
                    + d.distancia_m + " m (~" + d.tiempo_min + " min a pie)" + tramos,
                    [
                        {
                            label: "Navegar en Google Maps ↗",
                            onClick: function () {
                                window.open(urlGoogleMaps(destLat, destLon), "_blank", "noopener,noreferrer");
                            }
                        },
                        {
                            label: "Limpiar ruta",
                            onClick: function () {
                                if (capaRutaPortal) { mapa.removeLayer(capaRutaPortal); capaRutaPortal = null; }
                                if (estadoMapa) estadoMapa.hidden = true;
                            }
                        }
                    ]
                );
            })
            .catch(function () {});
    }

    function crearVentana(ambiente) {
        const propiedades = ambiente.properties;
        const unidad = propiedades.unidad || {};
        const edificio = propiedades.edificio || {};
        const contenedorPopup = document.createElement("div");
        contenedorPopup.className = "ventana-oficina";

        const nombre = document.createElement("strong");
        nombre.textContent = propiedades.nombre;
        contenedorPopup.appendChild(nombre);

        const textoUnidad = unidad.nombre || unidad.sigla || "";
        if (textoUnidad) {
            const unidadTexto = document.createElement("span");
            unidadTexto.textContent = textoUnidad;
            contenedorPopup.appendChild(unidadTexto);
        }

        const edificioNombre = edificio.nombre || "Sin edificio";
        const edificioTexto = document.createElement("small");
        edificioTexto.textContent = "Edificio: " + edificioNombre + " · " + propiedades.piso_texto;
        contenedorPopup.appendChild(edificioTexto);

        if (propiedades.horario) {
            const horario = document.createElement("small");
            horario.textContent = "Horario: Lun a vie · " + propiedades.horario;
            contenedorPopup.appendChild(horario);
        }

        if (propiedades.telefono) {
            const telWrap = document.createElement("small");
            telWrap.textContent = "Tel.: ";
            const telLink = document.createElement("a");
            telLink.href = "tel:" + String(propiedades.telefono).replace(/\s+/g, "");
            telLink.textContent = propiedades.telefono;
            telLink.style.display = "inline";
            telLink.style.height = "auto";
            telLink.style.padding = "0";
            telLink.style.background = "transparent";
            telLink.style.color = "var(--color-enlace)";
            telLink.style.boxShadow = "none";
            telWrap.appendChild(telLink);
            contenedorPopup.appendChild(telWrap);
        }

        if (propiedades.servicios && propiedades.servicios.length) {
            const tramites = document.createElement("small");
            tramites.textContent = "Trámites: " + propiedades.servicios.join(", ");
            contenedorPopup.appendChild(tramites);
        }

        const accionesPop = document.createElement("div");
        accionesPop.className = "ventana-oficina-acciones";

        const btnRuta = document.createElement("button");
        btnRuta.type = "button";
        btnRuta.className = "btn-popup-ruta";
        btnRuta.textContent = "Cómo llegar";
        btnRuta.addEventListener("click", function () {
            trazarRutaHacia(ambiente);
        });
        accionesPop.appendChild(btnRuta);

        const coordsGmaps = ambiente.geometry && ambiente.geometry.coordinates;
        if (coordsGmaps) {
            accionesPop.appendChild(
                crearEnlaceGoogleMaps(coordsGmaps[1], coordsGmaps[0], "Navegar (Google Maps) ↗", "btn-popup-ruta")
            );
        }

        const enlace = document.createElement("a");
        enlace.href = propiedades.url_ficha;
        enlace.textContent = "Ver ficha completa →";
        accionesPop.appendChild(enlace);

        contenedorPopup.appendChild(accionesPop);

        return contenedorPopup;
    }

    function dibujarAmbiente(ambiente) {
        if (!ambiente.geometry) return null;
        const coordenadas = ambiente.geometry.coordinates;
        const propiedades = ambiente.properties;
        const marcador = window.L.circleMarker(
            [coordenadas[1], coordenadas[0]],
            {
                radius: 8,
                color: "var(--color-fondo)",
                weight: 3,
                fillColor: propiedades.tipo.color,
                fillOpacity: 1,
            }
        );
        marcador.bindPopup(crearVentana(ambiente));
        marcador.on("click", function () { seleccionarAmbiente(ambiente, false); });
        marcador.addTo(capaMarcadores);
        marcadores.set(propiedades.codigo, marcador);
        return marcador;
    }

    function filaAmbiente(ambiente) {
        const propiedades = ambiente.properties;
        const boton = document.createElement("button");
        boton.type = "button";
        boton.className = "resultado-oficina";
        boton.dataset.codigo = propiedades.codigo;
        if (seleccion === propiedades.codigo) boton.classList.add("is-selected");

        const punto = document.createElement("i");
        punto.className = "punto";
        punto.style.background = propiedades.tipo.color;

        const cuerpo = document.createElement("div");
        cuerpo.className = "resultado-cuerpo";

        const principal = document.createElement("strong");
        principal.textContent = propiedades.nombre;

        const partesDetalle = [];
        const unidad = propiedades.unidad && (propiedades.unidad.sigla || propiedades.unidad.nombre);
        if (unidad) partesDetalle.push(unidad);
        if (propiedades.edificio && propiedades.edificio.nombre) partesDetalle.push(propiedades.edificio.nombre);
        if (propiedades.piso_texto) partesDetalle.push(propiedades.piso_texto);
        const detalle = document.createElement("span");
        detalle.textContent = partesDetalle.join(" · ");

        const horario = document.createElement("small");
        horario.textContent = propiedades.horario ? "Lun a vie · " + propiedades.horario : "Sin horario registrado";

        cuerpo.append(principal, detalle, horario);

        const flecha = document.createElement("span");
        flecha.className = "flecha";
        flecha.setAttribute("aria-hidden", "true");
        flecha.textContent = "›";

        boton.append(punto, cuerpo, flecha);
        boton.addEventListener("click", function () {
            seleccionarAmbiente(ambiente, true);
        });
        return boton;
    }

    function crearVentanaEdificio(feature) {
        const p = feature.properties || {};
        const box = document.createElement("div");
        box.className = "ventana-oficina";

        const tit = document.createElement("strong");
        tit.textContent = p.nombre || "Edificio";
        box.appendChild(tit);

        const aliasTxt = (p.alias && p.alias.length) ? (p.alias[0] + " · " + p.codigo) : p.codigo;
        if (aliasTxt) {
            const sub = document.createElement("span");
            sub.textContent = aliasTxt;
            box.appendChild(sub);
        }

        const detalles = [];
        if (p.sede) detalles.push("Sede: " + p.sede);
        if (p.uso) detalles.push("Uso: " + p.uso);
        if (p.pisos !== null && p.pisos !== undefined) detalles.push("Pisos: " + (p.pisos === 0 ? "Planta baja" : p.pisos));
        if (typeof p.area_m2 === "number") detalles.push("Área: " + p.area_m2.toLocaleString("es-BO", { maximumFractionDigits: 1 }) + " m²");
        if (detalles.length) {
            const info = document.createElement("small");
            info.textContent = detalles.join(" · ");
            box.appendChild(info);
        }

        const oficinasEd = ambientes.filter(function (a) {
            return a.properties && a.properties.edificio && a.properties.edificio.codigo === p.codigo;
        });
        if (oficinasEd.length) {
            const wrap = document.createElement("div");
            wrap.className = "ventana-edificio-oficinas";
            const hdr = document.createElement("small");
            hdr.textContent = "Oficinas en este edificio (" + oficinasEd.length + "):";
            wrap.appendChild(hdr);
            oficinasEd.forEach(function (of) {
                const b = document.createElement("button");
                b.type = "button";
                b.textContent = of.properties.nombre + " (" + of.properties.piso_texto + ")";
                b.addEventListener("click", function () {
                    seleccionarAmbiente(of, true);
                });
                wrap.appendChild(b);
            });
            box.appendChild(wrap);
        }

        if (feature.geometry) {
            const limitesEd = window.L.geoJSON(feature).getBounds();
            if (limitesEd && limitesEd.isValid()) {
                const centroEd = limitesEd.getCenter();
                const accionesEd = document.createElement("div");
                accionesEd.className = "ventana-oficina-acciones";
                accionesEd.appendChild(
                    crearEnlaceGoogleMaps(centroEd.lat, centroEd.lng, "Navegar al edificio (Google Maps) ↗", "btn-popup-ruta")
                );
                box.appendChild(accionesEd);
            }
        }
        return box;
    }

    function ambientesVisibles() {
        return ambientes.filter(function (ambiente) {
            const p = ambiente.properties || {};
            if (sedeActual && (!p.sede || p.sede.codigo !== sedeActual)) return false;
            if (unidadActual && (!p.unidad || p.unidad.codigo !== unidadActual)) return false;
            if (edificioActual && (!p.edificio || p.edificio.codigo !== edificioActual)) return false;
            return true;
        });
    }

    function actualizarContadorOficinas(visibles) {
        const el = document.getElementById("contador-oficinas-texto");
        if (!el) return;
        const n = visibles.length;
        if (n === ambientes.length) {
            el.textContent = n + " oficinas publicadas";
        } else {
            el.textContent = n + " de " + ambientes.length + " oficinas";
        }
    }

    function renderizarMarcadores(ajustarVista) {
        if (capaMarcadores) mapa.removeLayer(capaMarcadores);
        if (capaSeleccion) {
            mapa.removeLayer(capaSeleccion);
            capaSeleccion = null;
        }
        capaMarcadores = window.L.featureGroup().addTo(mapa);
        marcadores = new Map();

        const visibles = ambientesVisibles();
        visibles.forEach(dibujarAmbiente);

        if (ajustarVista && marcadores.size > 0) {
            mapa.fitBounds(capaMarcadores.getBounds(), { padding: [50, 50], maxZoom: 17, animate: false });
        }
        if (seleccion) {
            const actual = visibles.find(function (a) { return a.properties.codigo === seleccion; });
            if (actual) destacarMarcador(actual);
        }
        actualizarFueraDeVista();
    }

    function renderizarLista() {
        if (!lista) return;
        lista.replaceChildren();
        const visibles = ambientesVisibles();
        actualizarContadorOficinas(visibles);

        if (visibles.length === 0) {
            const vacio = document.createElement("div");
            vacio.className = "estado-vacio";
            vacio.textContent = "No hay oficinas para los filtros seleccionados.";
            lista.appendChild(vacio);
            return;
        }
        visibles
            .slice()
            .sort(function (a, b) {
                return a.properties.nombre.localeCompare(b.properties.nombre, "es");
            })
            .forEach(function (ambiente) {
                lista.appendChild(filaAmbiente(ambiente));
            });
    }

    function destacarMarcador(ambiente) {
        if (capaSeleccion) mapa.removeLayer(capaSeleccion);
        if (!ambiente.geometry) return;
        const c = ambiente.geometry.coordinates;
        capaSeleccion = window.L.circleMarker([c[1], c[0]], {
            radius: 15,
            color: "var(--color-acento)",
            weight: 3,
            fillColor: "var(--color-acento)",
            fillOpacity: 0.18,
            interactive: false,
        }).addTo(mapa);
    }

    function seleccionarAmbiente(ambiente, centrar) {
        seleccion = ambiente.properties.codigo;
        if (centrar && ambiente.geometry) {
            const coordenadas = ambiente.geometry.coordinates;
            mapa.setView([coordenadas[1], coordenadas[0]], 18);
        }
        destacarMarcador(ambiente);
        if (lista) {
            lista.querySelectorAll(".resultado-oficina").forEach(function (fila) {
                fila.classList.toggle("is-selected", fila.dataset.codigo === seleccion);
            });
        }
        const marcador = marcadores.get(seleccion);
        if (marcador) marcador.openPopup();
    }

    function actualizarFueraDeVista() {
        if (!fueraVista || !marcadores.size) {
            if (fueraVista) fueraVista.hidden = true;
            return;
        }
        let fuera = 0;
        marcadores.forEach(function (marcador) {
            if (!mapa.getBounds().contains(marcador.getLatLng())) fuera += 1;
        });
        if (fuera > 0) {
            fueraVista.hidden = false;
            fueraVista.textContent = fuera + " oficinas fuera de esta vista · ";
            const enlace = document.createElement("button");
            enlace.type = "button";
            enlace.textContent = "Ver todas";
            enlace.addEventListener("click", function () {
                mapa.fitBounds(capaMarcadores.getBounds(), { padding: [40, 40], maxZoom: 17 });
            });
            fueraVista.appendChild(enlace);
        } else {
            fueraVista.hidden = true;
        }
    }

    const btnCapas = document.getElementById("btn-capas-portal");
    const menuCapas = document.getElementById("capas-portal-menu");
    const listaCapasUI = document.getElementById("capas-portal-lista");
    if (btnCapas && menuCapas) {
        btnCapas.addEventListener("click", function () {
            const abierto = !menuCapas.hidden;
            menuCapas.hidden = abierto;
            btnCapas.setAttribute("aria-expanded", abierto ? "false" : "true");
        });
    }

    const navOficinas = document.getElementById("nav-oficinas");
    const selUnidad = document.getElementById("filter-unidad");
    const selEdificio = document.getElementById("filter-edificio");
    const coordsEl = document.getElementById("portal-coords");
    const fitAllBtn = document.getElementById("fit-all-map");

    function latLonAUtm20S(lat, lon) {
        const a = 6378137.0, f = 1 / 298.257223563, k0 = 0.9996;
        const e2 = f * (2 - f), ep2 = e2 / (1 - e2);
        const phi = lat * Math.PI / 180, lam = lon * Math.PI / 180, lam0 = -63.0 * Math.PI / 180;
        const sPhi = Math.sin(phi), cPhi = Math.cos(phi), tPhi = Math.tan(phi);
        const N = a / Math.sqrt(1 - e2 * sPhi * sPhi);
        const T = tPhi * tPhi, C = ep2 * cPhi * cPhi, A = cPhi * (lam - lam0);
        const M = a * (
            (1 - e2 / 4 - 3 * e2 * e2 / 64 - 5 * e2 * e2 * e2 / 256) * phi
            - (3 * e2 / 8 + 3 * e2 * e2 / 32 + 45 * e2 * e2 * e2 / 1024) * Math.sin(2 * phi)
            + (15 * e2 * e2 / 256 + 45 * e2 * e2 * e2 / 1024) * Math.sin(4 * phi)
            - (35 * e2 * e2 * e2 / 3072) * Math.sin(6 * phi)
        );
        const este = k0 * N * (A + (1 - T + C) * Math.pow(A, 3) / 6 + (5 - 18 * T + T * T + 72 * C - 58 * ep2) * Math.pow(A, 5) / 120) + 500000.0;
        let norte = k0 * (M + N * tPhi * (A * A / 2 + (5 - T + 9 * C + 4 * C * C) * Math.pow(A, 4) / 24 + (61 - 58 * T + T * T + 600 * C - 330 * ep2) * Math.pow(A, 6) / 720));
        if (lat < 0) norte += 10000000.0;
        return { este: este, norte: norte };
    }

    function actualizarPortalCoordsWgs84(lat, lon) {
        if (!coordsEl) return;
        const utm = latLonAUtm20S(lat, lon);
        coordsEl.textContent = "WGS 84 (EPSG:4326): " + lat.toFixed(5) + "°, " + lon.toFixed(5)
            + "° · UTM 20S: E " + utm.este.toFixed(0) + ", N " + utm.norte.toFixed(0);
    }

    if (coordsEl) {
        const cIni = mapa.getCenter();
        actualizarPortalCoordsWgs84(cIni.lat, cIni.lng);
        mapa.on("mousemove", function (ev) {
            if (!ev || !ev.latlng) return;
            actualizarPortalCoordsWgs84(ev.latlng.lat, ev.latlng.lng);
        });
    }

    if (fitAllBtn) {
        fitAllBtn.addEventListener("click", function () {
            const g = window.L.featureGroup();
            if (capaEdificios) g.addLayer(capaEdificios);
            if (capaMarcadores) g.addLayer(capaMarcadores);
            if (g.getBounds().isValid()) mapa.fitBounds(g.getBounds(), { padding: [45, 45], maxZoom: 17 });
        });
    }

    if (selUnidad) {
        selUnidad.addEventListener("change", function () {
            unidadActual = selUnidad.value || "";
            renderizarMarcadores(true);
            renderizarLista();
        });
    }
    if (selEdificio) {
        selEdificio.addEventListener("change", function () {
            edificioActual = selEdificio.value || "";
            renderizarMarcadores(true);
            renderizarLista();
        });
    }

    function llenarFiltrosSelects() {
        if (selUnidad) {
            const unidadesMap = new Map();
            ambientes.forEach(function (a) {
                const u = a.properties && a.properties.unidad;
                if (u && u.codigo) unidadesMap.set(u.codigo, u.sigla ? u.sigla + " · " + u.nombre : u.nombre);
            });
            selUnidad.replaceChildren();
            const o0 = document.createElement("option");
            o0.value = "";
            o0.textContent = "Todas las unidades";
            selUnidad.appendChild(o0);
            Array.from(unidadesMap.entries()).sort(function (a, b) { return a[1].localeCompare(b[1], "es"); }).forEach(function (par) {
                const opt = document.createElement("option");
                opt.value = par[0];
                opt.textContent = par[1];
                selUnidad.appendChild(opt);
            });
        }
        if (selEdificio) {
            const edMap = new Map();
            edificiosLista.forEach(function (f) {
                const p = f.properties || {};
                if (p.codigo) edMap.set(p.codigo, p.nombre);
            });
            ambientes.forEach(function (a) {
                const e = a.properties && a.properties.edificio;
                if (e && e.codigo && !edMap.has(e.codigo)) edMap.set(e.codigo, e.nombre);
            });
            selEdificio.replaceChildren();
            const o0 = document.createElement("option");
            o0.value = "";
            o0.textContent = "Todos los edificios";
            selEdificio.appendChild(o0);
            Array.from(edMap.entries()).sort(function (a, b) { return a[1].localeCompare(b[1], "es"); }).forEach(function (par) {
                const opt = document.createElement("option");
                opt.value = par[0];
                opt.textContent = par[1];
                selEdificio.appendChild(opt);
            });
        }
    }

    if (navOficinas) {
        navOficinas.addEventListener("click", function (ev) {
            ev.preventDefault();
            if (buscador && buscador.value) {
                buscador.value = "";
                if (ayuda) ayuda.hidden = true;
            }
            sedeActual = "";
            unidadActual = "";
            edificioActual = "";
            if (selUnidad) selUnidad.value = "";
            if (selEdificio) selEdificio.value = "";
            document.querySelectorAll("[data-sede]").forEach(function (b) {
                b.classList.toggle("is-active", !b.dataset.sede);
            });
            renderizarMarcadores(true);
            renderizarLista();
            if (buscador) buscador.focus();
            if (lista) lista.scrollTop = 0;
        });
    }

    function crearItemCapaPortal(etiqueta, color, checked, onChange) {
        if (!listaCapasUI) return;
        const lbl = document.createElement("label");
        lbl.className = "capas-portal-item";
        const chk = document.createElement("input");
        chk.type = "checkbox";
        chk.checked = Boolean(checked);
        chk.addEventListener("change", function () { onChange(chk.checked); });
        const sw = document.createElement("span");
        sw.className = "capas-portal-swatch";
        sw.style.background = color || "#143560";
        const txt = document.createElement("span");
        txt.textContent = etiqueta;
        lbl.append(chk, sw, txt);
        listaCapasUI.appendChild(lbl);
    }

    function cargarCapasSincronizadas() {
        if (listaCapasUI) listaCapasUI.replaceChildren();
        const verCampusIni = portalCfg.mostrar_campus_uagrm !== false;
        const verEdificiosIni = portalCfg.mostrar_edificios !== false;
        if (verCampusIni) {
            crearItemCapaPortal("Perímetro Campus UAGRM (45.5 ha)", "#991b1b", true, function (on) {
                if (!capaCampus) return;
                if (on) capaCampus.addTo(mapa);
                else mapa.removeLayer(capaCampus);
            });
        }
        if (verEdificiosIni) {
            crearItemCapaPortal("Edificios del Vicerrectorado", "#143560", true, function (on) {
                if (!capaEdificios) return;
                if (on) capaEdificios.addTo(mapa);
                else mapa.removeLayer(capaEdificios);
            });
        }
        crearItemCapaPortal("Oficinas del Vicerrectorado", "#8f1629", true, function (on) {
            if (!capaMarcadores) return;
            if (on) capaMarcadores.addTo(mapa);
            else mapa.removeLayer(capaMarcadores);
        });

        const urlCapas = contenedor.dataset.urlCapasSig;
        if (!urlCapas) return;
        fetch(urlCapas)
            .then(function (r) { return r.ok ? r.json() : { capas: [] }; })
            .then(function (data) {
                const publicadas = (data.capas || []).filter(function (c) {
                    if (c.key === "sys:ambientes" || c.key === "sys:edificios") return false;
                    return c.es_sistema ? Number(c.total || 0) > 0 : c.publicada === true;
                });
                function construirPopupExtra(titulo, subtitulo) {
                    const box = document.createElement("div");
                    const strong = document.createElement("strong");
                    strong.textContent = titulo;
                    box.appendChild(strong);
                    if (subtitulo) {
                        box.appendChild(document.createElement("br"));
                        const small = document.createElement("small");
                        small.textContent = subtitulo;
                        box.appendChild(small);
                    }
                    return box;
                }

                function cargarYMostrarCapaExtra(c, color) {
                    return fetch("/api/sig/capas/" + encodeURIComponent(c.key) + "/geojson/")
                        .then(function (rr) { return rr.json(); })
                        .then(function (fc) {
                            const lyr = window.L.geoJSON(fc, {
                                pointToLayer: function (f, ll) {
                                    return window.L.circleMarker(ll, {
                                        radius: 6,
                                        fillColor: (f.properties && f.properties.color) || color,
                                        color: "#ffffff",
                                        weight: 1.5,
                                        fillOpacity: 0.92,
                                    });
                                },
                                style: function () {
                                    return { color: color, fillColor: color, weight: 2.2, fillOpacity: 0.25 };
                                },
                                onEachFeature: function (f, l) {
                                    const p = f.properties || {};
                                    const tit = p.nombre || p.codigo || c.nombre;
                                    const desc = p.tipo || p.categoria || p.superficie || "";
                                    l.bindPopup(construirPopupExtra(tit, desc));
                                }
                            }).addTo(mapa);
                            capasExtraLeaflet.set(c.key, lyr);
                            if (capaMarcadores && capaMarcadores.bringToFront) capaMarcadores.bringToFront();
                            return lyr;
                        });
                }

                publicadas.forEach(function (c) {
                    const color = (c.simbologia && c.simbologia.color) || "#1F6FEB";
                    const activarInicial = c.visible !== false;
                    crearItemCapaPortal(c.nombre + " (" + (c.total || 0) + ")", color, activarInicial, function (on) {
                        const existente = capasExtraLeaflet.get(c.key);
                        if (on) {
                            if (existente) existente.addTo(mapa);
                            else cargarYMostrarCapaExtra(c, color);
                        } else if (existente) {
                            mapa.removeLayer(existente);
                        }
                    });
                    if (activarInicial) cargarYMostrarCapaExtra(c, color);
                });
            })
            .catch(function () {});
    }

    async function cargarDatos() {
        if (estadoMapa) estadoMapa.hidden = true;
        try {
            const urls = [contenedor.dataset.urlAmbientes, contenedor.dataset.urlEdificios];
            const respuestas = await Promise.all(urls.map(function (url) { return fetch(url); }));
            respuestas.forEach(function (respuesta) {
                if (!respuesta.ok) throw new Error("respuesta_no_ok");
            });
            const datosAmbientes = await respuestas[0].json();
            const datosEdificios = await respuestas[1].json();
            ambientes = datosAmbientes.features || [];
            edificiosLista = datosEdificios.features || [];
            llenarFiltrosSelects();

            if (contenedor.dataset.urlCampus && portalCfg.mostrar_campus_uagrm !== false) {
                fetch(contenedor.dataset.urlCampus)
                    .then(function (r) { return r.ok ? r.json() : null; })
                    .then(function (fcCampus) {
                        if (!fcCampus) return;
                        if (capaCampus) mapa.removeLayer(capaCampus);
                        capaCampus = window.L.geoJSON(fcCampus, {
                            style: {
                                color: "#991b1b",
                                weight: 2.4,
                                dashArray: "8 5",
                                fillColor: "#143560",
                                fillOpacity: 0.08,
                            },
                            interactive: true,
                            onEachFeature: function (f, l) {
                                if (f.properties && f.properties.nombre) {
                                    l.bindTooltip(f.properties.nombre + (f.properties.area_ha ? " · " + f.properties.area_ha + " ha" : ""), { sticky: true });
                                }
                            }
                        }).addTo(mapa);
                        if (capaCampus.bringToBack) capaCampus.bringToBack();
                    })
                    .catch(function () {});
            }

            if (capaEdificios) mapa.removeLayer(capaEdificios);
            if (portalCfg.mostrar_edificios !== false) {
                capaEdificios = window.L.geoJSON(datosEdificios, {
                    style: {
                        color: "var(--mapa-edificio-borde)",
                        fillColor: "var(--mapa-edificio)",
                        fillOpacity: 0.35,
                        weight: 1.5,
                    },
                    onEachFeature: function (feature, layer) {
                        const alias = feature.properties.alias || [];
                        const etiqueta = alias[0] || feature.properties.nombre;
                        if (etiqueta) layer.bindTooltip(etiqueta, { sticky: true });
                        layer.bindPopup(crearVentanaEdificio(feature));
                    },
                }).addTo(mapa);
            }

            mapa.on("moveend zoomend", actualizarFueraDeVista);
            renderizarMarcadores(true);
            renderizarLista();
            cargarCapasSincronizadas();

            const seleccionInicial = contenedor.dataset.seleccion;
            if (seleccionInicial) {
                const inicial = ambientes.find(function (ambiente) {
                    return ambiente.properties.codigo === seleccionInicial;
                });
                if (inicial) seleccionarAmbiente(inicial, true);
            }
        } catch (error) {
            crearEstadoError();
        }
    }

    document.querySelectorAll("[data-sede]").forEach(function (boton) {
        boton.addEventListener("click", function () {
            sedeActual = boton.dataset.sede || "";
            document.querySelectorAll("[data-sede]").forEach(function (otro) {
                otro.classList.toggle("is-active", otro === boton);
            });
            renderizarMarcadores(true);
            renderizarLista();
        });
    });

    let temporizador = null;
    if (buscador) {
        buscador.addEventListener("input", function () {
            window.clearTimeout(temporizador);
            const q = buscador.value.trim();
            if (q.length > 0 && q.length < 2) {
                if (ayuda) {
                    ayuda.hidden = false;
                    ayuda.textContent = "Escribe al menos 2 letras para buscar.";
                }
                return;
            }
            if (ayuda) ayuda.hidden = true;
            temporizador = window.setTimeout(function () {
                if (q.length === 0) {
                    renderizarLista();
                    return;
                }
                fetch(contenedor.dataset.urlBuscar + "?q=" + encodeURIComponent(q))
                    .then(function (respuesta) {
                        if (!respuesta.ok) throw new Error("consulta_corta");
                        return respuesta.json();
                    })
                    .then(function (datos) {
                        if (datos.total === 0) {
                            lista.replaceChildren();
                            const vacio = document.createElement("div");
                            vacio.className = "estado-sin-resultados";
                            vacio.textContent =
                                "No encontramos oficinas para «" + q +
                                "». Prueba con el nombre de la unidad o un trámite, por ejemplo «títulos» o «becas».";
                            lista.appendChild(vacio);
                            return;
                        }
                        lista.replaceChildren();
                        datos.resultados.forEach(function (resultado) {
                            const existente = ambientes.find(function (ambiente) {
                                return ambiente.properties.codigo === resultado.codigo;
                            });
                            if (existente) lista.appendChild(filaAmbiente(existente));
                        });
                    })
                    .catch(function () {
                        if (lista) {
                            lista.replaceChildren();
                            const error = document.createElement("div");
                            error.className = "estado-error";
                            error.textContent = "No se pudo cargar el mapa.";
                            lista.appendChild(error);
                        }
                    });
            }, 250);
        });
    }

    cargarDatos();
})();
