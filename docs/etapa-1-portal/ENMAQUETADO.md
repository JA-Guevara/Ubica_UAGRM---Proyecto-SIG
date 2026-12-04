# Enmaquetado · Etapa 1 · CU-01 · Portal público, acceso del personal y administración

Guía visual del paquete `UbicaUAGRM/docs/etapa-1-portal` (v1.1, 2026-12-04). Cada pantalla se arma con los componentes que ya existen; los estados y textos de esta guía son obligatorios y no se cambian sin acuerdo.

Sistema visual: Variables de apps/portal/static/portal/css/tokens.css: tema claro por defecto y oscuro con [data-theme="dark"] en <html>. Marca: azul UAGRM #143560, vino #78213f, oro #d7b76b. Ningún color fijo fuera de tokens.css. Capturas de referencia en docs/etapa-1-portal/capturas/.

## P1-inicio · Portal público · mapa y búsqueda
Ruta: `/` · Endpoints: E1, E2, E3, E4 · Tareas: W1.2

Que un visitante encuentre una oficina por nombre, sigla o trámite, la vea en el mapa y llegue a su ficha en dos clics.

### Quién la usa

| Rol | Qué puede hacer |
|---|---|
| Visitante | Buscar, filtrar por sede, ver el mapa, usar Cerca de mí, cambiar tema y abrir fichas |
| Personal con sesión | Lo mismo; el botón del encabezado dice «Ir al panel» en vez de «Acceso del personal» |

### Estructura

