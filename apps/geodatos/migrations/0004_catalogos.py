from django.db import migrations


GRUPOS = [
    (1, 'RECT1'), (2, 'RECT2'), (3, 'RECT3'), (4, 'VICE1'),
    (5, 'VICE2'), (6, 'ORGESP'), (7, 'FUP'), (8, 'POSG'),
    (9, 'FAC'), (10, 'CARR'), (11, 'ACRED'), (12, 'EXTINV'),
    (13, 'DTIC'), (14, 'LAB'), (15, 'BIBLIO'), (16, 'CENTROS'),
    (17, 'KIOSCOS'), (18, 'DEPORTE'), (19, 'COMIDA'),
    (20, 'PARQUEO'), (21, 'MOVIL'), (22, 'RUTAS'),
]


SEDES = [
    ('CAMPUS', 'Campus Universitario', 'campus'),
    ('CU', 'Ciudad Universitaria', 'campus'),
    ('VALLECITO', 'El Vallecito', 'campus'),
    ('MUSEO', 'Museo de Historia Natural Noel Kempff Mercado', 'instalacion_externa'),
]


TIPOS = [
    ('OFICINA', 'Oficina', 'administrativo', '#1F6FEB', 'building', 1),
    ('SECRETARIA', 'Secretaría', 'administrativo', '#1F6FEB', 'desk', 2),
    ('CAJA', 'Caja', 'administrativo', '#1F6FEB', 'cash', 3),
    ('AULA', 'Aula', 'academico', '#8250DF', 'school', 10),
    ('LABORATORIO', 'Laboratorio', 'academico', '#8250DF', 'flask', 11),
    ('BIBLIOTECA', 'Biblioteca', 'academico', '#8250DF', 'library', 12),
    ('AUDITORIO', 'Auditorio', 'academico', '#8250DF', 'auditorium', 13),
    ('INVESTIGACION', 'Investigación', 'investigacion_extension', '#CF222E', 'research', 20),
    ('EXTENSION', 'Extensión', 'investigacion_extension', '#CF222E', 'extension', 21),
    ('CENTRO_INTERNO', 'Centro interno', 'investigacion_extension', '#CF222E', 'center', 22),
    ('CPD', 'CPD', 'tecnologia', '#2DA44E', 'server', 30),
    ('SALA_COMPUTO', 'Sala de cómputo', 'tecnologia', '#2DA44E', 'computer', 31),
    ('KIOSCO', 'Kiosco', 'servicios', '#BC4C00', 'kiosk', 40),
    ('FOTOCOPIADORA', 'Fotocopiadora', 'servicios', '#BC4C00', 'copy', 41),
    ('COMEDOR', 'Comedor', 'servicios', '#BC4C00', 'restaurant', 42),
    ('GUARDERIA', 'Guardería', 'servicios', '#BC4C00', 'child', 43),
    ('CONSULTORIO', 'Consultorio', 'salud_seguridad', '#DB2777', 'medical', 50),
    ('ENFERMERIA', 'Enfermería', 'salud_seguridad', '#DB2777', 'health', 51),
]


def cargar(apps, schema_editor):
    Grupo = apps.get_model('geodatos', 'Grupo')
    Sede = apps.get_model('geodatos', 'Sede')
    TipoAmbiente = apps.get_model('geodatos', 'TipoAmbiente')

    for numero, codigo in GRUPOS:
        tema = 'Oficinas administrativas del Vicerrectorado (2)' if numero == 5 else codigo
        Grupo.objects.update_or_create(
            id=numero,
            defaults={'codigo': codigo, 'tema': tema, 'contacto': ''},
        )

    for codigo, nombre, tipo in SEDES:
        Sede.objects.update_or_create(
            codigo=codigo,
            defaults={
                'nombre': nombre,
                'tipo': tipo,
                'municipio': 'Santa Cruz de la Sierra',
                'direccion': '',
            },
        )

    for codigo, nombre, categoria, color, icono, orden in TIPOS:
        TipoAmbiente.objects.update_or_create(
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
    TipoAmbiente = apps.get_model('geodatos', 'TipoAmbiente')
    Sede = apps.get_model('geodatos', 'Sede')
    Grupo = apps.get_model('geodatos', 'Grupo')
    TipoAmbiente.objects.filter(codigo__in=[fila[0] for fila in TIPOS]).delete()
    Sede.objects.filter(codigo__in=[fila[0] for fila in SEDES]).delete()
    Grupo.objects.filter(id__in=[fila[0] for fila in GRUPOS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('geodatos', '0003_modelos'),
    ]

    operations = [
        migrations.RunPython(cargar, retirar),
    ]
