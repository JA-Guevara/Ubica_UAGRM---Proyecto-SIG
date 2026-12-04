"""
Toda la configuración que cambia entre computadoras vive en el archivo .env.

Este módulo lo lee una sola vez y entrega:
- `env`: para leer variables con tipo (env.bool, env.int, env.list...).
- `database_config()`: la conexión a PostgreSQL + PostGIS (Supabase o local).
- `configurar_gis()`: las rutas de GDAL/GEOS que necesita GeoDjango en Windows.

Nunca escribas contraseñas ni claves en el código: van en .env (que no se sube a Git).
"""
import os
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / '.env'

env = environ.Env()
if ENV_FILE.exists():
    environ.Env.read_env(ENV_FILE, overwrite=False)


def database_config():
    """Conexión a la base de datos.

    Opción 1 (recomendada): variables separadas DB_HOST, DB_PORT, DB_NAME,
    DB_USER, DB_PASSWORD y DB_SSLMODE. Así la contraseña no necesita escaparse.
    Opción 2: una sola variable DATABASE_URL (si existe, tiene prioridad).
    """
    engine = 'django.contrib.gis.db.backends.postgis'
    if env.str('DATABASE_URL', default=''):
        config = env.db_url('DATABASE_URL', engine=engine)
    else:
        config = {
            'ENGINE': engine,
            'HOST': env.str('DB_HOST', default='localhost'),
            'PORT': env.int('DB_PORT', default=5432),
            'NAME': env.str('DB_NAME', default='postgres'),
            'USER': env.str('DB_USER', default='postgres'),
            'PASSWORD': env.str('DB_PASSWORD', default=''),
            'OPTIONS': {'sslmode': env.str('DB_SSLMODE', default='require')},
        }
    config.setdefault('CONN_MAX_AGE', env.int('DB_CONN_MAX_AGE', default=60))
    config.setdefault('CONN_HEALTH_CHECKS', True)
    return config


def configurar_gis():
    """Devuelve (GDAL_LIBRARY_PATH, GEOS_LIBRARY_PATH).

    - Si están definidas en .env, se usan tal cual.
    - En Windows, si no están, se buscan en OSGeo4W (por defecto C:\\OSGeo4W).
    - En Linux/macOS se dejan en None: Django las encuentra solo.
    """
    gdal = env.str('GDAL_LIBRARY_PATH', default='') or None
    geos = env.str('GEOS_LIBRARY_PATH', default='') or None

    if os.name == 'nt':
        root = Path(env.str('OSGEO4W_ROOT', default=r'C:\OSGeo4W'))
        bin_dir = root / 'bin'
        if bin_dir.is_dir():
            os.environ['PATH'] = f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"
            if hasattr(os, 'add_dll_directory'):
                os.add_dll_directory(str(bin_dir))
            os.environ.setdefault('PROJ_LIB', str(root / 'share' / 'proj'))
            os.environ.setdefault('GDAL_DATA', str(root / 'apps' / 'gdal' / 'share' / 'gdal'))
            if gdal is None:
                candidatos = sorted(bin_dir.glob('gdal[0-9]*.dll'))
                gdal = str(candidatos[-1]) if candidatos else None
            if geos is None and (bin_dir / 'geos_c.dll').exists():
                geos = str(bin_dir / 'geos_c.dll')
    return gdal, geos
