from django.db import migrations


TIPOS_PUNTO = [
    ('ENTRADA', 'Entrada / acceso', 'acceso', '#24292F', 'door', 1),
    ('RAMPA', 'Rampa accesible', 'acceso', '#24292F', 'ramp', 2),
    ('GRADAS', 'Gradas / escalera', 'acceso', '#24292F', 'stairs', 3),
    ('EXTINTOR', 'Extintor', 'seguridad', '#D1242F', 'extinguisher', 10),
    ('BOTIQUIN', 'Botiquín', 'seguridad', '#D1242F', 'first-aid', 11),
    ('SALIDA_EMERGENCIA', 'Salida de emergencia', 'seguridad', '#D1242F', 'exit', 12),
    ('PUNTO_ENCUENTRO', 'Punto de encuentro', 'seguridad', '#D1242F', 'meeting', 13),
    ('SANITARIO', 'Sanitario', 'servicios_basicos', '#0969DA', 'restroom', 20),
    ('BEBEDERO', 'Bebedero', 'servicios_basicos', '#0969DA', 'water', 21),
]

TIPOS_AREA = [
    ('CANCHA_FUTBOL', 'Cancha de fútbol', 'deportivo', '#1A7F37', 'soccer', 1),
    ('CANCHA_MULTIPLE', 'Cancha múltiple', 'deportivo', '#1A7F37', 'court', 2),
    ('PISTA_ATLETISMO', 'Pista de atletismo', 'deportivo', '#1A7F37', 'track', 3),
    ('PISCINA', 'Piscina', 'deportivo', '#1A7F37', 'pool', 4),
    ('JARDIN', 'Jardín', 'area_verde', '#82C91E', 'garden', 10),
    ('AREA_VERDE', 'Área verde', 'area_verde', '#82C91E', 'tree', 11),
    ('PLAZA', 'Plaza', 'area_verde', '#82C91E', 'plaza', 12),
    ('PARQUEO', 'Parqueo', 'estacionamiento', '#8C959F', 'parking', 20),
]

TIPOS_VIA = [
    ('SENDERO', 'Sendero peatonal', 'peatonal', '#A0522D', 'walk', 1),
    ('ACERA', 'Acera', 'peatonal', '#A0522D', 'sidewalk', 2),
    ('PASILLO_TECHADO', 'Pasillo techado', 'peatonal', '#A0522D', 'covered', 3),
    ('VIA_INTERNA', 'Vía interna', 'vehicular', '#444C56', 'road', 10),
    ('CALLE', 'Calle', 'vehicular', '#444C56', 'street', 11),
]


def cargar(apps, schema_editor):
    TipoPunto = apps.get_model('geodatos', 'TipoPunto')
    TipoArea = apps.get_model('geodatos', 'TipoArea')
    TipoVia = apps.get_model('geodatos', 'TipoVia')

    for modelo, filas in (
        (TipoPunto, TIPOS_PUNTO),
        (TipoArea, TIPOS_AREA),
        (TipoVia, TIPOS_VIA),
    ):
        for codigo, nombre, categoria, color, icono, orden in filas:
            modelo.objects.update_or_create(
                codigo=codigo,
                defaults={
                    'nombre': nombre,
                    'categoria': categoria,
                    'color': color,
                    'icono': icono,
                    'orden': orden,
                    'descripcion': '',
                },
            )


def retirar(apps, schema_editor):
    for nombre_modelo, filas in (
        ('TipoPunto', TIPOS_PUNTO),
        ('TipoArea', TIPOS_AREA),
        ('TipoVia', TIPOS_VIA),
    ):
        modelo = apps.get_model('geodatos', nombre_modelo)
        modelo.objects.filter(codigo__in=[fila[0] for fila in filas]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('geodatos', '0005_capas_complementarias'),
    ]

    operations = [
        migrations.RunPython(cargar, retirar),
    ]
