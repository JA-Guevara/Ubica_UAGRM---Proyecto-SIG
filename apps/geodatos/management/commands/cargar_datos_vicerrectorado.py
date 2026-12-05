"""Carga e idempotencia completa de datos reales de la Capa 5 (Vicerrectorado) y capas complementarias."""
import re

from django.contrib.gis.geos import LineString, MultiPolygon, Point, Polygon
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.geodatos.models import (
    Ambiente,
    Area,
    Edificio,
    Grupo,
    PuntoInteres,
    Sede,
    TipoArea,
    TipoPunto,
    TipoVia,
    Via,
)


def _limpiar_telefono(texto):
    digitos = re.sub(r'\D+', '', str(texto or ''))
    if not digitos:
        return ''
    if digitos.startswith('3') and len(digitos) == 7:
        return f'3-{digitos[1:4]}-{digitos[4:]}'
    if len(digitos) == 8:
        return f'{digitos[:3]}-{digitos[3:]}'
    return str(texto).strip()


class Command(BaseCommand):
    help = 'Importa la Capa 5 con correcciones de origen y carga entidades complementarias de muestra.'

    def add_arguments(self, parser):
        parser.add_argument('--gpkg', default='data/vicerrectorado/edificio_vicerrectorado.gpkg')
        parser.add_argument('--unidades', default='data/vicerrectorado/unidades.json')
        parser.add_argument('--solo-base', action='store_true', help='Comportamiento por defecto: solo carga datos reales sin datos de muestra.')
        parser.add_argument('--con-muestra', action='store_true', help='Incluye entidades de muestra para pruebas sintéticas.')

    def handle(self, *args, **options):
        salida = call_command(
            'importar_gpkg',
            options['gpkg'],
            grupo=5,
            unidades=options['unidades'],
            publicar=True,
        )

        with transaction.atomic():
            # Correcciones de origen documentadas antes de cargar
            Edificio.objects.filter(codigo='CAMPUS-RTT').update(
                nombre='Departamento de registros, trámites y títulos',
                alias=['Registros y trámites'],
            )
            Edificio.objects.filter(codigo='MUSEO-HIST').update(
                nombre='Museo de Historia Natural Noel Kempff Mercado',
                alias=['Museo Noel Kempff Mercado'],
            )
            Edificio.objects.filter(codigo='CAMPUS-OV').update(
                nombre='Departamento de Orientación Vocacional',
                alias=['Orientación vocacional'],
            )

            for ed in Edificio.objects.filter(grupo_id=5):
                ed.nombre = ed.nombre.strip()
                ed.save()

            for amb in Ambiente.objects.filter(grupo_id=5):
                amb.nombre = ' '.join(amb.nombre.split())
                amb.descripcion = ' '.join(amb.descripcion.split())
                amb.telefono = _limpiar_telefono(amb.telefono)
                amb.full_clean()
                amb.save()

            if options['con_muestra'] and not options['solo_base']:
                self._cargar_complementarias()
            else:
                self._limpiar_muestra()

        self.stdout.write(self.style.SUCCESS(f'Datos Vicerrectorado listos · {salida}'))
        return salida

    def _limpiar_muestra(self):
        PuntoInteres.objects.filter(codigo__in=('CAMPUS-VICE-ENT01', 'CAMPUS-RTT-EXT01')).delete()
        Area.objects.filter(codigo__in=('CAMPUS-VICE-AV01', 'CAMPUS-RTT-PARQ01')).delete()
        Via.objects.filter(codigo__in=('CAMPUS-V001',)).delete()

    def _cargar_complementarias(self):
        grupo5 = Grupo.objects.get(pk=5)
        campus = Sede.objects.get(codigo='CAMPUS')
        vice = Edificio.objects.filter(codigo='CAMPUS-VICE').first()
        rtt = Edificio.objects.filter(codigo='CAMPUS-RTT').first()

        tipo_entrada = TipoPunto.objects.get(codigo='ENTRADA')
        tipo_extintor = TipoPunto.objects.get(codigo='EXTINTOR')
        tipo_jardin = TipoArea.objects.get(codigo='AREA_VERDE')
        tipo_parqueo = TipoArea.objects.get(codigo='PARQUEO')
        tipo_sendero = TipoVia.objects.get(codigo='SENDERO')

        pt_vice = vice.centro if (vice and vice.centro) else Point(-63.19152, -17.77779, srid=4326)
        pt_rtt = rtt.centro if (rtt and rtt.centro) else Point(-63.19033, -17.77743, srid=4326)

        ent01, _ = PuntoInteres.objects.update_or_create(
            codigo='CAMPUS-VICE-ENT01',
            defaults={
                'tipo_punto': tipo_entrada,
                'nombre': 'Ingreso principal Vicerrectorado',
                'edificio': vice,
                'sede': campus,
                'piso': 0,
                'accesible': True,
                'nota': 'Ingreso peatonal con rampa.',
                'publicado': True,
                'geom': pt_vice,
                'grupo': grupo5,
            },
        )
        ent01.full_clean()
        ent01.save()
        ext01, _ = PuntoInteres.objects.update_or_create(
            codigo='CAMPUS-RTT-EXT01',
            defaults={
                'tipo_punto': tipo_extintor,
                'nombre': 'Extintor pasillo Títulos',
                'edificio': rtt,
                'sede': campus,
                'piso': 0,
                'accesible': True,
                'extintor_agente': 'PQS',
                'extintor_kg': 6,
                'publicado': True,
                'geom': pt_rtt,
                'grupo': grupo5,
            },
        )
        ext01.full_clean()
        ext01.save()

        area_verde, _ = Area.objects.update_or_create(
            codigo='CAMPUS-VICE-AV01',
            defaults={
                'tipo_area': tipo_jardin,
                'nombre': 'Jardín central Vicerrectorado',
                'sede': campus,
                'material': 'cesped_natural',
                'acceso': 'publico',
                'publicado': True,
                'geom': MultiPolygon(
                    Polygon((
                        (-63.19120, -17.77755),
                        (-63.19120, -17.77772),
                        (-63.19095, -17.77772),
                        (-63.19095, -17.77755),
                        (-63.19120, -17.77755),
                    ), srid=4326),
                    srid=4326,
                ),
                'grupo': grupo5,
            },
        )
        area_verde.save()

        parqueo, _ = Area.objects.update_or_create(
            codigo='CAMPUS-RTT-PARQ01',
            defaults={
                'tipo_area': tipo_parqueo,
                'nombre': 'Parqueo administrativo RTT',
                'sede': campus,
                'material': 'pavimento',
                'capacidad': 18,
                'acceso': 'restringido',
                'publicado': True,
                'geom': MultiPolygon(
                    Polygon((
                        (-63.19022, -17.77735),
                        (-63.19022, -17.77748),
                        (-63.19005, -17.77748),
                        (-63.19005, -17.77735),
                        (-63.19022, -17.77735),
                    ), srid=4326),
                    srid=4326,
                ),
                'grupo': grupo5,
            },
        )
        parqueo.save()

        via, _ = Via.objects.update_or_create(
            codigo='CAMPUS-V001',
            defaults={
                'tipo_via': tipo_sendero,
                'nombre': 'Sendero Vicerrectorado – Registros y Títulos',
                'sede': campus,
                'superficie': 'cemento',
                'techado': False,
                'accesible': True,
                'publicado': True,
                'geom': LineString(
                    (-63.19152, -17.77779),
                    (-63.19095, -17.77760),
                    (-63.19033, -17.77744),
                    srid=4326,
                ),
                'grupo': grupo5,
            },
        )
        via.save()
