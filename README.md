# UbicaUAGRM

Sistema de Información Geográfica web de la UAGRM: portal público con mapa y panel de administración (admin de Django).

**Stack:** Django 6.1 + GeoDjango · PostgreSQL + PostGIS (Supabase) · Leaflet · todo en WGS84 (EPSG:4326).

## Estructura

```
UbicaUAGRM/
├── .env                  ← TU configuración (contraseñas). No se sube a Git
├── .env.example          ← plantilla del .env
├── manage.py             ← usa config.settings.dev por defecto
├── requirements.txt      ← dependencias (apunta a requirements/base.txt)
├── requirements/
│   ├── base.txt          ← Django, django-environ, psycopg
│   └── prod.txt          ← + gunicorn para el servidor
├── config/
│   ├── env.py            ← lee .env: base de datos y GDAL/GEOS (un solo lugar)
│   ├── settings/
│   │   ├── base.py       ← configuración común
│   │   ├── dev.py        ← desarrollo (tu PC)
│   │   └── prod.py       ← servidor público (HTTPS, cookies seguras)
│   ├── urls.py
│   ├── wsgi.py / asgi.py ← usan config.settings.prod
└── apps/
    ├── core/             ← comandos: verificar, proteger_tablas
    ├── geodatos/         ← modelos geográficos (edificio, ambiente, unidad...)
    └── portal/           ← sitio público y panel de oficinas
```

**Regla:** lo que cambia entre computadoras se cambia en `.env`, nunca en el código.

## Puesta en marcha (Windows)

1. **Instala GDAL/GEOS con OSGeo4W** (GeoDjango los necesita aunque la base esté en Supabase).
   Descarga el instalador de https://trac.osgeo.org/osgeo4w/ → *Express Install* → marca **GDAL**.
   Déjalo en `C:\OSGeo4W`: el proyecto lo detecta solo.

2. **Instala las dependencias** (desde la carpeta del proyecto, en PowerShell):
   ```powershell
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Completa el `.env`**: escribe la contraseña de Supabase en `DB_PASSWORD`.

4. **Verifica la configuración**:
   ```powershell
   python manage.py verificar
   ```
   Te dice qué falta: `.env`, contraseña, GDAL, conexión o PostGIS.
   Si la conexión falla por red, usa el *Session pooler* (instrucciones dentro del `.env`).

5. **Crea las tablas, roles y el administrador**:
   ```powershell
   python manage.py migrate
   python manage.py proteger_tablas
   python manage.py crear_roles
   python manage.py createsuperuser
   python manage.py runserver
   ```

6. **Carga completa del Vicerrectorado (con correcciones y capas complementarias)**:
   ```powershell
   python manage.py cargar_datos_vicerrectorado
   ```
   También puedes usar `python manage.py importar_gpkg data\vicerrectorado\edificio_vicerrectorado.gpkg --grupo 5 --unidades data\vicerrectorado\unidades.json --publicar`.

`migrate` activa PostGIS y `unaccent`. `proteger_tablas` activa RLS en Supabase para que su API automática no exponga las tablas; ejecútalo después de cada `migrate`. `crear_roles` crea o actualiza de forma idempotente el grupo de permisos `Editores`.

## Rutas principales

- `/` — Portal público ciudadano con mapa interactivo, filtros por sede y buscador.
- `/visor/` — Visor SIG Web completo estilo ArcMap: gestor de capas y simbología, tabla de atributos editable, importación multi-formato (`.gpkg`, `.geojson`, `.zip` Shapefile, `.kml`/`.kmz`, `.csv`), exportación (`GeoJSON`, `CSV`, `Shapefile .zip`), digitalización/snapping con Leaflet-Geoman, `Select by Attributes`, `Select by Location`, buffer geodésico, medición y creación de capas desde selección.
- `/visor/layout/` — Compositor de plano digital con leyenda, escala, norte, grilla WGS84, tabla de infraestructura e impresión/exportación a PDF.
- `/api/docs/` y `/api/schema/` — Documentación OpenAPI 3.0.3 de la API REST/GeoJSON.
- `/oficina/<codigo>/` y `/oficina/<codigo>/qr.svg` — Ficha pública móvil y QR en SVG (`?descargar=1`).
- `/api/mapa/ambientes/`, `/api/mapa/edificios/`, `/api/buscar/` — API GeoJSON/JSON del portal público.
- `/acceso/`, `/salir/`, `/panel/` — Acceso editorial por grupo y panel de oficinas.
- `/admin/` — Administración completa de Django (`geodatos`, `capas`, catálogo y usuarios).

## Tema claro y oscuro

- Pulsa el botón **☼** en la cabecera del portal público, acceso o panel para alternar entre modo claro y oscuro.
- La preferencia se persiste en `localStorage` bajo la clave `ubica-tema` (`light` o `dark`) mediante el atributo `data-theme` en `<html>`; si no existe preferencia guardada, se respeta `prefers-color-scheme` del navegador.

## Fuentes externas

- Los mapas base (OpenStreetMap para calles y Esri World Imagery para satélite) son servicios externos que **no requieren clave API** y no se almacenan en PostGIS.
- Se configuran mediante las variables `MAPA_BASE_*` de `.env` (`MAPA_BASE_CALLES_URL`, `MAPA_BASE_CALLES_ATRIBUCION`, `MAPA_BASE_SATELITE_URL`, `MAPA_BASE_SATELITE_ATRIBUCION` y `MAPA_BASE_ZOOM_MAX`).
- `python manage.py verificar` comprueba automáticamente la conectividad y dominio de cada fuente externa configurada.

## Servidor público

Variables en el servidor: `DJANGO_SETTINGS_MODULE=config.settings.prod`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `EMAIL_BACKEND` (`django.core.mail.backends.smtp.EmailBackend`) y las `DB_*`. Instalar con `pip install -r requirements/prod.txt` y ejecutar `python manage.py collectstatic`.

## Notas

- El plan gratuito de Supabase pausa el proyecto tras 7 días de poca actividad: ábrelo antes de una demo.
- `python manage.py check --deploy --settings=config.settings.prod` revisa la configuración de producción.
