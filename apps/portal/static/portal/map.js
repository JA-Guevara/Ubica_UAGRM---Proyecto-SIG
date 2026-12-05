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
    let capaEdificios = null;
    let capaMarcadores = null;
    let capaSeleccion = null;
    let ubicacionUsuario = null;
    let ambientes = [];
    let marcadores = new Map();
    let seleccion = null;
    let sedeActual = "";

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

    const mapasBaseEl = document.getElementById("mapas-base");
    const mapasBase = mapasBaseEl ? JSON.parse(mapasBaseEl.textContent) : {};
    const cfgCalles = mapasBase.calles || {};
    const cfgSatelite = mapasBase.satelite || cfgCalles;

    const mapaBase = window.L.tileLayer(cfgCalles.url || "", {
        maxZoom: Number(cfgCalles.zoom_max) || 19,
        attribution: cfgCalles.atribucion || "",
    });
    if (cfgCalles.url) {
        mapaBase.addTo(mapa);
    }
    capaMapa = mapaBase;

    const satelite = window.L.tileLayer(cfgSatelite.url || "", {
        maxZoom: Number(cfgSatelite.zoom_max) || 19,
        attribution: cfgSatelite.atribucion || "",
    });

    document.querySelectorAll("[data-base]").forEach(function (boton) {
        const claveBase = (boton.dataset.base === "satellite" || boton.dataset.base === "satelite")
            ? "satelite"
            : "calles";
        if (mapasBase[claveBase] && mapasBase[claveBase].nombre) {
            boton.textContent = mapasBase[claveBase].nombre;
        }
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

    function obtenerUbicacion() {
        if (!navigator.geolocation) {
            if (estadoMapa) {
                estadoMapa.hidden = false;
                estadoMapa.textContent = "No pudimos obtener tu ubicación. Revisa el permiso del navegador.";
            }
            return;
        }
        navigator.geolocation.getCurrentPosition(function (position) {
            const punto = [position.coords.latitude, position.coords.longitude];
            if (ubicacionUsuario) mapa.removeLayer(ubicacionUsuario);
            ubicacionUsuario = window.L.circleMarker(punto, {
                radius: 8,
                color: "var(--color-fondo)",
                weight: 3,
                fillColor: "var(--color-foco)",
                fillOpacity: 1,
            }).addTo(mapa);
            mapa.setView(punto, 17);

            const visibles = ambientesVisibles().filter(function (ambiente) {
                return ambiente.geometry && ambiente.geometry.coordinates;
            });
            let cercano = null;
            visibles.forEach(function (ambiente) {
                const coordenadas = ambiente.geometry.coordinates;
                const destino = [coordenadas[1], coordenadas[0]];
                const distancia = distanciaLineaRecta(punto, destino);
                if (!cercano || distancia < cercano.distancia) {
                    cercano = { ambiente: ambiente, distancia: distancia };
                }
            });
            if (cercano) {
                const metros = cercano.distancia < 1000
                    ? Math.round(cercano.distancia) + " m"
                    : (cercano.distancia / 1000).toFixed(1) + " km";
                seleccionarAmbiente(cercano.ambiente, false);
                if (estadoMapa) {
                    estadoMapa.hidden = false;
                    estadoMapa.textContent =
                        "La oficina más cercana es «" +
                        cercano.ambiente.properties.nombre +
                        "», a " + metros + " en línea recta.";
                }
            }
        }, function () {
            if (estadoMapa) {
                estadoMapa.hidden = false;
                estadoMapa.textContent = "No pudimos obtener tu ubicación. Revisa el permiso del navegador.";
            }
        }, { enableHighAccuracy: true, timeout: 10000 });
    }

    const locateBtn = document.getElementById("locate-map");
    if (locateBtn) locateBtn.addEventListener("click", obtenerUbicacion);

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

        if (propiedades.servicios && propiedades.servicios.length) {
            const tramites = document.createElement("small");
            tramites.textContent = "Trámites: " + propiedades.servicios.join(", ");
            contenedorPopup.appendChild(tramites);
        }

        const enlace = document.createElement("a");
        enlace.href = propiedades.url_ficha;
        enlace.textContent = "Ver ficha completa →";
        contenedorPopup.appendChild(enlace);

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

    function ambientesVisibles() {
        return ambientes.filter(function (ambiente) {
            if (!sedeActual) return true;
            const sede = ambiente.properties.sede;
            return sede && sede.codigo === sedeActual;
        });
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

        if (visibles.length === 0) {
            const vacio = document.createElement("div");
            vacio.className = "estado-vacio";
            vacio.textContent = "Todavía no hay oficinas publicadas. Vuelve pronto.";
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

            if (capaEdificios) mapa.removeLayer(capaEdificios);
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
                },
            }).addTo(mapa);

            mapa.on("moveend zoomend", actualizarFueraDeVista);
            renderizarMarcadores(true);
            renderizarLista();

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
