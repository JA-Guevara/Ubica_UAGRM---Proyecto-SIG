"""Servicios de importación multi-formato, validación geométrica, historial y exportación."""
import csv
import gc
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from django.contrib.gis.gdal import CoordTransform, DataSource, SpatialReference
from django.contrib.gis.geos import GEOSGeometry, Point, WKBWriter
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Capa, Entidad, HistorialCambio, validar_y_convertir_atributos


EXTENSIONES_RASTER = {
    '.tif', '.tiff', '.png', '.jpg', '.jpeg', '.webp',
    '.gif', '.bmp', '.img', '.ecw', '.jp2', '.asc', '.dem', '.grd',
}

COLUMNAS_LAT = ('lat', 'latitud', 'latitude', 'y')
COLUMNAS_LON = ('lon', 'lng', 'longitud', 'longitude', 'x')

PALETA_CATEGORIAS = [
    '#1F6FEB', '#8250DF', '#CF222E', '#2DA44E',
    '#BC4C00', '#DB2777', '#78213F', '#0969DA',
]


def registrar_cambio(capa_codigo, entidad_ref, accion, usuario=None, anteriores=None, nuevos=None):
    """Registra una entrada de auditoría en HistorialCambio (RF-16 / RNF-09)."""
    nombre_usuario = (
        usuario.get_username()
        if usuario is not None and getattr(usuario, 'is_authenticated', False)
        else 'sistema'
    )
    return HistorialCambio.objects.create(
        capa_codigo=str(capa_codigo)[:80],
        entidad_ref=str(entidad_ref)[:80],
        accion=accion,
        usuario=usuario if getattr(usuario, 'is_authenticated', False) else None,
        usuario_nombre=nombre_usuario,
        valores_anteriores=anteriores or {},
        valores_nuevos=nuevos or {},
    )


def codigo_limpio(texto, prefijo='CAPA'):
    """Genera un código válido ^[A-Z0-9-]+$ a partir de un nombre."""
    limpio = re.sub(r'[^A-Z0-9]+', '-', str(texto or '').upper()).strip('-')
    return (limpio or prefijo)[:55]


def _familia_geometria(geom_type):
    if geom_type in ('Point', 'MultiPoint'):
        return 'Point'
    if geom_type in ('LineString', 'MultiLineString'):
        return 'LineString'
    if geom_type in ('Polygon', 'MultiPolygon'):
        return 'Polygon'
    raise ValidationError(f'Tipo de geometría no soportado: {geom_type}.')


def _forzar_2d_y_wgs84(ogr_geom, srs_origen=None):
    """Convierte OGRGeometry a 2D WGS84 (EPSG:4326) en GEOSGeometry."""
    if ogr_geom is None:
        return None
    clon = ogr_geom.clone()
    srs = srs_origen or clon.srs
    if srs is not None:
        destino = SpatialReference(4326)
        if srs.srid != 4326:
            clon.transform(CoordTransform(srs, destino))
    geom = GEOSGeometry(clon.wkt, srid=4326)
    if geom.hasz:
        writer = WKBWriter()
        writer.outdim = 2
        geom = GEOSGeometry(writer.write(geom), srid=4326)
    if not geom.valid:
        geom = geom.buffer(0)
    return geom


def _inferir_tipo_desde_valores(valores):
    no_vacios = [v for v in valores if v not in (None, '')]
    if not no_vacios:
        return 'texto'
    if all(str(v).strip().lower() in ('true', 'false', '0', '1', 'si', 'sí', 'no') for v in no_vacios):
        return 'booleano'
    try:
        for v in no_vacios:
            int(str(v).strip())
        return 'entero'
    except ValueError:
        pass
    try:
        for v in no_vacios:
            float(str(v).strip().replace(',', '.'))
        return 'decimal'
    except ValueError:
        pass
    return 'texto'


def _tipo_desde_ogr(field_type):
    nombre = getattr(field_type, '__name__', str(field_type))
    if 'Int' in nombre:
        return 'entero'
    if 'Real' in nombre or 'Float' in nombre:
        return 'decimal'
    if 'Date' in nombre:
        return 'fecha'
    return 'texto'


