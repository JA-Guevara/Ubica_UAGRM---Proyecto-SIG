# Etapa 1 · CU-01 · Portal público, acceso del personal y administración

v1.1 · 2026-12-04 · Django 6.1 + GeoDjango · PostgreSQL + PostGIS (Supabase) · plantillas Django + Leaflet 1.9.4 sin framework JS · segno (QR)

**Alcance:** Portal público con el mapa de edificios y oficinas del Vicerrectorado (búsqueda, ficha con código QR, cerca de mí y tema claro u oscuro), inicio de sesión del personal y administración con el admin de Django (con mapa) y un panel propio de publicación, todo sobre el modelo de datos común en PostGIS

Paquete: este plan · [ENMAQUETADO.md](ENMAQUETADO.md) · [CONTRATO.md](CONTRATO.md) · `tareas/` · `verificar.py`

Fuente del diagnóstico: Revisión del repo UbicaUAGRM (04/12/2026, 8 pruebas en verde sobre el modelo Office), modelo común Diseno-BD-SIG-UAGRM.docx v1.0, GeoPackage edificio_vicerrectorado.gpkg (8 edificios, 10 oficinas) y documento de requerimientos SIG UAGRM. Maqueta: docs/etapa-1-portal/maqueta/maqueta-CU-01.html

## 1. Trazabilidad

| Campo | Valor |
|---|---|
| Caso de uso | CU-01 |
| Nombre | Consultar el mapa universitario y administrar sus datos |
| Paquete | Portal y administración |
| Actores | Visitante (sin cuenta), Editor del grupo (cuenta staff), Administrador (superusuario) |
| Precondición | Repo en git con rama main; .env con DB_* válido; GDAL/GEOS instalados (OSGeo4W); la base de pruebas se puede crear (ver diagnóstico). |

**Reglas de negocio**

| ID | Texto |
|---|---|
| RN1 | El portal muestra solo ambientes con publicado=True. La ficha de un ambiente no publicado o inexistente responde 404. |
| RN2 | Toda geometría se guarda en WGS84 (SRID 4326). area_m2 y las distancias se calculan en metros con geography; nadie escribe area_m2 a mano. |
| RN3 | codigo es único y solo admite A-Z, 0-9 y guion (^[A-Z0-9-]+$). |
| RN4 | Un ambiente con edificio debe quedar a 10 m o menos del polígono de su edificio. A más de 10 m se rechaza indicando la distancia redondeada en metros. |
| RN5 | Solo cuentas activas con is_staff entran al panel (/panel/) y al admin (/admin/). |
| RN6 | Un editor solo ve, edita y publica ambientes de su grupo (PerfilUsuario.grupo). El superusuario ve y modifica todo. |
| RN7 | piso va de 0 (planta baja) a pisos − 1 del edificio. |
| RN8 | El tema claro u oscuro se recuerda por navegador; si no hay elección, sigue la preferencia del sistema y, si no la hay, es claro. |

**Flujos alternos**

| ID | Texto |
|---|---|
| F1a | La búsqueda no encuentra nada: se muestra el estado vacío con sugerencia. |
| F1b | Consulta de menos de 2 caracteres: no se consulta al servidor (la API responde 400 consulta_corta). |
| F2a | El visitante niega o no tiene ubicación: aviso y el mapa sigue usable. |
| F3a | Credenciales inválidas: mensaje genérico, sin revelar si el usuario existe. |
| F3b | Cuenta sin is_staff o inactiva: mensaje de cuenta sin permiso y no se inicia sesión. |
| F4a | Un editor intenta publicar o editar un ambiente de otro grupo: 403 ambiente_ajeno. |
| F5a | La nueva ubicación queda a más de 10 m del edificio: el formulario se rechaza con la distancia. |
| F5b | Piso fuera de rango: el formulario se rechaza con piso_invalido. |
| F6a | La API del mapa falla: el mapa muestra el error y un botón Reintentar. |

**Requisitos**

| ID | Texto |
|---|---|
| RF-03 | Simbología por categoría y leyenda generada sola |
| RF-17 | Búsqueda de texto con respuesta en texto y punto marcado en el mapa |
| RF-21 | Identificar: clic en una entidad abre su ficha |
| RF-22 | Entidad más cercana a mi ubicación |
| RF-27 | Interfaz adaptable a celular |
| RF-28 | Código QR por oficina que abre su ficha (ítem 21) |
| RF-30 | Inicio de sesión con roles; el visitante entra sin cuenta |
| RF-31 | Gestión de usuarios y grupos por el administrador |
| RF-02 | Importar capas desde GeoPackage |
| RNF-01 | WGS84 y distancias en metros |
| RNF-07 | Seguridad: sesión, permisos por grupo, sin secretos en el código |

