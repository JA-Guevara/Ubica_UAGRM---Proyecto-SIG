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

5. **Crea las tablas y el administrador**:
   ```powershell
   python manage.py migrate
   python manage.py proteger_tablas
   python manage.py createsuperuser
   python manage.py runserver
   ```
   - Portal público: http://127.0.0.1:8000/
   - Admin de Django: http://127.0.0.1:8000/admin/

`migrate` activa PostGIS solo. `proteger_tablas` activa RLS en Supabase para que su API automática no exponga las tablas; ejecútalo después de cada `migrate`.

## Servidor público

Variables en el servidor: `DJANGO_SETTINGS_MODULE=config.settings.prod`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` y las `DB_*`. Instalar con `pip install -r requirements/prod.txt` y ejecutar `python manage.py collectstatic`.

## Notas

- El plan gratuito de Supabase pausa el proyecto tras 7 días de poca actividad: ábrelo antes de una demo.
- `python manage.py check --deploy --settings=config.settings.prod` revisa la configuración de producción.
# Ubica_UAGRM---Proyecto-SIG
