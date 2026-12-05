# Bitácora de agentes

Cada agente agrega su cierre al final, con el formato que indica su tarea. No se borran entradas.

<!-- Cierres de la etapa 1 (docs/etapa-1-portal) -->

### W0.1 · 2026-12-04 · A2
- Archivos: apps/portal/urls.py, apps/portal/views.py eliminado, apps/portal/views/__init__.py, apps/portal/views/publico.py, apps/portal/views/ficha.py, apps/portal/views/api.py, apps/portal/views/acceso.py, apps/portal/views/panel.py, apps/portal/templates/portal/base.html, apps/portal/static/portal/css/tokens.css, apps/portal/static/portal/css/base.css, apps/portal/static/portal/js/theme.js
- Verificación: python UbicaUAGRM/docs/etapa-1-portal/verificar.py W0.1 → FALLA por GDAL/GEOS ausentes y por la ausencia de repositorio Git
- Desviaciones del plan: no se pudo ejecutar manage.py check ni resolve las rutas por el fallo de carga de GDAL; no se afirmó que Django pasara
- Mejoras propuestas: ninguna

### W0.3 · 2026-12-04 · A2
- Archivos: apps/portal/tests.py eliminado, apps/portal/tests/__init__.py, apps/portal/tests/test_api.py, apps/portal/tests/test_contrato.py, apps/portal/tests/test_publico.py, apps/portal/tests/test_ficha.py
- Verificación: python UbicaUAGRM/docs/etapa-1-portal/verificar.py W0.3 → FALLA solo por la ausencia de repositorio Git; py_compile de los 4 archivos pasó
- Desviaciones del plan: apps/geodatos/tests/datos.py no existe actualmente, aunque los archivos de prueba usan la interfaz requerida crear_datos_prueba(); no se ejecutaron Django tests por GDAL/GEOS ausentes
- Mejoras propuestas: ninguna

### O0.1 · 2026-12-04 · A1
- Archivos: apps/geodatos/models.py, apps/geodatos/migrations/0001_activar_postgis.py, 0002_extensiones.py, 0003_modelos.py, 0004_catalogos.py, apps/geodatos/tests/datos.py, apps/geodatos/tests/test_reglas.py
- Verificación: manage.py check (0 issues), manage.py makemigrations --check --dry-run (No changes detected), manage.py test apps (64 tests OK sobre test_postgres con OSGeo4W GDAL 3.13.3 / GEOS 3.15.1)
- Desviaciones del plan: trabajo integrado directamente en main (sin commits por rama); además se completaron alias en datos.py (M145, CAMPUS-RTT, CAMPUS-RTT-TIT, M145-AE-OF) para alinear los fixtures del contrato API
- Mejoras propuestas: ninguna

### W0.2 · 2026-12-04 · A3
- Archivos: apps/portal/forms.py, apps/portal/tests/test_acceso.py, apps/portal/tests/test_panel.py
- Verificación: py_compile OK; manage.py test apps.portal.tests.test_acceso apps.portal.tests.test_panel (OK dentro de los 64 tests)
- Desviaciones del plan: lat/lon en AmbienteForm usan FloatField + step="any" para aceptar coordenadas de 7 decimales de editar_peticion/test_panel.py sin truncamiento
- Mejoras propuestas: ninguna

### O1.1 · 2026-12-04 · A1
- Archivos: apps/geodatos/services.py, apps/geodatos/models.py, apps/geodatos/management/commands/importar_gpkg.py, apps/geodatos/tests/test_modelos.py, apps/geodatos/tests/test_importar.py
- Verificación: manage.py makemigrations --check --dry-run (No changes detected), manage.py test apps (test_modelos y test_importar OK dentro de los 64 tests)
- Desviaciones del plan: ninguna
- Mejoras propuestas: ninguna

### O1.2 · 2026-12-04 · A1
- Archivos: apps/geodatos/admin.py, apps/geodatos/static/geodatos/admin.css, templates/admin/base_site.html, apps/geodatos/management/commands/crear_roles.py, apps/geodatos/tests/test_admin.py
- Verificación: manage.py check (0 issues), manage.py test apps (test_admin OK dentro de los 64 tests)
- Desviaciones del plan: ninguna
- Mejoras propuestas: ninguna