```text
┌ [escudo] UbicaUAGRM · Universidad Autónoma Gabriel René Moreno      Mapa  Oficinas  [☼]  [Acceso del personal] ┐
│ ┌ Lateral 400 px ──────────────┐ ┌ Mapa ──────────────────────────────────────────────────────────────┐ │
│ │ ¿Qué oficina buscas?         │ │ [Mapa|Satélite]                                          [+][−]     │ │
│ │ Oficinas del Vicerrectorado… │ │     polígonos de edificios + puntos por categoría       [◎]         │ │
│ │ [⌕ Busca por oficina, sigla…]│ │            ┌ ventana de la oficina seleccionada ┐                    │ │
│ │ (Todas·10)(Campus·8)(CU·1)…  │ │            │ nombre · unidad · edificio · horario│                   │ │
│ │ 10 oficinas publicadas       │ │            │ [Ver ficha completa →]              │                   │ │
│ │ • Dirección de Calidad…  ›   │ │ ┌ Leyenda ┐                       [2 oficinas fuera de esta vista] │ │
│ │ • Dpto. de Títulos (sel.) ›  │ │ └─────────┘ escala 50 m                     © OpenStreetMap         │ │
│ └──────────────────────────────┘ └────────────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Componentes a reutilizar (no inventes otros)

| Elemento | Web | Móvil |
|---|---|---|
| Plantilla base (encabezado, mensajes, pie) a reescribir con la marca nueva | `UbicaUAGRM/apps/portal/templates/portal/base.html` | — |
| Portal actual: lateral con buscador, pestañas y lista; leyenda; controles | `UbicaUAGRM/apps/portal/templates/portal/home.html` | — |
| Lógica de mapa actual (Leaflet, marcadores, búsqueda local, cerca de mí, leyenda) a reescribir | `UbicaUAGRM/apps/portal/static/portal/map.js` | — |
| Escudo UAGRM | `UbicaUAGRM/apps/portal/static/portal/images/uagrm-escudo.png` | — |

### Estados

| Estado | Qué se muestra | Texto exacto |
|---|---|---|
| cargando | Lista con 5 filas en esqueleto y mapa con el fondo cargado; el buscador ya se puede usar | Cargando oficinas… |
| datos | Lista ordenada por nombre, edificios y puntos en el mapa, leyenda y contador por sede |  |
| vacio | No hay ninguna oficina publicada | Todavía no hay oficinas publicadas. Vuelve pronto. |
| error | Mensaje sobre el mapa y en la lista, con botón | No se pudo cargar el mapa. [Reintentar] |
| busqueda_sin_resultados | F1a: mensaje en lugar de la lista | No encontramos oficinas para «{q}». Prueba con el nombre de la unidad o un trámite, por ejemplo «títulos» o «becas». |
| consulta_corta | F1b: ayuda bajo el buscador; no se llama a la API | Escribe al menos 2 letras para buscar. |
| seleccion | Fila resaltada con borde --color-acento, punto con anillo y ventana abierta; con ?ambiente=<codigo> pasa al cargar |  |
| ubicacion_denegada | F2a: aviso breve sobre el mapa | No pudimos obtener tu ubicación. Revisa el permiso del navegador. |
| cerca_de_mi | Punto azul con halo y la oficina más cercana seleccionada | La oficina más cercana es «{nombre}», a {distancia} en línea recta. |

### Textos exactos

| Dónde | Texto |
|---|---|
| Título del lateral | ¿Qué oficina buscas? |
| Subtítulo | Oficinas del Vicerrectorado en los predios de la UAGRM. |
| Buscador (placeholder) | Busca por oficina, sigla o trámite (p. ej. títulos, becas) |
| Filtros por sede | Todas · {n} · Campus · {n} · Ciudad Universitaria · {n} · Museo · {n} (solo sedes con oficinas) |
| Contador | {n} oficinas publicadas · Ordenadas por nombre |
| Fila de resultado | {nombre} / {sigla o unidad} · {edificio} · {piso_texto} / Lun a vie · {horario} |
| Ventana del mapa | {nombre} / {unidad} / Edificio: {edificio} · {piso_texto} / Horario: Lun a vie · {horario} / Trámites: {servicios} / [Ver ficha completa →] |
| Selector de mapa base | Mapa · Satélite |
| Botón cerca de mí (aria-label) | Cerca de mí |
| Leyenda | Leyenda / Oficina administrativa / Edificio del Vicerrectorado / Tu ubicación |
| Aviso fuera de vista | {n} oficinas fuera de esta vista · Ver todas |
| Encabezado | UbicaUAGRM · Universidad Autónoma Gabriel René Moreno · Mapa · Oficinas · Acceso del personal |
| Título de la pestaña | UbicaUAGRM · Mapa de oficinas de la UAGRM |

### Responsivo

- **Web:** Lateral fijo de 400 px a la izquierda y mapa a pantalla completa; el lateral hace scroll propio.
- **Móvil:** Menos de 768 px: mapa arriba (≈ 50 % de alto) y hoja inferior con buscador y lista que se desliza; el encabezado muestra escudo, nombre, botón de tema y menú.

Datos de ejemplo: `contrato/fixtures/inicio_contexto.json`, `contrato/fixtures/api_ambientes.json`, `contrato/fixtures/api_edificios.json`, `contrato/fixtures/api_buscar.json`, `contrato/fixtures/api_buscar_vacio.json`, `contrato/fixtures/error_consulta_corta.json`

Referencia visual: `docs/etapa-1-portal/capturas/inicio-claro.png · docs/etapa-1-portal/capturas/inicio-oscuro.png · docs/etapa-1-portal/capturas/inicio-movil.png` · `docs/etapa-1-portal/maqueta/maqueta-CU-01.html?p=inicio`

## P2-ficha · Ficha pública de la oficina
Ruta: `/oficina/<codigo>/` · Endpoints: E5, E6 · Tareas: W1.3

Mostrar todo lo que un visitante necesita para ir a una oficina, con una URL fija que el QR de la puerta abre en el celular (ítem 21).

### Quién la usa

| Rol | Qué puede hacer |
|---|---|
| Visitante | Ver datos, ubicación, compartir y descargar el QR |

### Estructura

```text
Mapa › Oficinas › {nombre}
{nombre} (h1)                                   [Ver en el mapa] [Compartir]
{unidad padre} · Vicerrectorado
┌ Datos de la oficina ─────────────┐ ┌ Ubicación ───────────┐
│ Edificio · Piso · Horario ·       │ │ minimapa con edificio │
│ Teléfono · Sede · Código          │ │ lat, lon · WGS84      │
└───────────────────────────────────┘ └───────────────────────┘
┌ Trámites y servicios ─────────────┐ ┌ Abre esta ficha en tu celular ┐
│ (chips) + descripción             │ │ [QR]  texto  [Descargar QR]   │
└───────────────────────────────────┘ └───────────────────────────────┘
Última verificación en campo: dd/mm/aaaa · Datos del grupo {grupo}
```

### Componentes a reutilizar (no inventes otros)

| Elemento | Web | Móvil |
|---|---|---|
| Plantilla base y clases .tarjeta, .btn, .pill (base.css) | `UbicaUAGRM/apps/portal/templates/portal/base.html` | — |
| Escudo UAGRM | `UbicaUAGRM/apps/portal/static/portal/images/uagrm-escudo.png` | — |

### Estados

| Estado | Qué se muestra | Texto exacto |
|---|---|---|
| datos | Ficha completa con minimapa (Leaflet, sin controles de zoom con rueda) y QR |  |
| cargando | Solo el minimapa muestra su fondo mientras cargan las teselas; el resto es HTML del servidor |  |
| vacio | Campos sin dato | Sin teléfono registrado · Sin horario registrado · Sin trámites registrados |
| error | 404 con la plantilla 404.html | No encontramos esa oficina. Puede que el enlace esté mal escrito o que la oficina ya no esté publicada. [Volver al mapa] |
| sin_verificar | Nota al pie cuando verificado_en es nulo | Esta oficina todavía no se verificó en campo. |
| compartido | Tras pulsar Compartir sin Web Share: el enlace se copia | Enlace copiado. |

### Textos exactos

| Dónde | Texto |
|---|---|
| Migas | Mapa › Oficinas › {nombre} |
| Botones | Ver en el mapa · Compartir · Descargar QR |
| Bloques | Datos de la oficina · Trámites y servicios · Ubicación · Abre esta ficha en tu celular |
| Etiquetas de datos | Edificio · Piso · Horario · Teléfono · Sede · Código |
| Texto del QR | Escanea el código o imprímelo para pegarlo en la puerta de la oficina. |
| Pie | Última verificación en campo: {dd/mm/aaaa} · Datos del grupo {grupo} |
| Título de la pestaña | {nombre} · UbicaUAGRM |

### Responsivo

- **Web:** Dos columnas (contenido 1fr + 360 px).
- **Móvil:** Una columna: título, botones, datos, ubicación, QR y trámites.

Datos de ejemplo: `contrato/fixtures/ficha_contexto.json`, `contrato/fixtures/error_ambiente_no_encontrado.json`, `contrato/fixtures/qr_respuesta.json`

Referencia visual: `docs/etapa-1-portal/capturas/ficha.png` · `docs/etapa-1-portal/maqueta/maqueta-CU-01.html?p=ficha`

## P3-acceso · Acceso del personal
Ruta: `/acceso/` · Endpoints: E7, E8 · Tareas: W1.4

Que el personal autorizado entre al panel; nadie más.

### Quién la usa

| Rol | Qué puede hacer |
|---|---|
| Editor / Administrador | Iniciar sesión y llegar al panel (o a next) |
| Visitante o cuenta sin staff | Ver la pantalla; no entra |

### Estructura

```text
┌ Panel de marca (azul, 52 %) ───────────────┐ ┌ Formulario ─────────────────────┐
│ [escudo] UbicaUAGRM                        │ │ Iniciar sesión                  │
│                                            │ │ Usa la cuenta que te asignó…    │
│ Acceso del personal (serif, grande)        │ │ [alerta de error]               │
│ Administra las oficinas…                   │ │ Usuario [            ]          │
│ • Publica o retira oficinas…               │ │ Contraseña [        ] Mostrar   │
│ • Corrige datos y ubicaciones…             │ │ [        Ingresar        ]      │
│ • Imprime el código QR…                    │ │ ← Volver al mapa   Solo personal│
│ (contornos de edificios en oro, de fondo)  │ └─────────────────────────────────┘
└────────────────────────────────────────────┘
```

### Componentes a reutilizar (no inventes otros)

| Elemento | Web | Móvil |
|---|---|---|
| Pantalla de acceso actual (estructura auth-shell / auth-card) a reescribir | `UbicaUAGRM/apps/portal/templates/portal/login.html` | — |
| Escudo UAGRM | `UbicaUAGRM/apps/portal/static/portal/images/uagrm-escudo.png` | — |

### Estados

| Estado | Qué se muestra | Texto exacto |
|---|---|---|
| datos | Formulario vacío con foco en Usuario |  |
| cargando | Al enviar: botón deshabilitado con texto de espera | Ingresando… |
| error | F3a: alerta roja sobre los campos | Usuario o contraseña incorrectos. Vuelve a intentarlo. |
| sin_permiso | F3b: alerta roja | Tu cuenta no tiene acceso al panel. Pide permisos al administrador del sistema. |
| sesion_cerrada | Mensaje tras salir (se muestra en el portal) | Cerraste sesión. |

Estados que no aplican: vacio no aplica: el formulario siempre se muestra.

### Textos exactos

| Dónde | Texto |
|---|---|
| Panel de marca | Acceso del personal / Administra las oficinas, los edificios y lo que se publica en el mapa universitario. / Publica o retira oficinas del mapa público · Corrige datos y ubicaciones en WGS84 · Imprime el código QR de cada oficina |
| Pie del panel de marca | Sistema de Información Geográfica · INF442 · 2-2026 |
| Formulario | Iniciar sesión / Usa la cuenta que te asignó el administrador del sistema. / Usuario / Contraseña / Mostrar (Ocultar) / Ingresar |
| Enlaces | ← Volver al mapa público · Solo personal autorizado |
| Título de la pestaña | Acceso del personal · UbicaUAGRM |

### Responsivo

- **Web:** Dos columnas: marca 52 % y formulario centrado (tarjeta de 420 px).
- **Móvil:** Solo el formulario, con el escudo y «UbicaUAGRM» arriba; el panel de marca se oculta.

Datos de ejemplo: `contrato/fixtures/acceso_contexto.json`, `contrato/fixtures/error_credenciales_invalidas.json`, `contrato/fixtures/error_cuenta_sin_permiso.json`, `contrato/fixtures/salir_respuesta.json`

Referencia visual: `docs/etapa-1-portal/capturas/acceso.png` · `docs/etapa-1-portal/maqueta/maqueta-CU-01.html?p=acceso`

## P4-panel · Panel · oficinas del grupo
Ruta: `/panel/` · Endpoints: E9, E10 · Tareas: W1.5

Ver de un vistazo qué oficinas del grupo están publicadas, en borrador o sin verificar, y publicarlas o retirarlas.

### Quién la usa

| Rol | Qué puede hacer |
|---|---|
| Editor | Ver, editar, publicar y retirar solo las oficinas de su grupo; ver su QR |
| Administrador | Lo mismo para todos los grupos (columna Grupo visible) y enlaces a Usuarios en el admin |

### Estructura

```text
┌ Encabezado: marca · Ver mapa público ↗ · [☼] · (editor_vice · Editor) · [Cerrar sesión] ┐
│ Menú 232 px            │ Oficinas del Vicerrectorado                 [Administración completa ↗] │
│ Panel: Oficinas        │ Grupo 5 · Vicerrectorado (2) · solo ves y editas las oficinas de tu grupo │
│ Administración ↗:      │ [Publicadas 8][Borradores 2][Sin verificar 1][Edificios 8]               │
│  Edificios, Unidades,  │ (Todas·10)(Publicadas·8)(Borradores·2)          [⌕ Buscar por nombre…]   │
│  Usuarios              │ Oficina/código │ Edificio·piso │ Verificación │ Estado │ Editar Publicar QR │
│ Portal: Ver mapa ↗     │ …                                                                         │
└────────────────────────┴───────────────────────────────────────────────────────────────────────────┘
```

### Componentes a reutilizar (no inventes otros)

| Elemento | Web | Móvil |
|---|---|---|
| Panel actual (encabezado, resumen, lista con acciones y estados) a reescribir | `UbicaUAGRM/apps/portal/templates/portal/dashboard.html` | — |
| Plantilla base | `UbicaUAGRM/apps/portal/templates/portal/base.html` | — |

### Estados

| Estado | Qué se muestra | Texto exacto |
|---|---|---|
| datos | Indicadores, filtros y tabla ordenada por nombre |  |
| cargando | Al pulsar Publicar o Retirar: el botón se deshabilita hasta que vuelve la página | Guardando… |
| vacio | El grupo no tiene oficinas | Tu grupo todavía no tiene oficinas. Cárgalas con el importador o desde la administración completa. |
| vacio_filtro | El filtro o la búsqueda no devuelve filas | Ninguna oficina coincide con el filtro. |
| error | 403 ambiente_ajeno (F4a) como mensaje de error arriba | Esta oficina pertenece a otro grupo; no puedes modificarla. |
| sin_perfil | Editor sin PerfilUsuario: aviso en lugar de la tabla | Tu cuenta no está asignada a ningún grupo. Pide al administrador que la asigne. |
| publicada | Mensaje de éxito tras publicar o retirar | «{nombre}» ahora está publicada en el mapa. / «{nombre}» ya no aparece en el mapa público. |

### Textos exactos

| Dónde | Texto |
|---|---|
| Título | Oficinas del {tema corto, p. ej. Vicerrectorado} |
| Subtítulo editor | Grupo {id} · {tema} · solo ves y editas las oficinas de tu grupo |
| Subtítulo administrador | Todos los grupos · como administrador ves y editas todas las oficinas |
| Indicadores | Publicadas / visibles en el mapa · Borradores / no visibles · Sin verificar en campo / sin fecha de verificación · Edificios / {n} sedes |
| Filtros | Todas · {n} · Publicadas · {n} · Borradores · {n} |
| Columnas | Oficina · Edificio · piso · Verificación · Estado · Acciones |
| Estados de fila | Publicada · Borrador · Sin verificar |
| Acciones | Editar · Publicar · Retirar · QR |
| Menú | Panel: Oficinas · Administración: Edificios ↗, Unidades ↗, Usuarios ↗ (solo administrador) · Portal: Ver mapa público ↗ |

### Responsivo

- **Web:** Menú lateral de 232 px, indicadores en fila de 4 y tabla completa.
- **Móvil:** Menú en la parte superior como pestañas, indicadores 2×2 y filas como tarjetas apiladas con sus acciones.

Datos de ejemplo: `contrato/fixtures/panel_contexto.json`, `contrato/fixtures/publicacion_respuesta.json`, `contrato/fixtures/error_ambiente_ajeno.json`

Referencia visual: `docs/etapa-1-portal/capturas/panel.png · docs/etapa-1-portal/capturas/panel-oscuro.png` · `docs/etapa-1-portal/maqueta/maqueta-CU-01.html?p=panel`

## P5-editar · Panel · editar oficina
Ruta: `/panel/ambientes/<codigo>/editar/` · Endpoints: E11 · Tareas: W1.5

Corregir los datos de una oficina y mover su punto en el mapa sin salir del panel.

### Quién la usa

| Rol | Qué puede hacer |
|---|---|
| Editor / Administrador | Editar los campos y la ubicación de una oficina que puede modificar (RN6) |

### Estructura

```text
Oficinas › {nombre}
Editar oficina   {codigo} · (Publicada|Borrador)
┌ Formulario (2 columnas) ─────────────────────┐ ┌ Ubicación 420 px ───────────┐
│ [alerta de errores generales]               │ │ Haz clic en el mapa o…      │
│ Nombre (ancho completo)                     │ │ [mapa con el edificio y el   │
│ Unidad · Tipo de ambiente                   │ │  punto arrastrable]          │
│ Edificio · Piso (ayuda: n pisos)            │ │ Latitud … · Longitud …       │
│ Horario · Teléfono                          │ └──────────────────────────────┘
│ Servicios (ayuda: separados con ;)          │
│ Cómo llegar · Descripción                   │
│ Verificado en campo · Publicación           │
│                    [Cancelar] [Guardar cambios]│
└─────────────────────────────────────────────┘
```

### Componentes a reutilizar (no inventes otros)

| Elemento | Web | Móvil |
|---|---|---|
| Formulario actual de oficina (campos, errores, botones) a reemplazar | `UbicaUAGRM/apps/portal/templates/portal/office_form.html` | — |
| Plantilla base | `UbicaUAGRM/apps/portal/templates/portal/base.html` | — |

### Estados

| Estado | Qué se muestra | Texto exacto |
|---|---|---|
| datos | Formulario con los valores actuales y el punto sobre su edificio |  |
| cargando | Al guardar: botón deshabilitado | Guardando… |
| vacio | Campos opcionales vacíos con ejemplos en el placeholder | Ej.: 3-336-5533 int. 120 · Ej.: Subiendo la escalera, segunda puerta a la izquierda |
| error | Errores por campo bajo cada campo y resumen arriba | Revisa los campos marcados. |
| ubicacion_fuera_de_edificio | F5a: alerta arriba y línea discontinua roja del punto al edificio en el mapa | La ubicación está a {n} m del edificio {codigo}; el máximo es 10 m. Mueve el punto dentro o junto al edificio. |
| piso_invalido | F5b: error bajo Piso | El edificio {codigo} tiene {pisos} piso(s): usa un valor entre 0 y {pisos-1}. |
| guardado | Vuelve al panel con mensaje | Los cambios de «{nombre}» se guardaron. |

### Textos exactos

| Dónde | Texto |
|---|---|
| Migas y título | Oficinas › {nombre} / Editar oficina |
| Etiquetas | Nombre · Alias · Unidad · Tipo de ambiente · Edificio · Piso · Horario · Teléfono · Encargado · Servicios · Cómo llegar · Descripción · Verificado en campo · Publicación |
| Ayudas | Piso: 0 = planta baja. Este edificio tiene {n} piso(s). · Servicios: Sepáralos con punto y coma (;). |
| Publicación (opciones) | Publicada en el mapa · Borrador (no visible) |
| Mapa | Ubicación / Haz clic en el mapa o arrastra el punto para moverlo. / Latitud {lat} · Longitud {lon} |
| Botones | Cancelar · Guardar cambios |

### Responsivo

- **Web:** Formulario de 2 columnas y mapa de 420 px a la derecha.
- **Móvil:** Una columna: mapa arriba (260 px) y formulario debajo.

Datos de ejemplo: `contrato/fixtures/editar_contexto.json`, `contrato/fixtures/editar_peticion.json`, `contrato/fixtures/error_ubicacion_fuera_de_edificio.json`, `contrato/fixtures/error_piso_invalido.json`

Referencia visual: `docs/etapa-1-portal/capturas/panel-editar.png` · `docs/etapa-1-portal/maqueta/maqueta-CU-01.html?p=editar`

## P6-admin · Admin de Django con marca y mapa
Ruta: `/admin/` · Endpoints: E12, E13 · Tareas: O1.2

Que el administrador gestione usuarios, catálogos, edificios y ambientes (con geometría) en una herramienta completa.

### Quién la usa

| Rol | Qué puede hacer |
|---|---|
| Administrador | Todo: usuarios, grupos de Django, perfiles, catálogos, edificios, unidades y ambientes |
| Editor | Ver edificios y unidades; ver, editar y publicar solo ambientes de su grupo |

### Estructura

```text
Admin estándar de Django 6.1 con: encabezado «UbicaUAGRM · Administración» y escudo · colores de marca (variables --primary, --secondary, --link-fg del admin) · lista de Ambientes con columnas codigo, nombre, edificio, piso, publicado, verificado_en, filtros (publicado, sede, tipo, grupo) y búsqueda · formulario con mapa (GISModelAdmin) · acciones «Publicar en el mapa» y «Retirar del mapa» · enlace «Ver portal» al mapa público.
```

### Componentes a reutilizar (no inventes otros)

| Elemento | Web | Móvil |
|---|---|---|
| Registro actual de Office en el admin (list_display, filtros, búsqueda) como referencia | `UbicaUAGRM/apps/portal/admin.py` | — |
| Escudo UAGRM | `UbicaUAGRM/apps/portal/static/portal/images/uagrm-escudo.png` | — |

### Estados

| Estado | Qué se muestra | Texto exacto |
|---|---|---|
| datos | Listas y formularios del admin con mapa |  |
| cargando | Lo maneja el admin de Django (sin estado propio) |  |
| vacio | Lista vacía estándar del admin | 0 ambientes |
| error | Errores de validación del modelo (RN3, RN4, RN7) en el formulario del admin | La ubicación está a {n} m del edificio {codigo}; el máximo es 10 m. Mueve el punto dentro o junto al edificio. |

### Textos exactos

| Dónde | Texto |
|---|---|
| Encabezado | UbicaUAGRM · Administración |
| Título del índice | Datos geográficos y usuarios |
| Acciones | Publicar en el mapa · Retirar del mapa |
| Mensajes de acción | {n} ambiente(s) publicado(s). · {n} ambiente(s) retirado(s) del mapa. |

### Responsivo

- **Web:** Admin estándar.
- **Móvil:** Admin estándar (responsivo de Django).

Datos de ejemplo: `contrato/fixtures/admin_respuesta.json`, `contrato/fixtures/importar_respuesta.json`, `contrato/fixtures/error_archivo_invalido.json`