def _extraer_archivo_de_zip(ruta_zip, destino_dir):
    with zipfile.ZipFile(ruta_zip) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            nombre_seguro = os.path.basename(info.filename)
            if not nombre_seguro:
                continue
            destino = Path(destino_dir) / info.filename
            destino.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, destino.open('wb') as dst:
                shutil.copyfileobj(src, dst)
    candidatos = []
    for ext in ('.shp', '.gpkg', '.geojson', '.json', '.kml'):
        candidatos.extend(Path(destino_dir).rglob(f'*{ext}'))
    if not candidatos:
        raise ValidationError('El archivo .zip no contiene un Shapefile (.shp), GeoPackage, GeoJSON ni KML válido.')
    return candidatos[0]


def _leer_csv_como_registros(contenido_bytes, srid_origen=4326):
    texto = contenido_bytes.decode('utf-8-sig', errors='replace')
    lector = csv.DictReader(io.StringIO(texto))
    if not lector.fieldnames:
        raise ValidationError('El CSV no tiene encabezados.')
    mapa_cols = {c.strip().lower(): c for c in lector.fieldnames}
    col_lat = next((mapa_cols[k] for k in COLUMNAS_LAT if k in mapa_cols), None)
    col_lon = next((mapa_cols[k] for k in COLUMNAS_LON if k in mapa_cols), None)
    if not col_lat or not col_lon:
        raise ValidationError('El CSV debe incluir columnas de latitud (lat/latitud) y longitud (lon/longitud).')

    filas = list(lector)
    atributos_cols = [c for c in lector.fieldnames if c not in (col_lat, col_lon)]
    campos = []
    for col in atributos_cols:
        nombre = re.sub(r'[^a-zA-Z0-9_]+', '_', col.strip()).strip('_') or 'campo'
        campos.append({
            'nombre': nombre,
            'etiqueta': col.strip(),
            'tipo': _inferir_tipo_desde_valores([f.get(col) for f in filas]),
            'obligatorio': False,
            'dominio': [],
        })

    registros = []
    transform = None
    if int(srid_origen) != 4326:
        transform = CoordTransform(SpatialReference(int(srid_origen)), SpatialReference(4326))

    for fila in filas:
        if fila.get(col_lat) in (None, '') or fila.get(col_lon) in (None, ''):
            continue
        lat = float(str(fila[col_lat]).replace(',', '.'))
        lon = float(str(fila[col_lon]).replace(',', '.'))
        pt = Point(lon, lat, srid=int(srid_origen))
        if transform is not None:
            pt.transform(transform)
        attrs = {
            campos[i]['nombre']: fila.get(atributos_cols[i])
            for i in range(len(atributos_cols))
        }
        registros.append((pt, attrs))

    return 'Point', campos, registros


def _leer_vector_ogr(ruta_vector, nombre_capa=None):
    origen = DataSource(str(ruta_vector))
    if len(origen) == 0:
        raise ValidationError('El archivo no contiene capas vectoriales.')
    capa = None
    if nombre_capa:
        for item in origen:
            if item.name.lower() == nombre_capa.lower():
                capa = item
                break
    if capa is None:
        capa = origen[0]

    campos = []
    nombres_campo = list(capa.fields)
    tipos_campo = list(capa.field_types)
    for nombre, ftype in zip(nombres_campo, tipos_campo):
        limpio = re.sub(r'[^a-zA-Z0-9_]+', '_', str(nombre).strip()).strip('_') or 'campo'
        campos.append({
            'nombre': limpio,
            'etiqueta': str(nombre).strip(),
            'tipo': _tipo_desde_ogr(ftype),
            'obligatorio': False,
            'dominio': [],
        })

    registros = []
    familia = None
    for feat in capa:
        geom = _forzar_2d_y_wgs84(feat.geom, capa.srs)
        if geom is None or geom.empty:
            continue
        fam_actual = _familia_geometria(geom.geom_type)
        if familia is None:
            familia = fam_actual
        elif fam_actual != familia:
            continue
        attrs = {}
        for i, orig in enumerate(nombres_campo):
            val = feat.get(orig)
            if hasattr(val, 'isoformat'):
                val = val.isoformat()
            attrs[campos[i]['nombre']] = val
        registros.append((geom, attrs))

    feat = None
    capa = None
    origen = None
    gc.collect()
    if familia is None:
        raise ValidationError('No se encontraron geometrías válidas en el archivo.')
    return familia, campos, registros


