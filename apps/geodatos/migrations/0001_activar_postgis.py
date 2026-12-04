"""Activa la extensión PostGIS en la base (no hace nada si ya está activa)."""
from django.contrib.postgres.operations import CreateExtension
from django.db import migrations


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [CreateExtension('postgis')]