## 2. Diagnóstico

| Estado | Hallazgo | Detalle |
|---|---|---|
| Bloqueante | El repo no está en git | verificar.py compara contra la rama main. Antes de la Ola 0, en la raíz de UbicaUAGRM: git init -b main; git add -A; git commit -m "Base del proyecto y paquete CU-01". El .env queda fuera por .gitignore. |
| Listo | Estructura y configuración | config/settings (base, dev, prod), config/env.py con DB_* y detección de OSGeo4W, apps core/geodatos/portal, comandos verificar y proteger_tablas. Probado con PostGIS 3.4: migrate activa PostGIS y las 8 pruebas actuales pasan. |
| Revisar | GDAL/GEOS en Windows | GeoDjango no arranca sin OSGeo4W. Confirmar con manage.py verificar antes de la Ola 0. |
| Revisar | Base de pruebas | manage.py test crea test_postgres. Supuesto no verificado: el rol postgres de Supabase puede crear bases. Si falla, usar un PostGIS local (imagen postgis/postgis) solo para pruebas cambiando DB_* en .env; no cambia el código. |
| Nota | Datos de la capa 5 | data/vicerrectorado/edificio_vicerrectorado.gpkg: capas edificio (8 MultiPolygon) y ambiente (10 Point), grupo_id 5, todos los puntos dentro de su edificio. Errores de origen: «resgistros», «Kempf» y uso con mayúsculas (el importador normaliza uso a minúsculas; los textos se corrigen en QGIS o en el admin). |
| Nota | Subconjunto del modelo común | Este CU implementa grupo, sede, edificio, unidad, tipo_ambiente y ambiente (más publicado, propio del portal) y PerfilUsuario. punto_interes, area, via y foto van en el siguiente CU. |
| Revisar | Modelo Office | Se reemplaza por Ambiente. Sigue en el código hasta la Ola 2 (Q2.1), que lo elimina con la migración 0003_eliminar_office. Ninguna vista nueva lo usa. |
| Nota | Prueba de reglas en la misma tarea | test_reglas.py la escribe y la pasa O0.1 a propósito: las reglas RN3, RN4, RN6 y RN7 son parte del contrato que A2 y A3 necesitan desde la Ola 1. Las pruebas de comportamiento (test_modelos, test_importar, test_admin y las del portal) sí fallan hasta la Ola 1. |
| Nota | Fusión entre olas | Al terminar cada ola se fusionan las ramas de los agentes en main antes de empezar la siguiente. Dentro de una ola nadie toca archivos de otro agente. |
| Nota | Guía del repo | Se creó UbicaUAGRM/CLAUDE.md con estructura, comandos y reglas transversales; el paquete no las repite. |
| Nota | Coordinación con el Grupo 16 | El Grupo 16 (Vicerrectorado 1) mapea oficinas parecidas con otro esquema. No bloquea este CU; el alcance se confirma con el docente. |
| Nota | Mapas base como fuente externa (v1.1) | A pedido del equipo, las URLs de OpenStreetMap y Esri pasan a .env para mostrarlas como fuente externa configurable. Los agentes de la Ola 1 ya las escribieron fijas en map.js, panel.js y ficha.html; Q2.2 las centraliza sin cambiar el comportamiento. Su prueba (test_mapas_base) la escribe y la pasa la misma tarea porque el cambio llegó después de la Ola 0; es un ajuste pequeño y aislado. |
| Revisar | .env.example no está en el repo | Se eliminó del repo. Es la plantilla sin secretos que documenta las variables; Q2.2 lo vuelve a crear (solo nombres y valores no secretos, DB_PASSWORD y SECRET_KEY vacíos). |

## 3. Agentes

| ID | Nombre | Repo | Rama | Modelo sugerido |
|---|---|---|---|---|
| A1 | Datos y administración | `UbicaUAGRM` | `feat/cu-01-portal-A1` | potente |
| A2 | Portal público | `UbicaUAGRM` | `feat/cu-01-portal-A2` | intermedio |
| A3 | Acceso y panel | `UbicaUAGRM` | `feat/cu-01-portal-A3` | intermedio |

## 4. Olas

| Agente | Ola 0 · Contrato ejecutable | Ola 1 · Implementación en paralelo | Ola 2 · Integración |
|---|---|---|---|
| A1 Datos y administración | O0.1 | O1.1, O1.2 | Q2.1 |
| A2 Portal público | W0.1, W0.3 | W1.1, W1.2, W1.3 | Q2.2 |
| A3 Acceso y panel | W0.2 | W1.4, W1.5 | — |

