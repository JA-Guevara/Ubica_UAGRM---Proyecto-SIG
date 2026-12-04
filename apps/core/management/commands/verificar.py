"""python manage.py verificar — revisa que la configuración esté lista, paso a paso."""
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection

from config.env import ENV_FILE


class Command(BaseCommand):
    help = 'Revisa .env, GDAL/GEOS, la conexión a la base y PostGIS.'

    def ok(self, texto):
        self.stdout.write(self.style.SUCCESS(f'  [OK]  {texto}'))

    def falla(self, texto, ayuda=''):
        self.stdout.write(self.style.ERROR(f'  [X]   {texto}'))
        if ayuda:
            self.stdout.write(f'        → {ayuda}')
        self.errores += 1

    def handle(self, *args, **options):
        self.errores = 0
        db = settings.DATABASES['default']
        self.stdout.write(self.style.MIGRATE_HEADING('Verificando UbicaUAGRM'))
        self.stdout.write(f'  Configuración: {settings.SETTINGS_MODULE} · DEBUG={settings.DEBUG}')

        # 1. Archivo .env
        if ENV_FILE.exists():
            self.ok(f'Archivo .env encontrado ({ENV_FILE.name})')
        else:
            self.falla('No existe el archivo .env', 'Copia .env.example como .env y complétalo.')

        # 2. Contraseña de la base
        if db.get('PASSWORD'):
            self.ok(f"Base configurada: {db.get('USER')}@{db.get('HOST')}:{db.get('PORT')}/{db.get('NAME')}")
        else:
            self.falla('DB_PASSWORD está vacío', 'Escribe la contraseña de Supabase en DB_PASSWORD dentro de .env.')

        # 3. GDAL y GEOS (GeoDjango)
        try:
            from django.contrib.gis import gdal, geos
            self.ok(f'GDAL {gdal.gdal_version().decode()} y GEOS {geos.geos_version().decode()} cargados')
        except Exception as exc:  # noqa: BLE001 - se muestra el motivo al usuario
            self.falla(
                f'No se pudo cargar GDAL/GEOS: {exc}',
                'En Windows instala OSGeo4W (https://trac.osgeo.org/osgeo4w/) en C:\\OSGeo4W '
                'o indica GDAL_LIBRARY_PATH y GEOS_LIBRARY_PATH en .env.',
            )

        # 4. Conexión y PostGIS
        try:
            with connection.cursor() as cursor:
                cursor.execute('select version()')
                self.ok(cursor.fetchone()[0].split(',')[0])
                cursor.execute("select extversion from pg_extension where extname = 'postgis'")
                fila = cursor.fetchone()
                if fila:
                    self.ok(f'PostGIS {fila[0]} activo')
                else:
                    self.falla('PostGIS no está activo', 'Ejecuta: python manage.py migrate (lo activa solo).')
        except Exception as exc:  # noqa: BLE001
            texto = str(exc).strip().splitlines()[0]
            ayuda = 'Revisa DB_HOST, DB_USER y DB_PASSWORD en .env.'
            if any(p in texto.lower() for p in ('translate host', 'resolve host', 'network is unreachable', 'no route to host', 'timeout', 'timed out')):
                ayuda = ('Revisa que DB_HOST esté bien escrito. Si lo está, la conexión directa de Supabase usa IPv6 y tu red puede no tenerlo: '
                         'usa el "Session pooler" (ver comentario en .env).')
            self.falla(f'No se pudo conectar a la base: {texto}', ayuda)

        self.stdout.write('')
        if self.errores:
            self.stdout.write(self.style.ERROR(f'{self.errores} problema(s) por resolver.'))
        else:
            self.stdout.write(self.style.SUCCESS('Todo listo. Si aún no lo hiciste: python manage.py migrate'))
