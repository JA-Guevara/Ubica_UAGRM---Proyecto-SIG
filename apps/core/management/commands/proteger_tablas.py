"""python manage.py proteger_tablas — activa RLS en las tablas del esquema public.

Supabase publica una API automática sobre el esquema public. Con RLS activo y sin
políticas, esa API no puede leer ni escribir las tablas; Django sigue funcionando
porque se conecta como dueño de las tablas. Ejecutarlo después de cada migrate.
"""
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = 'Activa Row Level Security (RLS) en todas las tablas del esquema public.'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute(
                "select tablename from pg_tables "
                "where schemaname = 'public' and not rowsecurity "
                "and tablename <> 'spatial_ref_sys' order by tablename"
            )
            tablas = [fila[0] for fila in cursor.fetchall()]
            for tabla in tablas:
                cursor.execute(f'alter table public.{connection.ops.quote_name(tabla)} enable row level security')
                self.stdout.write(f'  RLS activado: {tabla}')
        if tablas:
            self.stdout.write(self.style.SUCCESS(f'{len(tablas)} tabla(s) protegidas.'))
        else:
            self.stdout.write(self.style.SUCCESS('Todas las tablas ya estaban protegidas.'))