- **Ola 0** deja: modelos y migraciones con catálogos, reglas RN3–RN7 en el modelo, rutas con nombre (stubs 501), tokens de diseño y base.html con selector de tema, y todas las pruebas de aceptación escritas
- **Ola 1** deja: importador y admin con mapa (A1), API, portal y ficha con QR (A2), acceso y panel (A3), cada uno con sus pruebas en verde
- **Ola 2** deja: Office retirado, CSS antiguo eliminado, README al día y suite completa en verde; mapas base configurables en .env y documentados como fuente externa

## 5. Matriz de archivos

| Archivo | Acción | Dueño | Ola | Tarea | Imita a (ancla) · nota |
|---|---|---|---|---|---|
| `UbicaUAGRM/config/settings/base.py` | modificar | A1 | 0 | O0.1 | Agregar 'django.contrib.postgres' en DJANGO_APPS antes de 'django.contrib.gis'; LOGIN_REDIRECT_URL = 'panel' (LOGIN_URL sigue 'login'). |
| `UbicaUAGRM/apps/geodatos/models.py` | reescribir | A1 | 0 | O0.1 | `UbicaUAGRM/apps/portal/models.py` · Grupo, Sede, Edificio, Unidad, TipoAmbiente, Ambiente (con AmbienteQuerySet), PerfilUsuario con los campos de CONTRATO.datos (from django.contrib.gis.db import models; ArrayField de django.contrib.postgres). RegexValidator ^[A-Z0-9-]+$ en codigo. Ambiente.clean() con RN4 y RN7, puede_editar(usuario), piso_texto. Sin save() automático (lo pone O1.1). |
| `UbicaUAGRM/apps/geodatos/migrations/0002_extensiones.py` | crear | A1 | 0 | O0.1 | `UbicaUAGRM/apps/geodatos/migrations/0001_activar_postgis.py` · UnaccentExtension() de django.contrib.postgres.operations; depende de 0001. |
| `UbicaUAGRM/apps/geodatos/migrations/0003_modelos.py` | crear | A1 | 0 | O0.1 | Generada con: manage.py makemigrations geodatos --name modelos. No se edita a mano. |
| `UbicaUAGRM/apps/geodatos/migrations/0004_catalogos.py` | crear | A1 | 0 | O0.1 | `UbicaUAGRM/apps/portal/migrations/0002_demo_office.py` · RunPython reversible que carga 22 grupos, 4 sedes y 18 tipos de ambiente exactamente como CONTRATO.datos. |
| `UbicaUAGRM/apps/geodatos/tests/__init__.py` | crear | A1 | 0 | O0.1 | Vacío. |
| `UbicaUAGRM/apps/geodatos/tests/datos.py` | crear | A1 | 0 | O0.1 | crear_datos_prueba() y CLAVE_PRUEBA exactamente como CONTRATO.datos «Datos de prueba». Devuelve un dict con edificios, ambientes y usuarios por nombre. Lo usan todas las pruebas del proyecto. |
| `UbicaUAGRM/apps/geodatos/tests/test_reglas.py` | crear | A1 | 0 | O0.1 | `UbicaUAGRM/apps/portal/tests.py` · TestCase con setUpTestData que llama a crear_datos_prueba(). |
| `UbicaUAGRM/apps/geodatos/tests/test_modelos.py` | crear | A1 | 0 | O0.1 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/geodatos/tests/test_importar.py` | crear | A1 | 0 | O0.1 | `UbicaUAGRM/apps/portal/tests.py` · Usa call_command('importar_gpkg', …) sobre data/vicerrectorado/edificio_vicerrectorado.gpkg y data/vicerrectorado/unidades.json. |
| `UbicaUAGRM/apps/geodatos/tests/test_admin.py` | crear | A1 | 0 | O0.1 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/portal/urls.py` | reescribir | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/urls.py` · Rutas con los nombres exactos de E1–E11: home, api_ambientes, api_edificios, api_buscar, ambiente_detalle, ambiente_qr, login, logout, panel, panel_publicacion, panel_editar. <codigo> con path converter str. |
| `UbicaUAGRM/apps/portal/views.py` | eliminar | A2 | 0 | W0.1 | Se reemplaza por el paquete views/. |
| `UbicaUAGRM/apps/portal/views/__init__.py` | crear | A2 | 0 | W0.1 | Vacío. |
| `UbicaUAGRM/apps/portal/views/publico.py` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/views.py` · inicio(request) → HttpResponse(status=501) hasta W1.2. |
| `UbicaUAGRM/apps/portal/views/ficha.py` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/views.py` · ambiente_detalle y ambiente_qr → 501 hasta W1.3. |
| `UbicaUAGRM/apps/portal/views/api.py` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/views.py` · ambientes_geojson, edificios_geojson, buscar → JsonResponse({'error': {'codigo': 'pendiente'}}, status=501) hasta W1.1. |
| `UbicaUAGRM/apps/portal/views/acceso.py` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/views.py` · AccesoView (LoginView) y salir como stubs que responden 501; los implementa A3 en W1.4. |
| `UbicaUAGRM/apps/portal/views/panel.py` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/views.py` · panel_inicio, panel_publicacion, panel_editar → 501; los implementa A3 en W1.5. |
| `UbicaUAGRM/apps/portal/templates/portal/base.html` | reescribir | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/templates/portal/base.html` · Encabezado de la maqueta (marca, nav, botón de tema, botón de acceso o «Ir al panel»), mensajes, pie. Bloques: title, body_class, extra_head, encabezado (sobrescribible por el panel), content, extra_scripts. Carga css/tokens.css, css/base.css y js/theme.js; script inline mínimo en <head> que aplica data-theme antes de pintar. |
| `UbicaUAGRM/apps/portal/static/portal/css/tokens.css` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/static/portal/site.css` · Bloques :root (claro) y [data-theme="dark"] con los nombres de CONTRATO.otros y los valores de la maqueta. |
| `UbicaUAGRM/apps/portal/static/portal/css/base.css` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/static/portal/site.css` · Reset, tipografía y clases compartidas de CONTRATO.otros; solo var(--…). |
| `UbicaUAGRM/apps/portal/static/portal/js/theme.js` | crear | A2 | 0 | W0.1 | `UbicaUAGRM/apps/portal/static/portal/map.js` · Alterna data-theme en <html>, guarda «ubica-tema» en localStorage (try/catch) y actualiza el aria-label del botón [data-accion="tema"]. |
| `UbicaUAGRM/apps/portal/tests.py` | eliminar | A2 | 0 | W0.3 | Sus pruebas dependen de Office y se reemplazan por el paquete tests/. |
| `UbicaUAGRM/apps/portal/tests/__init__.py` | crear | A2 | 0 | W0.3 | Vacío. |
| `UbicaUAGRM/apps/portal/tests/test_api.py` | crear | A2 | 0 | W0.3 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/portal/tests/test_contrato.py` | crear | A2 | 0 | W0.3 | `UbicaUAGRM/apps/portal/tests.py` · Lee settings.BASE_DIR / 'docs/etapa-1-portal/contrato/fixtures/<nombre>.json' y compara las claves (recursivamente, en la primera feature) con la respuesta real. |
| `UbicaUAGRM/apps/portal/tests/test_publico.py` | crear | A2 | 0 | W0.3 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/portal/tests/test_ficha.py` | crear | A2 | 0 | W0.3 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/portal/forms.py` | reescribir | A3 | 0 | W0.2 | `UbicaUAGRM/apps/portal/forms.py` · Elimina OfficeForm. AccesoForm(AuthenticationForm) completo: error_messages invalid_login = mensaje de error_credenciales_invalidas; confirm_login_allowed rechaza inactivo o sin is_staff con el mensaje de error_cuenta_sin_permiso (code cuenta_sin_permiso); para que la cuenta inactiva llegue a ese mensaje usa AllowAllUsersModelBackend solo dentro del formulario (authenticate con backend explícito) o compruébala antes. AmbienteForm(ModelForm de Ambiente) solo declarado: fields = los de editar_peticion sin lat/lon, más lat y lon como DecimalField(max_digits=9, decimal_places=6) y alias/servicios como CharField; tipo_ambiente, unidad y edificio con to_field_name='codigo'. La validación la completa W1.5. |
| `UbicaUAGRM/apps/portal/tests/test_acceso.py` | crear | A3 | 0 | W0.2 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/portal/tests/test_panel.py` | crear | A3 | 0 | W0.2 | `UbicaUAGRM/apps/portal/tests.py` |
| `UbicaUAGRM/apps/geodatos/models.py` | modificar | A1 | 1 | O1.1 | save() de Sede y Edificio llama a services para area_m2 y centro; save() de Ambiente completa sede desde el edificio. No cambia campos ni migraciones. |
| `UbicaUAGRM/apps/geodatos/services.py` | crear | A1 | 1 | O1.1 | `UbicaUAGRM/apps/core/management/commands/verificar.py` · Funciones puras: area_m2(geom) con ST_Area geography, centro(geom) con point_on_surface, normalizar_uso(texto), dividir_lista(texto). Solo toma de verificar.py el estilo de docstrings y nombres en español. |
| `UbicaUAGRM/apps/geodatos/management/__init__.py` | crear | A1 | 1 | O1.1 | Vacío. |
| `UbicaUAGRM/apps/geodatos/management/commands/__init__.py` | crear | A1 | 1 | O1.1 | Vacío. |
| `UbicaUAGRM/apps/geodatos/management/commands/importar_gpkg.py` | crear | A1 | 1 | O1.1 | `UbicaUAGRM/apps/core/management/commands/verificar.py` · DataSource de django.contrib.gis.gdal; argumentos ruta, --grupo (int), --unidades (ruta json), --publicar. Transacción atómica; update_or_create por codigo; salida como importar_respuesta; CommandError con archivo_invalido. |
| `UbicaUAGRM/data/vicerrectorado/unidades.json` | crear | A1 | 1 | O1.1 | Lista de 10 objetos {codigo, nombre, sigla, tipo, padre} exactamente como CONTRATO.datos. |
| `UbicaUAGRM/apps/geodatos/admin.py` | reescribir | A1 | 1 | O1.2 | `UbicaUAGRM/apps/portal/admin.py` · GISModelAdmin para Sede, Edificio y Ambiente; ModelAdmin para Grupo, Unidad, TipoAmbiente, PerfilUsuario. Ambiente: list_display, filtros, búsqueda, acciones publicar/retirar, get_queryset con editables_por. admin.site.site_header, site_title, index_title y site_url = '/'. |
| `UbicaUAGRM/templates/admin/base_site.html` | crear | A1 | 1 | O1.2 | Extiende admin/base.html (plantilla de Django 6.1): bloque branding con escudo y «UbicaUAGRM · Administración»; bloque extrastyle carga geodatos/admin.css. Va en la carpeta templates del proyecto (DIRS) para tener prioridad sobre django.contrib.admin. |
| `UbicaUAGRM/apps/geodatos/static/geodatos/admin.css` | crear | A1 | 1 | O1.2 | Solo sobrescribe variables del admin (--primary, --secondary, --accent, --link-fg, --header-bg…) con la marca para claro y oscuro (@media prefers-color-scheme y [data-theme=dark] del admin). |
| `UbicaUAGRM/apps/geodatos/management/commands/crear_roles.py` | crear | A1 | 1 | O1.2 | `UbicaUAGRM/apps/core/management/commands/proteger_tablas.py` · Crea o actualiza el grupo de Django «Editores» con los permisos de CONTRATO.datos «Roles»; idempotente. |
| `UbicaUAGRM/apps/portal/selectors.py` | crear | A2 | 1 | W1.1 | ambientes_publicados(sede=None), edificios_con_publicados(), buscar(q) con unaccent + icontains sobre nombre, alias, unidad (nombre, sigla) y servicios; serializadores a dict con las claves exactas de los fixtures api_*. alias y servicios son ArrayField: para buscar en ellos anota el texto con Func(F('servicios'), Value(' '), function='array_to_string', output_field=TextField()) y filtra con __unaccent__icontains; combina con Q(...) \| Q(...). |
| `UbicaUAGRM/apps/portal/views/api.py` | modificar | A2 | 1 | W1.1 | JsonResponse con los fixtures api_ambientes, api_edificios, api_buscar, api_buscar_vacio y error_consulta_corta como forma exacta. Coordenadas redondeadas a 6 decimales. |
| `UbicaUAGRM/apps/portal/views/publico.py` | modificar | A2 | 1 | W1.2 | inicio: contexto de inicio_contexto (sedes con conteo, categorías, URLs de la API, seleccion desde ?ambiente). |
| `UbicaUAGRM/apps/portal/templates/portal/home.html` | reescribir | A2 | 1 | W1.2 | Estructura de la maqueta P1 (lateral + mapa + leyenda + controles). Las URLs de la API van en data-atributos del contenedor del mapa. |
| `UbicaUAGRM/apps/portal/static/portal/map.js` | reescribir | A2 | 1 | W1.2 | Carga E2 y E3, dibuja edificios y puntos por color de categoría, lista, filtros por sede, búsqueda con E4 (debounce 250 ms, mínimo 2 letras), selección y ventana, ?ambiente, mapa base Mapa/Satélite, cerca de mí, leyenda, estados de P1. Todo texto de datos con textContent. |
| `UbicaUAGRM/apps/portal/static/portal/css/portal.css` | crear | A2 | 1 | W1.2 | Estilos de P1 (lateral, resultados, controles, leyenda, ventana, hoja inferior móvil) con var(--…). |
| `UbicaUAGRM/apps/portal/views/ficha.py` | modificar | A2 | 1 | W1.3 | ambiente_detalle (solo publicados, 404 si no) y ambiente_qr con segno: SVG de request.build_absolute_uri(ficha); ?descargar=1 agrega Content-Disposition con QR-<codigo>.svg. |
| `UbicaUAGRM/apps/portal/templates/portal/ficha.html` | crear | A2 | 1 | W1.3 | `UbicaUAGRM/apps/portal/templates/portal/home.html` · Estructura de la maqueta P2; minimapa Leaflet con edificio y punto; botón Compartir con navigator.share o copia al portapapeles. |
| `UbicaUAGRM/apps/portal/templates/404.html` | crear | A2 | 1 | W1.3 | `UbicaUAGRM/apps/portal/templates/portal/home.html` · Extiende portal/base.html con los textos de error_ambiente_no_encontrado. |
| `UbicaUAGRM/apps/portal/static/portal/css/ficha.css` | crear | A2 | 1 | W1.3 | Estilos de P2 y de 404 con var(--…). |
| `UbicaUAGRM/requirements/base.txt` | modificar | A2 | 1 | W1.3 | Agregar segno>=1.6. |
| `UbicaUAGRM/apps/portal/views/acceso.py` | modificar | A3 | 1 | W1.4 | AccesoView(LoginView) con template portal/login.html, formulario AccesoForm que distingue credenciales_invalidas y cuenta_sin_permiso (inactiva o sin staff) con los mensajes de los fixtures; redirige a next seguro o a panel; si ya hay sesión staff, redirige a panel. salir = LogoutView con mensaje «Cerraste sesión.» y redirección a home. |
| `UbicaUAGRM/apps/portal/templates/portal/login.html` | reescribir | A3 | 1 | W1.4 | Estructura de la maqueta P3; bloque encabezado vacío (la pantalla no muestra el encabezado del portal). |
| `UbicaUAGRM/apps/portal/static/portal/css/acceso.css` | crear | A3 | 1 | W1.4 | Estilos de P3 con var(--…). El fondo de contornos de edificios es un SVG estático inline en la plantilla. |
| `UbicaUAGRM/apps/portal/forms.py` | modificar | A3 | 1 | W1.5 | Completa AmbienteForm: clean() arma geom = Point(lon, lat, srid=4326), convierte alias y servicios (texto separado por ;) en listas y deja que la validación del modelo (RN4, RN7) agregue sus errores. AccesoForm no se toca. |
| `UbicaUAGRM/apps/portal/views/panel.py` | modificar | A3 | 1 | W1.5 | staff_member_required(login_url='login'). Consultas con Ambiente.objects.editables_por(request.user) y puede_editar (están en el modelo; apps/portal/selectors.py es de A2 y no lo usas). ambiente_ajeno: renderiza portal/dashboard.html con el contexto del panel, messages.error con el mensaje del fixture y status=403. Edificios del grupo serializados con django.core.serializers.serialize('geojson', …, fields=('codigo','nombre','pisos')) para json_script edificios-data. Publicar o retirar exige el permiso geodatos.publicar_ambiente. |
| `UbicaUAGRM/apps/portal/templates/portal/dashboard.html` | reescribir | A3 | 1 | W1.5 | Estructura de la maqueta P4; sobrescribe el bloque encabezado con el del panel (usuario, rol, Cerrar sesión). |
| `UbicaUAGRM/apps/portal/templates/portal/ambiente_form.html` | crear | A3 | 1 | W1.5 | `UbicaUAGRM/apps/portal/templates/portal/office_form.html` · Estructura de la maqueta P5 con el mapa de ubicación. |
| `UbicaUAGRM/apps/portal/templates/portal/office_form.html` | eliminar | A3 | 1 | W1.5 | Lo reemplaza ambiente_form.html. |
| `UbicaUAGRM/apps/portal/static/portal/css/panel.css` | crear | A3 | 1 | W1.5 | Estilos de P4 y P5 con var(--…). |
| `UbicaUAGRM/apps/portal/static/portal/js/panel.js` | crear | A3 | 1 | W1.5 | `UbicaUAGRM/apps/portal/static/portal/map.js` · Mapa del formulario: edificios desde json_script edificios-data, punto arrastrable que escribe lat y lon con 6 decimales, aviso visual si el punto sale del edificio; deshabilita botones al enviar (estados «Guardando…»). |
| `UbicaUAGRM/apps/portal/models.py` | modificar | A1 | 2 | Q2.1 | Eliminar el modelo Office (el archivo queda vacío salvo el import). |
| `UbicaUAGRM/apps/portal/migrations/0003_eliminar_office.py` | crear | A1 | 2 | Q2.1 | `UbicaUAGRM/apps/portal/migrations/0002_demo_office.py` · Generada con makemigrations portal --name eliminar_office (DeleteModel). |
| `UbicaUAGRM/apps/portal/admin.py` | reescribir | A1 | 2 | Q2.1 | Quitar el registro de Office; el admin de datos vive en apps/geodatos/admin.py. |
| `UbicaUAGRM/apps/portal/static/portal/site.css` | eliminar | A1 | 2 | Q2.1 | Ya no lo carga ninguna plantilla (comprobar con búsqueda de «site.css»). |
| `UbicaUAGRM/README.md` | modificar | A1 | 2 | Q2.1 | Agregar: importar_gpkg, crear_roles, rutas del portal, panel y admin, y cómo cambiar el tema. Incluir la sección «Fuentes externas»: los mapas base (OpenStreetMap y Esri World Imagery) se configuran con las variables MAPA_BASE_* de .env y no requieren clave. |
| `UbicaUAGRM/config/settings/base.py` | modificar | A2 | 2 | Q2.2 | Agregar MAPAS_BASE leyendo las 5 variables MAPA_BASE_* con env(..., default=...) exactamente como CONTRATO.otros; y 'apps.portal.context_processors.mapas_base' en TEMPLATES[0]['OPTIONS']['context_processors']. |
| `UbicaUAGRM/apps/portal/context_processors.py` | crear | A2 | 2 | Q2.2 | `UbicaUAGRM/apps/portal/urls.py` · def mapas_base(request): return {'mapas_base': settings.MAPAS_BASE}. Del ancla solo el estilo de imports y docstring. |
| `UbicaUAGRM/apps/portal/templates/portal/base.html` | modificar | A2 | 2 | Q2.2 | Antes de extra_scripts: {{ mapas_base\|json_script:"mapas-base" }}. |
| `UbicaUAGRM/apps/portal/static/portal/map.js` | modificar | A2 | 2 | Q2.2 | Reemplaza las URLs y atribuciones fijas por JSON.parse(document.getElementById('mapas-base').textContent); los botones Mapa/Satélite usan nombre de cada entrada. |
| `UbicaUAGRM/apps/portal/static/portal/js/panel.js` | modificar | A2 | 2 | Q2.2 | Igual que map.js: usa mapas_base.calles. |
| `UbicaUAGRM/apps/portal/templates/portal/ficha.html` | modificar | A2 | 2 | Q2.2 | El minimapa usa mapas_base.calles en vez de la URL fija. |
| `UbicaUAGRM/.env.example` | crear | A2 | 2 | Q2.2 | `UbicaUAGRM/config/env.py` · Plantilla sin secretos con todas las variables que lee config/env.py y settings: SECRET_KEY= (vacío), DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD= (vacío), DB_SSLMODE, comentario del Session pooler con <REGION> y <PROJECT_REF> como marcadores, y la sección «# Mapas base (servicios externos, sin clave)» con las 5 MAPA_BASE_* y sus valores por defecto. |
| `UbicaUAGRM/apps/core/management/commands/verificar.py` | modificar | A2 | 2 | Q2.2 | Nuevo paso 5 «Mapas base (servicios externos)»: por cada entrada de settings.MAPAS_BASE muestra nombre y dominio (urlparse) y pide la tesela {z}=0,{x}=0,{y}=0,{s}=a con urllib (timeout 5 s, User-Agent UbicaUAGRM); OK si responde 200, si no lo marca con falla y la ayuda «Revisa la conexión a internet o la variable MAPA_BASE_* en .env». |
| `UbicaUAGRM/apps/portal/tests/test_mapas_base.py` | crear | A2 | 2 | Q2.2 | Imita la estructura de apps/portal/tests/test_publico.py (la creó W0.3): TestCase con crear_datos_prueba() y self.client. |

## 6. Tareas

| ID | Agente | Ola | Título | Depende de | Pantallas | Modelo |
|---|---|---|---|---|---|---|
| [O0.1](tareas/ola-0-contrato/O0.1.md) | A1 | 0 | Modelo de datos común, reglas y pruebas de datos | — | — | potente |
| [W0.1](tareas/ola-0-contrato/W0.1.md) | A2 | 0 | Rutas del portal y sistema visual con tema | — | — | intermedio |
| [W0.2](tareas/ola-0-contrato/W0.2.md) | A3 | 0 | Formularios del portal y pruebas de aceptación de acceso y panel | — | — | intermedio |
| [W0.3](tareas/ola-0-contrato/W0.3.md) | A2 | 0 | Pruebas de aceptación del portal público y la API | — | — | intermedio |
| [O1.1](tareas/ola-1-implementacion/O1.1.md) | A1 | 1 | Cálculos al guardar e importador del GeoPackage | O0.1 | — | intermedio |
| [O1.2](tareas/ola-1-implementacion/O1.2.md) | A1 | 1 | Admin de Django con mapa, marca y roles | O1.1 | P6-admin | intermedio |
| [W1.1](tareas/ola-1-implementacion/W1.1.md) | A2 | 1 | API del mapa y búsqueda | O0.1, W0.1, W0.3 | — | intermedio |
| [W1.2](tareas/ola-1-implementacion/W1.2.md) | A2 | 1 | Portal público: mapa, búsqueda y tema | W1.1 | P1-inicio | intermedio |
| [W1.3](tareas/ola-1-implementacion/W1.3.md) | A2 | 1 | Ficha pública con QR y página 404 | O0.1, W0.1, W0.3 | P2-ficha | intermedio |
| [W1.4](tareas/ola-1-implementacion/W1.4.md) | A3 | 1 | Acceso del personal | W0.1, W0.2 | P3-acceso | intermedio |
| [W1.5](tareas/ola-1-implementacion/W1.5.md) | A3 | 1 | Panel de oficinas y edición con mapa | W0.1, W0.2, O0.1, W1.4 | P4-panel, P5-editar | intermedio |
| [Q2.1](tareas/ola-2-integracion/Q2.1.md) | A1 | 2 | Integración: retirar Office, limpiar y suite completa | O1.2, W1.2, W1.3, W1.5 | — | intermedio |
| [Q2.2](tareas/ola-2-integracion/Q2.2.md) | A2 | 2 | Mapas base configurables en .env (fuente externa) | W1.2, W1.3, W1.5 | — | ligero |

## 7. Pruebas de aceptación

| Archivo | La escribe | La pone en verde | Casos |
|---|---|---|---|
| `UbicaUAGRM/apps/geodatos/tests/test_reglas.py` | O0.1 | O0.1 | 9 |
| `UbicaUAGRM/apps/geodatos/tests/test_modelos.py` | O0.1 | O1.1 | 4 |
| `UbicaUAGRM/apps/geodatos/tests/test_importar.py` | O0.1 | O1.1 | 6 |
| `UbicaUAGRM/apps/geodatos/tests/test_admin.py` | O0.1 | O1.2 | 6 |
| `UbicaUAGRM/apps/portal/tests/test_api.py` | W0.3 | W1.1 | 9 |
| `UbicaUAGRM/apps/portal/tests/test_contrato.py` | W0.3 | W1.1 | 4 |
| `UbicaUAGRM/apps/portal/tests/test_publico.py` | W0.3 | W1.2 | 7 |
| `UbicaUAGRM/apps/portal/tests/test_ficha.py` | W0.3 | W1.3 | 6 |
| `UbicaUAGRM/apps/portal/tests/test_acceso.py` | W0.2 | W1.4 | 8 |
| `UbicaUAGRM/apps/portal/tests/test_panel.py` | W0.2 | W1.5 | 9 |
| `UbicaUAGRM/apps/portal/tests/test_mapas_base.py` | Q2.2 | Q2.2 | 4 |

## 8. Criterio de finalización global

Cada tarea termina con `python UbicaUAGRM/docs/etapa-1-portal/verificar.py <ID>` en OK. El caso de uso termina cuando, además, la suite completa de cada repo pasa:

**ubica** (`UbicaUAGRM`):

```
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.venv\Scripts\python.exe manage.py test apps
```

## 9. Fuera de alcance

- Capas punto_interes (entradas, extintores), area (canchas, jardines) y via (senderos): siguiente CU.
- Fotos de ambientes y Supabase Storage.
- Rutas del ítem 22 (camino del visitante o guía para no videntes).
- Consultas espaciales tipo ArcMap en la web (Select by Attributes / by Location, buffer, crear capa desde selección) y gestión genérica de capas.
- Layout e impresión del plano en PDF.
- Registro público de usuarios o recuperación de contraseña por correo.
- Despliegue en un servidor público y ejecución de migrate o importar_gpkg contra Supabase (lo hace el responsable, no los agentes).