@transaction.atomic
def importar_archivo_capa(
    archivo,
    nombre=None,
    codigo=None,
    usuario=None,
    grupo=None,
    srid_csv=4326,
    capa_origen=None,
):
    """Importa GeoPackage, GeoJSON, Shapefile .zip, KML/KMZ o CSV a una nueva Capa en WGS84 (RF-02)."""
    nombre_archivo = getattr(archivo, 'name', None) or str(archivo)
    ext = Path(nombre_archivo).suffix.lower()
    if ext in EXTENSIONES_RASTER:
        raise ValidationError(
            'Solo se admiten datos vectoriales (GPKG, GeoJSON, Shapefile .zip, KML/KMZ o CSV); '
            'los archivos ráster no están permitidos (RNF-02).'
        )
    if ext not in ('.gpkg', '.geojson', '.json', '.zip', '.kml', '.kmz', '.csv'):
        raise ValidationError(
            f'Formato no soportado ({ext or "sin extensión"}). Usa GPKG, GeoJSON, Shapefile .zip, KML/KMZ o CSV.'
        )

    if hasattr(archivo, 'read'):
        contenido = archivo.read()
        if hasattr(archivo, 'seek'):
            archivo.seek(0)
    else:
        contenido = Path(archivo).read_bytes()

    if ext == '.csv':
        familia, campos, registros = _leer_csv_como_registros(contenido, srid_origen=srid_csv)
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            ruta_tmp = Path(tmpdir) / Path(nombre_archivo).name
            ruta_tmp.write_bytes(contenido)
            if ext in ('.zip', '.kmz'):
                ruta_vector = _extraer_archivo_de_zip(ruta_tmp, tmpdir)
            else:
                ruta_vector = ruta_tmp
            familia, campos, registros = _leer_vector_ogr(ruta_vector, nombre_capa=capa_origen)

    nombre_final = (nombre or Path(nombre_archivo).stem).strip()[:180] or 'Capa importada'
    base_codigo = codigo_limpio(codigo or nombre_final, prefijo='CAPA')
    codigo_final = base_codigo
    indice = 1
    while Capa.objects.filter(codigo=codigo_final).exists():
        suf = f'-{indice}'
        codigo_final = f'{base_codigo[:60 - len(suf)]}{suf}'
        indice += 1

    capa = Capa(
        codigo=codigo_final,
        nombre=nombre_final,
        descripcion=f'Importada desde {Path(nombre_archivo).name} (WGS84 / EPSG:4326).',
        tipo_geometria=familia,
        campos=campos,
        simbologia={
            'modo': 'unico',
            'color': PALETA_CATEGORIAS[Capa.objects.count() % len(PALETA_CATEGORIAS)],
            'campo': '',
            'colores': {},
            'campo_etiqueta': campos[0]['nombre'] if campos else '',
        },
        orden=100 + Capa.objects.count() * 10,
        grupo=grupo,
        creado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )
    capa.full_clean()
    capa.save()

    entidades_creadas = 0
    for geom, attrs in registros:
        limpios = validar_y_convertir_atributos(capa.campos, attrs)
        entidad = Entidad(
            capa=capa,
            geom=geom,
            atributos=limpios,
            grupo=grupo,
            creado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        )
        entidad.full_clean()
        entidad.save()
        entidades_creadas += 1

    registrar_cambio(
        capa.codigo,
        capa.codigo,
        'importar',
        usuario=usuario,
        nuevos={'archivo': Path(nombre_archivo).name, 'entidades': entidades_creadas, 'tipo_geometria': familia},
    )
    return capa, entidades_creadas


def exportar_geojson_bytes(capa_info, features):
    """Exporta FeatureCollection GeoJSON en UTF-8 (RF-07)."""
    coleccion = {
        'type': 'FeatureCollection',
        'name': capa_info['codigo'],
        'total': len(features),
        'features': features,
    }
    return json.dumps(coleccion, ensure_ascii=False, indent=2).encode('utf-8')