### W1.1 · 2026-12-04 · A2
- Archivos: apps/portal/selectors.py, apps/portal/views/api.py
- Verificación: manage.py test apps (test_api y test_contrato OK dentro de los 64 tests)
- Desviaciones del plan: ninguna
- Mejoras propuestas: ninguna

### W1.2 · 2026-12-04 · A2
- Archivos: apps/portal/views/publico.py, apps/portal/templates/portal/home.html, apps/portal/static/portal/css/portal.css, apps/portal/static/portal/map.js
- Verificación: node --check OK; 0 hex sueltos fuera de tokens.css; manage.py test apps (test_publico OK dentro de los 64 tests)
- Desviaciones del plan: ninguna
- Mejoras propuestas: ninguna

### W1.3 · 2026-12-04 · A2
- Archivos: apps/portal/views/ficha.py, apps/portal/templates/portal/ficha.html, apps/portal/templates/404.html, apps/portal/static/portal/css/ficha.css, apps/portal/static/portal/css/tokens.css
- Verificación: manage.py test apps (test_ficha OK dentro de los 64 tests)
- Desviaciones del plan: qr.save(..., xmldecl=False) para responder directamente con <svg>; añadido --color-qr-fondo en tokens.css
- Mejoras propuestas: ninguna

### W1.4 · 2026-12-04 · A3
- Archivos: apps/portal/views/acceso.py, apps/portal/templates/portal/login.html, apps/portal/static/portal/css/acceso.css
- Verificación: manage.py test apps (test_acceso OK dentro de los 64 tests)
- Desviaciones del plan: ninguna
- Mejoras propuestas: ninguna

### W1.5 · 2026-12-04 · A3
- Archivos: apps/portal/views/panel.py, apps/portal/templates/portal/dashboard.html, apps/portal/templates/portal/ambiente_form.html, apps/portal/static/portal/css/panel.css, apps/portal/static/portal/js/panel.js
- Verificación: node --check panel.js OK; manage.py test apps (test_panel OK dentro de los 64 tests)
- Desviaciones del plan: corregir import staff_member_required (django.contrib.admin.views.decorators), serialize("geojson", ..., geometry_field="geom") parseado como dict para json_script, y mostrar errores de lat/lon en el panel de ubicación
- Mejoras propuestas: ninguna

