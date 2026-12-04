from django.contrib.postgres.operations import UnaccentExtension
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('geodatos', '0001_activar_postgis'),
    ]

    operations = [
        UnaccentExtension(),
    ]
