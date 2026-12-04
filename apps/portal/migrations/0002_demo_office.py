from django.db import migrations


DEMO_OFFICE_NAME = 'Oficina de ejemplo (no oficial)'


def add_demo_office(apps, schema_editor):
    Office = apps.get_model('portal', 'Office')
    Office.objects.get_or_create(
        name=DEMO_OFFICE_NAME,
        defaults={
            'category': 'Demostración',
            'description': (
                'Punto ficticio para probar el mapa. Reemplazar por datos y '
                'coordenadas oficiales antes de compartir el portal.'
            ),
            'address': 'Ubicación de muestra en el campus central',
            'latitude': '-17.783300',
            'longitude': '-63.182100',
            'is_published': True,
        },
    )


def remove_demo_office(apps, schema_editor):
    Office = apps.get_model('portal', 'Office')
    Office.objects.filter(name=DEMO_OFFICE_NAME).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('portal', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(add_demo_office, remove_demo_office),
    ]
