import json
from pathlib import Path

from django.contrib.gis.geos import GEOSGeometry
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.geodatos.models import Ambiente, Edificio, Grupo, Sede, TipoAmbiente, Unidad
from apps.geodatos.services import dividir_lista, normalizar_uso


MENSAJE_CAPAS_INVALIDAS = 'El archivo no tiene las capas «edificio» y «ambiente».'


def _valor(feature, nombre, defecto=None):
    valor = feature.get(nombre)
    return defecto if valor is None else valor


def _lista_alias(texto):
    if texto is None or not str(texto).strip():
        return []
    return [str(texto).strip()]


def _geometria(feature, layer):
    ogr_geom = feature.geom
    if ogr_geom is None:
        return None
    srid = layer.srs.srid if layer.srs and layer.srs.srid else 4326
    geom = GEOSGeometry(ogr_geom.wkt, srid=srid)
    if geom.srid != 4326:
        geom.transform(4326)
    return geom


class Command(BaseCommand):
    help = 'Importa edificios y ambientes desde un GeoPackage.'

    def add_arguments(self, parser):
        parser.add_argument('ruta')
        parser.add_argument('--grupo', type=int, required=True)
        parser.add_argument('--unidades', required=True)
        parser.add_argument('--publicar', action='store_true')

    def handle(self, *args, **options):
        ruta = Path(options['ruta'])
        if not ruta.is_file():
            raise CommandError(f'archivo_invalido: {MENSAJE_CAPAS_INVALIDAS}')

        from django.contrib.gis.gdal import DataSource

        try:
            origen = DataSource(str(ruta))
            capas = {capa.name.lower(): capa for capa in origen}
        except Exception as exc:
            raise CommandError(f'archivo_invalido: {MENSAJE_CAPAS_INVALIDAS}') from exc

        if not {'edificio', 'ambiente'}.issubset(capas):
            raise CommandError(f'archivo_invalido: {MENSAJE_CAPAS_INVALIDAS}')

        ruta_unidades = Path(options['unidades'])
        try:
            with ruta_unidades.open(encoding='utf-8') as archivo:
                unidades = json.load(archivo)
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f'No se pudo leer el archivo de unidades: {exc}') from exc

        with transaction.atomic():
            grupo = Grupo.objects.get(pk=options['grupo'])
            unidades_cargadas = self._importar_unidades(unidades, grupo)
            edificios_creados, edificios_actualizados = self._importar_edificios(
                capas['edificio'], grupo
            )
            ambientes_creados, ambientes_actualizados, publicados = self._importar_ambientes(
                capas['ambiente'], grupo, bool(options['publicar'])
            )

        salida = (
            f'Unidades: {unidades_cargadas} · '
            f'Edificios: {edificios_creados} creados, {edificios_actualizados} actualizados · '
            f'Ambientes: {ambientes_creados} creados, {ambientes_actualizados} actualizados · '
            f'Publicados: {publicados}'
        )
        self.stdout.write(salida)
        return salida

    def _importar_unidades(self, registros, grupo):
        pendientes = list(registros)
        importadas = 0
        while pendientes:
            disponibles = {registro['codigo'] for registro in pendientes}
            progreso = False
            for registro in pendientes[:]:
                codigo_padre = registro.get('padre')
                if codigo_padre and codigo_padre in disponibles:
                    continue
                padre = Unidad.objects.get(codigo=codigo_padre) if codigo_padre else None
                Unidad.objects.update_or_create(
                    codigo=registro['codigo'],
                    defaults={
                        'nombre': registro['nombre'],
                        'sigla': registro.get('sigla', ''),
                        'tipo': registro['tipo'],
                        'padre': padre,
                        'grupo': grupo,
                    },
                )
                pendientes.remove(registro)
                importadas += 1
                progreso = True
            if not progreso:
                raise ValueError('Las unidades contienen un padre inexistente o una relación circular.')
        return importadas

    def _importar_edificios(self, capa, grupo):
        creados = actualizados = 0
        for feature in capa:
            codigo = _valor(feature, 'codigo')
            sede_codigo = _valor(feature, 'sede')
            sede = Sede.objects.get(codigo=sede_codigo) if sede_codigo else None
            _, creado = Edificio.objects.update_or_create(
                codigo=codigo,
                defaults={
                    'nombre': _valor(feature, 'nombre', ''),
                    'alias': _lista_alias(_valor(feature, 'alias')),
                    'sede': sede,
                    'uso': normalizar_uso(_valor(feature, 'uso', '')),
                    'pisos': _valor(feature, 'pisos', 1),
                    'ascensor': bool(_valor(feature, 'ascensor', False)),
                    'descripcion': _valor(feature, 'descripcion', '') or '',
                    'geom': _geometria(feature, capa),
                    'grupo': grupo,
                },
            )
            if creado:
                creados += 1
            else:
                actualizados += 1
        return creados, actualizados

    def _importar_ambientes(self, capa, grupo, publicar):
        creados = actualizados = publicados = 0
        for feature in capa:
            codigo_edificio = _valor(feature, 'edificio')
            edificio = Edificio.objects.get(codigo=codigo_edificio) if codigo_edificio else None
            codigo_unidad = _valor(feature, 'unidad')
            unidad = Unidad.objects.get(codigo=codigo_unidad) if codigo_unidad else None
            tipo = TipoAmbiente.objects.get(codigo=_valor(feature, 'tipo'))
            _, creado = Ambiente.objects.update_or_create(
                codigo=_valor(feature, 'codigo'),
                defaults={
                    'nombre': _valor(feature, 'nombre', ''),
                    'alias': _lista_alias(_valor(feature, 'alias')),
                    'tipo_ambiente': tipo,
                    'unidad': unidad,
                    'edificio': edificio,
                    'sede': edificio.sede if edificio else None,
                    'piso': _valor(feature, 'piso', 0),
                    'referencia': _valor(feature, 'referencia', '') or '',
                    'encargado': _valor(feature, 'encargado', '') or '',
                    'telefono': _valor(feature, 'telefono', '') or '',
                    'horario': _valor(feature, 'horario', '') or '',
                    'servicios': dividir_lista(_valor(feature, 'servicios')),
                    'descripcion': _valor(feature, 'descripcion', '') or '',
                    'verificado_en': _valor(feature, 'verificado_en'),
                    'publicado': publicar,
                    'geom': _geometria(feature, capa),
                    'grupo': grupo,
                },
            )
            if creado:
                creados += 1
            else:
                actualizados += 1
            if publicar:
                publicados += 1
        return creados, actualizados, publicados