def exportar_csv_bytes(capa_info, features):
    """Exporta tabla de atributos y coordenadas a CSV UTF-8 con BOM (RF-07)."""
    campos_esquema = [c['nombre'] for c in capa_info.get('campos', [])]
    extra_cols = ['id', 'lat', 'lon', 'area_m2', 'longitud_m']
    encabezados = ['id'] + campos_esquema + ['lat', 'lon', 'area_m2', 'longitud_m']

    salida = io.StringIO()
    escritor = csv.DictWriter(salida, fieldnames=encabezados, extrasaction='ignore')
    escritor.writeheader()
    for feat in features:
        props = feat.get('properties', {})
        fila = {'id': feat.get('id')}
        for col in campos_esquema + extra_cols[1:]:
            val = props.get(col)
            if isinstance(val, list):
                val = '; '.join(str(x) for x in val)
            fila[col] = '' if val is None else val
        escritor.writerow(fila)
    return ('\ufeff' + salida.getvalue()).encode('utf-8')


def _ejecutable_ogr2ogr():
    candidato = Path(r'C:\OSGeo4W\bin\ogr2ogr.exe')
    if candidato.is_file():
        return str(candidato)
    return shutil.which('ogr2ogr')


def exportar_shapefile_zip_bytes(capa_info, features):
    """Exporta la capa o selección a Shapefile (.shp/.shx/.dbf/.prj/.cpg) en un ZIP (RF-07)."""
    ogr2ogr = _ejecutable_ogr2ogr()
    if not ogr2ogr:
        raise ValidationError('No se encontró ogr2ogr para generar Shapefile.')

    nombre_base = re.sub(r'[^A-Za-z0-9_]+', '_', capa_info['codigo']).strip('_') or 'capa'
    nombre_base = nombre_base[:24]

    features_export = list(features)
    vacio = not features_export
    if vacio:
        # ogr2ogr necesita al menos una geometría prototipo para escribir esquema .shp; luego se entrega vacío si no hubo filas
        geom_demo = {
            'Point': {'type': 'Point', 'coordinates': [-63.19, -17.78]},
            'LineString': {'type': 'LineString', 'coordinates': [[-63.19, -17.78], [-63.191, -17.781]]},
            'Polygon': {'type': 'Polygon', 'coordinates': [[[-63.19, -17.78], [-63.191, -17.78], [-63.191, -17.781], [-63.19, -17.78]]]},
        }[capa_info['tipo_geometria']]
        features_export = [{'type': 'Feature', 'id': 0, 'geometry': geom_demo, 'properties': {}}]

    # Aplanar listas/dicts en properties para compatibilidad DBF
    planas = []
    for feat in features_export:
        props = {}
        for k, v in (feat.get('properties') or {}).items():
            if isinstance(v, (list, tuple)):
                props[k] = '; '.join(str(x) for x in v)
            elif isinstance(v, dict):
                props[k] = json.dumps(v, ensure_ascii=False)
            else:
                props[k] = v
        if feat.get('geometry'):
            planas.append({'type': 'Feature', 'id': feat.get('id'), 'geometry': feat['geometry'], 'properties': props})

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        in_geojson = tmp / f'{nombre_base}.geojson'
        shp_dir = tmp / 'shp'
        shp_dir.mkdir()
        in_geojson.write_text(
            json.dumps({'type': 'FeatureCollection', 'features': planas}, ensure_ascii=False),
            encoding='utf-8',
        )
        out_shp = shp_dir / f'{nombre_base}.shp'
        cmd = [
            ogr2ogr,
            '-f', 'ESRI Shapefile',
            '-t_srs', 'EPSG:4326',
            '-lco', 'ENCODING=UTF-8',
            '-mapFieldType', 'Time=String,DateTime=String',
        ]
        if vacio:
            cmd.extend(['-where', '1=0'])
        cmd.extend([str(out_shp), str(in_geojson)])
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            raise ValidationError(f'Error al exportar Shapefile: {res.stderr.strip()}')

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for archivo in sorted(shp_dir.iterdir()):
                if archivo.is_file():
                    zf.write(archivo, arcname=archivo.name)
        return buf.getvalue()
