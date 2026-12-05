"""
Configuración común a todos los entornos de UbicaUAGRM.

Lo que cambia entre computadoras (contraseñas, servidor, DEBUG...) NO se edita
aquí: se cambia en el archivo .env. Ver config/env.py y .env.example.
"""
from config.env import BASE_DIR, configurar_gis, database_config, env

# --- Seguridad básica (valores desde .env) ---------------------------------
SECRET_KEY = env.str('SECRET_KEY')
DEBUG = env.bool('DEBUG', default=False)
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'

# --- Aplicaciones -----------------------------------------------------------
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',
    'django.contrib.gis',          # GeoDjango: geometrías y consultas espaciales
]
PROJECT_APPS = [
    'apps.core',       # utilidades del proyecto (comandos verificar, proteger_tablas)
    'apps.geodatos',   # modelo de datos geográfico común (edificio, ambiente, unidad...)
    'apps.capas',      # motor SIG genérico de capas, consultas espaciales y exportación
    'apps.portal',     # sitio público y panel de oficinas
]
INSTALLED_APPS = DJANGO_APPS + PROJECT_APPS

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.portal.context_processors.mapas_base',
            ],
        },
    },
]

# --- Base de datos: PostgreSQL + PostGIS (Supabase o local) ----------------
DATABASES = {'default': database_config()}
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- GeoDjango: GDAL y GEOS (en Windows vienen de OSGeo4W) ------------------
_gdal, _geos = configurar_gis()
if _gdal:
    GDAL_LIBRARY_PATH = _gdal
if _geos:
    GEOS_LIBRARY_PATH = _geos

# --- Contraseñas ------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# --- Idioma y zona horaria --------------------------------------------------
LANGUAGE_CODE = 'es'
TIME_ZONE = 'America/La_Paz'
USE_I18N = True
USE_TZ = True

# --- Archivos estáticos y subidos -------------------------------------------
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# --- Correo (en desarrollo se muestra en la consola) ------------------------
MAILERS = {
    'default': {
        'BACKEND': env.str('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend'),
    },
}

# --- Inicio de sesión del portal --------------------------------------------
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'panel'
LOGOUT_REDIRECT_URL = 'home'

# --- Mapas base (servicios externos, sin clave) ---------------------------
_MAPA_BASE_ZOOM_MAX = env.int('MAPA_BASE_ZOOM_MAX', default=19)
MAPAS_BASE = {
    'calles': {
        'nombre': 'Mapa',
        'url': env.str(
            'MAPA_BASE_CALLES_URL',
            default='https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
        ),
        'atribucion': env.str(
            'MAPA_BASE_CALLES_ATRIBUCION',
            default='© OpenStreetMap',
        ),
        'zoom_max': _MAPA_BASE_ZOOM_MAX,
    },
    'satelite': {
        'nombre': 'Satélite',
        'url': env.str(
            'MAPA_BASE_SATELITE_URL',
            default='https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        ),
        'atribucion': env.str(
            'MAPA_BASE_SATELITE_ATRIBUCION',
            default='Imágenes © Esri',
        ),
        'zoom_max': _MAPA_BASE_ZOOM_MAX,
    },
}
