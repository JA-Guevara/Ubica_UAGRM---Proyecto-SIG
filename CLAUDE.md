# UbicaUAGRM · guía para agentes

SIG web de la UAGRM: portal público con mapa, acceso del personal, panel propio y admin de Django.
Materia INF442-SA (2-2026), capa 5 · Vicerrectorado (2).

## Stack

- Django 6.1 + GeoDjango (`django.contrib.gis`) · PostgreSQL + PostGIS (Supabase) · plantillas Django + Leaflet 1.9 (sin framework JS).
- Toda geometría en **WGS84, SRID 4326**. Distancias y áreas en metros con `geography`.
- Python 3.12 en `.venv` (Windows). Comandos en **PowerShell**, desde la raíz del repo.

## Estructura

```
config/env.py            lee .env (DB_*, SECRET_KEY, GDAL/GEOS). Único lugar para configuración variable
config/settings/         base.py · dev.py (manage.py) · prod.py (wsgi/asgi)
apps/core/               comandos: verificar, proteger_tablas
apps/geodatos/           modelo de datos común: grupo, sede, edificio, unidad, tipo_ambiente, ambiente, punto_interes, area, via, foto, perfil
apps/capas/              motor SIG genérico, importación multi-formato, consultas PostGIS, visor (/visor/), layout PDF y OpenAPI (/api/docs/)
apps/portal/             portal público, API JSON del mapa, acceso del personal y panel
apps/portal/views/       publico.py · ficha.py · api.py · acceso.py · panel.py
apps/portal/static/portal/css/   tokens.css (colores) · base.css (componentes comunes) · <pantalla>.css
data/vicerrectorado/     GeoPackage de QGIS y unidades.json (datos de la capa 5)
docs/                    README (índice y tablero) · bitacora-agentes.md · 00-fundamentos/ · etapa-N-<tema>/ (paquete por etapa, tareas por ola)
```

## Comandos

```powershell
.venv\Scripts\python.exe manage.py verificar                 # .env, GDAL, conexión, PostGIS
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.venv\Scripts\python.exe manage.py test apps                 # suite completa
.venv\Scripts\python.exe manage.py test apps.portal.tests.test_api   # un módulo
```

## Convenciones

- Código y textos en español. Nombres en `snake_case`; modelos en singular (`Ambiente`, `Edificio`).
- Vistas delgadas: consultas en `selectors.py`, reglas y cálculos en `services.py` o en el modelo.
- Cada app guarda sus pruebas en `tests/` (paquete). Los datos de prueba comunes están en `apps/geodatos/tests/datos.py`.
- `codigo` de cada entidad: solo `A-Z`, `0-9` y `-` (ej. `CAMPUS-RTT-TIT`).
- GeoJSON: coordenadas `[lon, lat]`. Leaflet: `[lat, lon]`.
- Plantillas públicas extienden `portal/base.html`; el admin usa `admin/base_site.html`.

## Reglas transversales

- **No crees copias ni carpetas paralelas**: modifica lo que existe.
- **Sin secretos en el código**: contraseñas, claves y conexiones solo en `.env` (no se sube a Git).
- **No ejecutes** `migrate`, `importar_gpkg` ni `proteger_tablas` contra Supabase durante una tarea; las pruebas usan la base de pruebas que crea Django.
- **Colores solo desde `tokens.css`** con `var(--...)`. Tema claro por defecto y oscuro con `[data-theme="dark"]` en `<html>`.
- Datos de la base que se pintan con JavaScript van con `textContent` o escapados, nunca con `innerHTML`.
- Solo cuentas activas con `is_staff` entran al panel y al admin; un editor solo modifica ambientes de su grupo.