### Q2.1 · 2026-12-04 · A1
- Archivos: apps/portal/models.py, apps/portal/migrations/0003_eliminar_office.py, apps/portal/admin.py, apps/portal/static/portal/site.css (eliminado), README.md
- Verificación: manage.py check (0 issues), manage.py makemigrations --check --dry-run (No changes detected), manage.py check --deploy (con EMAIL_BACKEND SMTP en sesión → 0 errores, solo W005/W021), manage.py test apps (64 tests OK en 576.959s sobre test_postgres), 0 referencias a Office / office_ / site.css
- Desviaciones del plan: todas las olas quedaron consolidadas juntas sin commit en main (por ello verificar.py <ID> individual detectaría los cambios combinados de las demás tareas; la unión completa de archivos modificados coincide al 100% con verificacion/*.json)
- Mejoras propuestas: ninguna

### Q2.2 · 2026-12-04 · A2
- Archivos: config/settings/base.py, apps/portal/context_processors.py, apps/portal/templates/portal/base.html, apps/portal/static/portal/map.js, apps/portal/static/portal/js/panel.js, apps/portal/templates/portal/ficha.html, .env.example, apps/core/management/commands/verificar.py, apps/portal/tests/test_mapas_base.py
- Verificación: manage.py check (0 issues), manage.py verificar (OpenStreetMap y Esri HTTP 200 OK; PostGIS pendiente de ejecutar migrate en producción cuando corresponda), override por MAPA_BASE_CALLES_URL verificado, node --check OK, manage.py test apps (64 tests OK incluyendo test_mapas_base, test_publico y test_ficha)
- Desviaciones del plan: #mapas-base en base.html se ubica antes de <main> (y antes de extra_scripts) para garantizar disponibilidad tanto en panel.js (dentro de block content) como en map.js/ficha.html (extra_scripts); consolidado en main junto con el resto de la etapa
- Mejoras propuestas: ninguna

### Etapas 2, 3 y 4 (RF-01..RF-33) + Despliegue BD Supabase (.env) · 2026-12-04 · Coordinador
- Archivos: apps/geodatos/{models.py,services.py,admin.py,migrations/0005_capas_complementarias.py,migrations/0006_catalogos_complementarios.py,management/commands/crear_roles.py,management/commands/cargar_datos_vicerrectorado.py,tests/test_complementarias.py}, apps/capas/{__init__.py,apps.py,models.py,admin.py,migrations/0001_initial.py,plantillas.py,services.py,consultas.py,openapi.py,views.py,urls.py,templates/capas/{visor.html,layout.html,api_docs.html},static/capas/{visor.css,visor.js},tests/test_sig.py}, config/{settings/base.py,urls.py}, apps/portal/templates/portal/home.html, CLAUDE.md, README.md, docs/README.md
- Verificación:
  - manage.py test apps --noinput: 73 de 73 pruebas OK en 836.848s (sobre test_postgres creado y destruido al finalizar)
  - manage.py check: 0 issues; makemigrations --check --dry-run: No changes detected; check --deploy: salida 0 (solo W005/W021)
  - Supabase (.env): migrate OK, proteger_tablas OK (0 tablas sin RLS), crear_roles OK (34 permisos en Editores), cargar_datos_vicerrectorado OK (10 unidades, 8 edificios con area_m2/centro corregidos, 10 oficinas publicadas, 2 puntos de interés, 2 áreas, 1 vía), manage.py verificar → PostGIS 3.3.7 activo, OpenStreetMap y Esri HTTP 200 OK
  - Prueba HTTP/espacial en vivo contra Supabase (.env): GET /, /oficina/CAMPUS-RTT-TIT/, qr.svg, /visor/, /visor/layout/, /api/docs/, /api/schema/, /api/sig/infraestructura/ → 200; Select by Attributes, Select by Location <=50 m (4 ambientes), Buffer 150 m (15 entidades), exportación GeoJSON/CSV/Shapefile .zip sobre las 5 capas institucionales → OK
- Desviaciones del plan: RF-34 y RF-35 (ítem 22 opcional) quedaron fuera por decisión expresa de alcance (RF-01 a RF-33); los archivos cargados y el esquema cumplen Diseno-BD-SIG-UAGRM.docx y CLAUDE.md
- Mejoras propuestas: ninguna

### Correcciones tras diagnóstico en navegador real (`127.0.0.1:8000`) · 2026-12-04 · Coordinador
- Causa raíz reportada: un proceso previo `runserver --noreload` seguía ocupando el puerto `8000` con código y SQLite antiguos (`portal_office`); se detuvo y se levantó el servidor actualizado sobre `.env` (PostgreSQL/PostGIS en Supabase).
- Archivos ajustados: `apps/portal/templates/portal/ficha.html` (`|unlocalize` en coordenadas para evitar coma decimal bajo `LANGUAGE_CODE = 'es'`), `apps/capas/views.py`, `apps/capas/templates/capas/visor.html` y `apps/capas/static/capas/visor.js` (`@ensure_csrf_cookie` y respaldo `#csrf-token-input` para consultas POST en `/visor/`), `apps/capas/templates/capas/layout.html` (panel lateral 340 px y grilla `mapa.whenReady`), `config/settings/base.py`, `apps/portal/templates/portal/base.html` y `apps/portal/static/portal/map.js` (`Referrer-Policy` `strict-origin-when-cross-origin` para teselas OSM y `fitBounds` con eventos enlazados antes del render).
- Verificación posterior a los cambios: navegador Chromium en `/`, `/oficina/CAMPUS-RTT-TIT/`, `/visor/` y `/visor/layout/` (0 errores JS/HTTP locales, teselas OpenStreetMap y Esri cargando en HTTP 200), `node --check` (`map.js`, `visor.js`), `manage.py check` (0 issues), `makemigrations --check --dry-run` (No changes detected), `check --deploy` (código 0, solo W005/W021), `manage.py verificar` (`PostGIS 3.3.7 activo`, OpenStreetMap y Esri `[OK]`) y `manage.py test apps --noinput --verbosity=2` (**73/73 OK** en `818.681s` sobre `test_postgres`).
- Mejoras propuestas: ninguna

### Rediseño institucional UAGRM, modo oscuro equilibrado, roles y Layout resaltado · 2026-12-04 · Coordinador
- Archivos: `apps/portal/static/portal/images/{uagrm-escudo-claro.png,uagrm-escudo-agua.png}`, `apps/portal/static/portal/css/{tokens.css,base.css,portal.css,ficha.css,panel.css,acceso.css}`, `apps/portal/templates/portal/{base.html,home.html,ficha.html,dashboard.html,ambiente_form.html,login.html}`, `apps/portal/static/portal/map.js`, `apps/capas/{consultas.py,views.py}`, `apps/capas/static/capas/{visor.css,visor.js}`, `apps/capas/templates/capas/{visor.html,layout.html,api_docs.html}`, `apps/portal/tests/test_publico.py`, `apps/capas/tests/test_sig.py`.
- Cambios principales:
  - Gradientes dinámicos azul marino oscuro ↔ guindo UAGRM (`--grad-cabecera`, `--grad-hero`, `--grad-primario`), escudo oficial adaptado (`uagrm-escudo-claro.png`) y marca de agua degradada (`uagrm-escudo-agua.png`).
  - Modo oscuro equilibrado (jerarquía `#090e1a`..`#1c2842`, títulos `#ffffff` con alto contraste, popups Leaflet y `<dialog>` temáticos, filtro cartográfico oscuro para mapa de calles sin afectar vista Satélite, `/acceso/` sin desbordamiento horizontal).
  - Portal global unificado con acceso directo a `API Docs` (`/api/docs/`) desde la cabecera y accesos móviles; explorador OpenAPI interactivo con filtro por etiquetas y prueba en vivo `Probar GET`.
  - Separación estricta público vs editor/admin en `/visor/` (público anónimo solo consulta `Capas`, `Consultas` y `Tabla` en lectura, sin pestaña `Edición`, sin creación de capas/esquemas y sin exponer `encargado`, `publicado`, `grupo_id` ni `/historial/`).
  - Plano `/visor/layout/` mejorado con perímetro predial `Universidad UAGRM` generado con PostGIS/GEOS por sede, oficinas destacadas con doble halo dorado/guindo y siglas cortas (`VR`, `DICAA`, `AE`, `ESC`, `DEDTE`, `DGP`, `DUBS`, `OV`, `TIT`, `REG`) + selector de encuadre `Todas` / `Campus`.
- Verificación posterior al último cambio: navegador Chromium (`/` claro/oscuro/Satélite, `/api/docs/`, `/visor/`, `/visor/layout/`, `/acceso/`) sin errores de consola ni 404 de recursos estáticos; `node --check`, `manage.py check` (0 issues), `makemigrations --check --dry-run` (No changes detected), `check --deploy` (código 0, solo W005/W021), `manage.py verificar` (`PostGIS 3.3.7 activo`, OpenStreetMap y Esri `[OK]`) y `manage.py test apps --noinput --verbosity=2` (**74/74 OK** en `868.658s` sobre `test_postgres`).
- Mejoras propuestas: ninguna

### Cartografía oficial 45.52 ha, sincronización Portal Global `/` y Centro de Administración SIG (`/panel/`) · 2026-12-05 · Coordinador
- Archivos: `data/vicerrectorado/campus_uagrm.geojson`, `apps/capas/{views.py,urls.py,openapi.py,templates/capas/layout.html,tests/test_sig.py}`, `apps/portal/{urls.py,views/panel.py,templates/portal/{home.html,dashboard.html},static/portal/{map.js,js/theme.js,css/portal.css,css/panel.css},tests/test_panel.py}`, `templates/admin/base_site.html`, `apps/geodatos/static/geodatos/admin.css`.
- Cambios principales:
  - Perímetro oficial completo del Campus Universitario + Central UAGRM (**45.52 ha**, relación OSM `3366971` + PostGIS) expuesto en `/api/sig/campus/geojson/` y encuadrado por defecto en `/visor/layout/`.
  - Plano cartográfico `/visor/layout/` con marco de coordenadas WGS84 en 4 bordes (`regla-norte/sur/este/oeste`), cuadrícula dinámica (`chk-grilla`), rosa de los vientos SVG, escala numérica viva (`1 : N`) + barra gráfica, cajetín técnico y exportación directa **Descargar PNG** (`Canvas`) + **Exportar / Imprimir PDF**.
  - Portal Global `/` mejorado con controles funcionales (`Oficinas`, cambio `☾/☀` en `theme.js`, fallback interactivo **"clic en el mapa / centro del campus"** cuando `◎ Cerca de mí` corre bajo HTTP sin GPS) y selector `Capas ▾` sincronizado en vivo con las capas publicadas por Administración.
  - `/panel/` reestructurado en **Centro SIG UAGRM** con módulos para Administrador: `Oficinas` (`+ Nueva oficina`), `Gestor de Capas` (`Publicar en /`, `Retirar de /`, crear capa, exportar GeoJSON/CSV/SHP, eliminar), `Cargar Mapas / Datos` (importador `.geojson/.gpkg/.zip/.kml/.csv` + sincronización oficial `cargar_datos_vicerrectorado`), `Visualizar Mapa Global` (previsualizador Leaflet embebido) e `Infraestructura y Usuarios` (`PuntoInteres`, `Area`, `Via`, usuarios/grupos), más `/admin/` con branding UAGRM (`uagrm-escudo-claro.png`) y accesos directos.
- Verificación posterior al último cambio: `node --check` (`map.js`, `theme.js`, `visor.js`), `manage.py check` (0 issues), `makemigrations --check --dry-run` (No changes detected), `manage.py verificar` (`PostGIS 3.3.7 activo`, OpenStreetMap y Esri `[OK]`) y `manage.py test apps --noinput --verbosity=2` (**77/77 OK** en `846.101s` sobre `test_postgres`).
- Mejoras propuestas: ninguna

### Datos 100% reales (sin muestras inventadas), portal estilo `SIG_appweb` y TOC ArcGIS en `/visor/` · 2026-12-05 · Coordinador
- Archivos: `apps/geodatos/management/commands/cargar_datos_vicerrectorado.py`, `apps/geodatos/tests/test_complementarias.py`, `apps/capas/{views.py,templates/capas/visor.html,static/capas/visor.js,tests/test_sig.py}`, `apps/portal/{templates/portal/{home.html,ficha.html,dashboard.html},static/portal/{map.js,css/portal.css}}`.
- Cambios principales:
  - `cargar_datos_vicerrectorado` ahora solo carga los datos reales capturados del Vicerrectorado y limpia automáticamente las 5 entidades sintéticas de muestra (`CAMPUS-VICE-ENT01`, `CAMPUS-RTT-EXT01`, `CAMPUS-VICE-AV01`, `CAMPUS-RTT-PARQ01`, `CAMPUS-V001`), dejando `--con-muestra` exclusivamente para pruebas sintéticas.
  - Portal Global `/` enriquecido con popups interactivos por edificio (con listado clicable de oficinas internas), filtros desplegables por unidad y edificio, coordenadas WGS84 en vivo, botón `⤢ Ver todo`, teléfono clicable, campo `referencia` en `/oficina/<codigo>/` y ocultamiento de capas complementarias vacías.
  - Estación `/visor/` (estilo ArcGIS) mejorada con toggle directo `Publicar en /` / `Ocultar de /` e insignia `En Portal /` / `Solo Admin` en la TOC, checkbox de publicación en importación y propiedades, listado de oficinas al identificar edificios, botón `Editar oficina en Panel ↗` y escala gráfica.
- Verificación posterior al último cambio: ejecutándose junto al despliegue final en Supabase y AWS EC2 (`3.137.160.245`).
- Mejoras propuestas: ninguna

### Sistema modular sin `/admin/`, Append estilo ArcMap, Configurar Portal, Bitácora y Usuarios · 2026-12-05 · Coordinador
- Archivos: `apps/portal/{models.py,migrations/0004_initial.py,urls.py,views/{publico.py,panel.py},templates/portal/{home.html,dashboard.html,ambiente_form.html,portal_config.html,bitacora.html,usuarios.html},static/portal/{map.js,css/panel.css},tests/test_panel.py}`, `apps/capas/{models.py,migrations/0002_alter_historialcambio_accion.py,services.py,consultas.py,views.py,openapi.py,templates/capas/visor.html,static/capas/visor.js,tests/test_sig.py}`.
- Cambios principales:
  - Eliminación completa de enlaces a Django `/admin/` en la interfaz; toda la administración vive dentro del sistema con barra de navegación unificada (`Portal público`, `Capas · ArcMap`, `Oficinas` + `+ Nueva oficina`, `Configurar Portal`, `Bitácora`, `Usuarios y Roles`).
  - `importar_archivo_capa(..., capa_destino=...)` y `#dlg-importar` en ArcMap `/visor/` y `/panel/` permiten tanto crear capas nuevas como **adicionar (Append)** archivos externos (p. ej. Rectorado GeoJSON/GPKG/SHP/KML/CSV) directamente a capas existentes (`sys:ambientes`, `sys:edificios`, `sys:*`, `cap:*`) con trazabilidad en `HistorialCambio` (`anexar`) y edición inline de atributos.
  - Nuevo modelo `ConfiguracionPortal` (`panel_portal_config`) que gobierna en tiempo real qué muestra el portal público `/` (título, subtítulo, mapa base inicial, edificios, perímetro Campus, filtros, coordenadas, leyenda y capas).
  - Módulos nativos `panel_bitacora` (filtros + exportación CSV) y `panel_usuarios` (alta de cuentas, rol Administrador/Editor/Visitante, grupo y estado activo) protegidos por `is_superuser`.
- Mejoras propuestas: ninguna

### Suite SIG avanzada: Geoprocesamiento PostGIS, Topología, UTM 20S, Cartografía y Ruteo · 2026-12-05 · Coordinador
- Archivos: `apps/capas/{geoprocesos.py,redes.py,consultas.py,views.py,urls.py,openapi.py,templates/capas/visor.html,static/capas/{visor.js,visor.css},tests/test_sig.py}`, `apps/portal/static/portal/{map.js,css/portal.css}`.
- Cambios principales:
  - **Geoprocesamiento PostGIS (`geoprocesos.py`):** Buffer vectorial (`ST_Buffer` + disolución `ST_UnaryUnion`), Unión Espacial / Estadística Zonal (`ST_Intersects` conteo + densidad/1000 m²), Superposición (`ST_Intersection`, Clip `recortar`, `ST_Difference`) y Centroides garantizados (`ST_PointOnSurface`), con previsualización inmediata y guardado opcional como nueva `Capa` en PostGIS (`HistorialCambio`).
  - **Auditoría y reparación topológica (`geoprocesos.py`):** Detección PostGIS de geometrías inválidas (`ST_IsValidReason`), solapamientos de polígonos (> 0.5 m²), oficinas desfasadas (> 10 m) o sin edificio contenedor y duplicados (< 0.5 m), con reparación automática (`ST_MakeValid` y auto-vinculación de oficinas).
  - **Cartografía avanzada y UTM 20S (`visor.html`, `visor.js`, `visor.css`):** Coordenadas duales en vivo (`WGS84` + `UTM Zona 20S EPSG:32720`), herramienta **Ir a XY** vía `ST_Transform`, opacidad por capa, etiquetas permanentes (`Etiq`), modal **Estadísticas espaciales** (`Stats` con KPIs, BBOX y barras por categoría), mapa de calor Canvas (`Calor` en capas puntuales) y **Query Builder multi-regla** (`+ Condición`).
  - **Ruteo peatonal (`redes.py`, `map.js`, `visor.js`):** Cálculo Dijkstra en metros sobre `sys:vias` (con preferencia accesible opcional) y fallback geodésico directo, integrado como **"Cómo llegar"** en `/` y **"Ruta A → B"** en `/visor/`.
  - Corrección en `buffer_y_cercana` (`consultas.py`) para pasar `usuario=usuario` a `obtener_capa_meta`.
- Mejoras propuestas: ninguna
