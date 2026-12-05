"""Geoprocesamiento vectorial PostGIS, estadísticas cartográficas, transformación EPSG y auditoría topológica."""
import json

from django.contrib.gis.geos import GEOSGeometry
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from apps.geodatos.models import Ambiente, Area, Edificio, Grupo, Via
from apps.geodatos.services import area_m2, longitud_m

from .consultas import (
    _es_editor_o_admin,
    _exigir_permiso_edicion,
    _fuente_sql_postgis,
    _grupo_usuario,
    obtener_capa_meta,
    obtener_features,
)
from .models import Capa, Entidad, validar_esquema_campos, validar_y_convertir_atributos
from .services import PALETA_CATEGORIAS, codigo_limpio, registrar_cambio


def _crear_capa_resultado(
    nombre,
    tipo_geometria,
    campos,
    features,
    usuario=None,
    simbologia=None,
    descripcion='',
    publicada=False,
    origen_geoproceso='',
):
    """Persiste un FeatureCollection producto de geoprocesamiento como una Capa en PostGIS."""
    _exigir_permiso_edicion(usuario, requiere_admin=False)
    nombre_limpio = str(nombre or '').strip()[:180]
    if not nombre_limpio:
        raise ValidationError('Debes indicar un nombre para guardar la capa resultado.')

    base_cod = codigo_limpio(nombre_limpio, prefijo='GEO')
    cod = base_cod
    n = 1
    while Capa.objects.filter(codigo=cod).exists():
        suf = f'-{n}'
        cod = f'{base_cod[:60 - len(suf)]}{suf}'
        n += 1

    grupo = _grupo_usuario(usuario) or Grupo.objects.order_by('id').first()
    sim = simbologia or {
        'modo': 'unico',
        'color': PALETA_CATEGORIAS[Capa.objects.count() % len(PALETA_CATEGORIAS)],
        'campo': '',
        'colores': {},
        'campo_etiqueta': campos[0]['nombre'] if campos else '',
    }
    capa = Capa(
        codigo=cod,
        nombre=nombre_limpio,
        descripcion=descripcion or f'Capa generada por geoproceso SIG ({origen_geoproceso}).',
        tipo_geometria=tipo_geometria,
        campos=validar_esquema_campos(campos),
        simbologia=sim,
        orden=100 + Capa.objects.count() * 10,
        visible=True,
        publicada=bool(publicada),
        grupo=grupo,
        creado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )
    capa.full_clean()
    capa.save()

    entidades_creadas = 0
    for feat in features:
        geom_raw = feat.get('geometry')
        if not geom_raw:
            continue
        geom = GEOSGeometry(json.dumps(geom_raw), srid=4326)
        if not geom.valid:
            geom = geom.buffer(0)
        if geom.empty:
            continue
        limpios = validar_y_convertir_atributos(capa.campos, feat.get('properties') or {})
        ent = Entidad(
            capa=capa,
            geom=geom,
            atributos=limpios,
            grupo=grupo,
            creado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        )
        ent.full_clean()
        ent.save()
        entidades_creadas += 1

    registrar_cambio(
        f'cap:{capa.codigo}',
        capa.codigo,
        'crear',
        usuario=usuario,
        nuevos={'geoproceso': origen_geoproceso, 'entidades': entidades_creadas},
    )
    return obtener_capa_meta(f'cap:{capa.codigo}', usuario=usuario)


def _where_con_ids(where_base, id_col, alias, ids):
    if ids:
        limpios = [int(x) for x in ids if str(x).isdigit()]
        if not limpios:
            raise ValidationError('La lista de entidades seleccionadas no contiene IDs válidos.')
        return f'({where_base}) AND {alias}.{id_col} = ANY(%s)', [limpios]
    return where_base, []


def geoproceso_buffer(capa_key, radio_m, ids=None, disolver=False, guardar_como=None, publicada=False, usuario=None):
    """Genera áreas de influencia geodésicas (ST_Buffer sobre geography) en PostGIS."""
    try:
        radio = float(radio_m)
    except (TypeError, ValueError) as exc:
        raise ValidationError('El radio del buffer debe ser numérico.') from exc
    if radio < 1 or radio > 5000:
        raise ValidationError('El radio del buffer debe estar entre 1 m y 5000 m.')

    meta = obtener_capa_meta(capa_key, usuario=usuario)
    tabla, geom_col, id_col, where_sql, params = _fuente_sql_postgis(capa_key, alias='a', usuario=usuario)
    where_final, extra_params = _where_con_ids(where_sql, id_col, 'a', ids)

    mapa_props = {f['id']: f['properties'] for f in obtener_features(capa_key, ids=ids, usuario=usuario)}
    features = []

    with connection.cursor() as cursor:
        if disolver:
            sql = f"""
                WITH buf AS (
                    SELECT ST_UnaryUnion(ST_Collect(ST_Buffer(a.{geom_col}::geography, %s)::geometry)) AS g,
                           COUNT(*) AS total_origen
                    FROM {tabla} a
                    WHERE ({where_final}) AND a.{geom_col} IS NOT NULL
                )
                SELECT ST_AsGeoJSON(g)::json,
                       ROUND(ST_Area(g::geography)::numeric, 2)::float AS area_m2,
                       total_origen
                FROM buf
                WHERE g IS NOT NULL AND NOT ST_IsEmpty(g)
            """
            cursor.execute(sql, [radio] + params + extra_params)
            row = cursor.fetchone()
            if row:
                geom_json, a_m2, tot_orig = row
                features.append({
                    'type': 'Feature',
                    'id': 1,
                    'geometry': geom_json,
                    'properties': {
                        'codigo': f'BUF-{int(round(radio))}M',
                        'nombre': f'Buffer disuelto {int(round(radio))} m ({meta["nombre"]})',
                        'capa_origen': meta['nombre'],
                        'radio_m': round(radio, 2),
                        'entidades_incluidas': int(tot_orig or 0),
                        'area_m2': float(a_m2 or 0),
                    },
                })
        else:
            sql = f"""
                SELECT a.{id_col},
                       ST_AsGeoJSON(buf_g)::json,
                       ROUND(ST_Area(buf_g::geography)::numeric, 2)::float AS area_m2
                FROM {tabla} a,
                     LATERAL (SELECT ST_Buffer(a.{geom_col}::geography, %s)::geometry AS buf_g) b
                WHERE ({where_final}) AND a.{geom_col} IS NOT NULL
                ORDER BY a.{id_col}
            """
            cursor.execute(sql, [radio] + params + extra_params)
            for fid, geom_json, a_m2 in cursor.fetchall():
                orig = mapa_props.get(fid, {})
                features.append({
                    'type': 'Feature',
                    'id': fid,
                    'geometry': geom_json,
                    'properties': {
                        'codigo': orig.get('codigo') or f'BUF-{fid}',
                        'nombre': f"{orig.get('nombre') or orig.get('codigo') or ('Entidad #' + str(fid))} ({int(round(radio))} m)",
                        'capa_origen': meta['nombre'],
                        'radio_m': round(radio, 2),
                        'entidades_incluidas': 1,
                        'area_m2': float(a_m2 or 0),
                    },
                })

    if not features:
        raise ValidationError('No hay geometrías válidas en la selección para generar el buffer.')

    campos = [
        {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'capa_origen', 'etiqueta': 'Capa origen', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'radio_m', 'etiqueta': 'Radio (m)', 'tipo': 'decimal', 'obligatorio': False, 'dominio': []},
        {'nombre': 'entidades_incluidas', 'etiqueta': 'Entidades', 'tipo': 'entero', 'obligatorio': False, 'dominio': []},
    ]
    capa_guardada = None
    if guardar_como:
        capa_guardada = _crear_capa_resultado(
            guardar_como,
            'Polygon',
            campos,
            features,
            usuario=usuario,
            publicada=publicada,
            origen_geoproceso=f'buffer_{int(round(radio))}m',
        )

    return {
        'type': 'FeatureCollection',
        'geoproceso': 'buffer',
        'radio_m': round(radio, 2),
        'disuelto': bool(disolver),
        'total': len(features),
        'features': features,
        'capa_guardada': capa_guardada,
    }


def geoproceso_union_espacial(
    poligonos_key,
    objetivo_key,
    ids_poligonos=None,
    guardar_como=None,
    publicada=False,
    usuario=None,
):
    """Unión espacial / Estadística Zonal en PostGIS: cuenta y resume entidades contenidas por polígono."""
    meta_pol = obtener_capa_meta(poligonos_key, usuario=usuario)
    meta_obj = obtener_capa_meta(objetivo_key, usuario=usuario)
    if meta_pol['tipo_geometria'] != 'Polygon':
        raise ValidationError('La capa de zonas debe tener geometría de tipo Polígono.')

    t_pol, g_pol, id_pol, w_pol, p_pol = _fuente_sql_postgis(poligonos_key, alias='p', usuario=usuario)
    t_obj, g_obj, id_obj, w_obj, p_obj = _fuente_sql_postgis(objetivo_key, alias='t', usuario=usuario)
    w_pol_f, extra_pol = _where_con_ids(w_pol, id_pol, 'p', ids_poligonos)

    props_pol = {f['id']: f['properties'] for f in obtener_features(poligonos_key, ids=ids_poligonos, usuario=usuario)}
    props_obj = {f['id']: f['properties'] for f in obtener_features(objetivo_key, usuario=usuario)}

    sql = f"""
        SELECT p.{id_pol},
               ST_AsGeoJSON(p.{g_pol})::json,
               ROUND(ST_Area(p.{g_pol}::geography)::numeric, 2)::float AS area_m2,
               ARRAY_AGG(t.{id_obj}) FILTER (WHERE t.{id_obj} IS NOT NULL) AS ids_cruzados
        FROM {t_pol} p
        LEFT JOIN {t_obj} t
               ON ({w_obj}) AND t.{g_obj} IS NOT NULL AND ST_Intersects(p.{g_pol}, t.{g_obj})
        WHERE ({w_pol_f}) AND p.{g_pol} IS NOT NULL
        GROUP BY p.{id_pol}, p.{g_pol}
        ORDER BY p.{id_pol}
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, p_obj + p_pol + extra_pol)
        filas = cursor.fetchall()

    features = []
    resumen_tabla = []
    total_asignadas = 0
    for fid, geom_json, a_m2, ids_cruzados in filas:
        ids_limpios = [int(x) for x in (ids_cruzados or []) if x is not None]
        nombres_obj = [
            str(props_obj[oid].get('nombre') or props_obj[oid].get('codigo') or f'#{oid}')
            for oid in ids_limpios
            if oid in props_obj
        ]
        conteo = len(ids_limpios)
        total_asignadas += conteo
        area_val = float(a_m2 or 0)
        densidad = round((conteo * 1000.0 / area_val), 3) if area_val > 0 else 0.0
        p_orig = props_pol.get(fid, {})
        cod_val = str(p_orig.get('codigo') or f'Z-{fid}')
        nom_val = str(p_orig.get('nombre') or cod_val)
        detalle = ', '.join(nombres_obj[:12]) + (f' (+{len(nombres_obj) - 12})' if len(nombres_obj) > 12 else '')
        feat_props = {
            'codigo': cod_val,
            'nombre': nom_val,
            'conteo': conteo,
            'area_m2': area_val,
            'densidad_1000m2': densidad,
            'detalle': detalle or '—',
        }
        features.append({
            'type': 'Feature',
            'id': fid,
            'geometry': geom_json,
            'properties': feat_props,
        })
        resumen_tabla.append({'id': fid, **feat_props})

    resumen_tabla.sort(key=lambda r: (-r['conteo'], r['nombre']))
    campos = [
        {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'nombre', 'etiqueta': 'Zona / Polígono', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'conteo', 'etiqueta': f'Conteo ({meta_obj["nombre"]})', 'tipo': 'entero', 'obligatorio': False, 'dominio': []},
        {'nombre': 'densidad_1000m2', 'etiqueta': 'Densidad / 1000 m²', 'tipo': 'decimal', 'obligatorio': False, 'dominio': []},
        {'nombre': 'detalle', 'etiqueta': 'Entidades incluidas', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
    ]

    capa_guardada = None
    if guardar_como and features:
        capa_guardada = _crear_capa_resultado(
            guardar_como,
            'Polygon',
            campos,
            features,
            usuario=usuario,
            publicada=publicada,
            origen_geoproceso=f'spatial_join_{meta_pol["codigo"]}_{meta_obj["codigo"]}',
        )

    return {
        'type': 'FeatureCollection',
        'geoproceso': 'union_espacial',
        'poligonos': meta_pol['nombre'],
        'objetivo': meta_obj['nombre'],
        'total_zonas': len(features),
        'total_coincidencias': total_asignadas,
        'tabla': resumen_tabla,
        'features': features,
        'capa_guardada': capa_guardada,
    }


def geoproceso_interseccion(
    entrada_key,
    mascara_key,
    modo='interseccion',
    ids_entrada=None,
    ids_mascara=None,
    guardar_como=None,
    publicada=False,
    usuario=None,
):
    """Ejecuta ST_Intersection, Clip (recorte contra unión de máscara) o ST_Difference en PostGIS."""
    if modo not in ('interseccion', 'recortar', 'diferencia'):
        raise ValidationError('Modo inválido. Usa interseccion, recortar o diferencia.')

    meta_in = obtener_capa_meta(entrada_key, usuario=usuario)
    meta_msk = obtener_capa_meta(mascara_key, usuario=usuario)
    if meta_msk['tipo_geometria'] != 'Polygon':
        raise ValidationError('La capa máscara / superposición debe ser de tipo Polígono.')

    dim_extract = {'Point': 1, 'LineString': 2, 'Polygon': 3}[meta_in['tipo_geometria']]

    t_in, g_in, id_in, w_in, p_in = _fuente_sql_postgis(entrada_key, alias='a', usuario=usuario)
    t_mk, g_mk, id_mk, w_mk, p_mk = _fuente_sql_postgis(mascara_key, alias='b', usuario=usuario)
    w_in_f, extra_in = _where_con_ids(w_in, id_in, 'a', ids_entrada)
    w_mk_f, extra_mk = _where_con_ids(w_mk, id_mk, 'b', ids_mascara)

    props_in = {f['id']: f['properties'] for f in obtener_features(entrada_key, ids=ids_entrada, usuario=usuario)}

    with connection.cursor() as cursor:
        if modo == 'interseccion':
            sql = f"""
                SELECT a.{id_in},
                       b.{id_mk},
                       ST_AsGeoJSON(geom_res)::json,
                       ROUND(ST_Area(geom_res::geography)::numeric, 2)::float,
                       ROUND(ST_Length(geom_res::geography)::numeric, 2)::float
                FROM {t_in} a
                JOIN {t_mk} b ON ({w_mk_f}) AND b.{g_mk} IS NOT NULL AND ST_Intersects(a.{g_in}, b.{g_mk}),
                LATERAL (SELECT ST_CollectionExtract(ST_MakeValid(ST_Intersection(a.{g_in}, b.{g_mk})), %s) AS geom_res) r
                WHERE ({w_in_f}) AND a.{g_in} IS NOT NULL
                  AND geom_res IS NOT NULL AND NOT ST_IsEmpty(geom_res)
                ORDER BY a.{id_in}, b.{id_mk}
            """
            cursor.execute(sql, p_mk + extra_mk + [dim_extract] + p_in + extra_in)
        elif modo == 'recortar':
            sql = f"""
                WITH mask AS (
                    SELECT ST_UnaryUnion(ST_Collect(b.{g_mk})) AS gm
                    FROM {t_mk} b
                    WHERE ({w_mk_f}) AND b.{g_mk} IS NOT NULL
                )
                SELECT a.{id_in},
                       0,
                       ST_AsGeoJSON(geom_res)::json,
                       ROUND(ST_Area(geom_res::geography)::numeric, 2)::float,
                       ROUND(ST_Length(geom_res::geography)::numeric, 2)::float
                FROM {t_in} a, mask m,
                LATERAL (SELECT ST_CollectionExtract(ST_MakeValid(ST_Intersection(a.{g_in}, m.gm)), %s) AS geom_res) r
                WHERE ({w_in_f}) AND a.{g_in} IS NOT NULL AND m.gm IS NOT NULL
                  AND ST_Intersects(a.{g_in}, m.gm)
                  AND geom_res IS NOT NULL AND NOT ST_IsEmpty(geom_res)
                ORDER BY a.{id_in}
            """
            cursor.execute(sql, p_mk + extra_mk + [dim_extract] + p_in + extra_in)
        else:
            sql = f"""
                WITH mask AS (
                    SELECT ST_UnaryUnion(ST_Collect(b.{g_mk})) AS gm
                    FROM {t_mk} b
                    WHERE ({w_mk_f}) AND b.{g_mk} IS NOT NULL
                )
                SELECT a.{id_in},
                       0,
                       ST_AsGeoJSON(geom_res)::json,
                       ROUND(ST_Area(geom_res::geography)::numeric, 2)::float,
                       ROUND(ST_Length(geom_res::geography)::numeric, 2)::float
                FROM {t_in} a, mask m,
                LATERAL (
                    SELECT CASE
                        WHEN m.gm IS NULL THEN a.{g_in}
                        ELSE ST_CollectionExtract(ST_MakeValid(ST_Difference(a.{g_in}, m.gm)), %s)
                    END AS geom_res
                ) r
                WHERE ({w_in_f}) AND a.{g_in} IS NOT NULL
                  AND geom_res IS NOT NULL AND NOT ST_IsEmpty(geom_res)
                ORDER BY a.{id_in}
            """
            cursor.execute(sql, p_mk + extra_mk + [dim_extract] + p_in + extra_in)
        rows = cursor.fetchall()

    features = []
    for idx, (fid, mk_id, geom_json, a_m2, l_m) in enumerate(rows, start=1):
        orig = dict(props_in.get(fid, {}))
        orig.update({
            'origen_id': fid,
            'mascara_id': mk_id or None,
            'operacion': modo,
            'area_m2': float(a_m2 or 0) if meta_in['tipo_geometria'] == 'Polygon' else None,
            'longitud_m': float(l_m or 0) if meta_in['tipo_geometria'] == 'LineString' else None,
        })
        if 'codigo' not in orig:
            orig['codigo'] = f'INT-{idx}'
        if 'nombre' not in orig:
            orig['nombre'] = f'{meta_in["nombre"]} #{fid}'
        features.append({
            'type': 'Feature',
            'id': idx,
            'geometry': geom_json,
            'properties': orig,
        })

    if not features:
        raise ValidationError('La operación espacial no produjo entidades resultantes (sin superposición).')

    campos = [
        {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'operacion', 'etiqueta': 'Operación', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
    ]
    capa_guardada = None
    if guardar_como:
        capa_guardada = _crear_capa_resultado(
            guardar_como,
            meta_in['tipo_geometria'],
            campos,
            features,
            usuario=usuario,
            publicada=publicada,
            origen_geoproceso=f'{modo}_{meta_in["codigo"]}_{meta_msk["codigo"]}',
        )

    return {
        'type': 'FeatureCollection',
        'geoproceso': modo,
        'total': len(features),
        'features': features,
        'capa_guardada': capa_guardada,
    }


def geoproceso_centroides(capa_key, ids=None, guardar_como=None, publicada=False, usuario=None):
    """Extrae puntos interiores garantizados (ST_PointOnSurface) de polígonos o líneas."""
    meta = obtener_capa_meta(capa_key, usuario=usuario)
    tabla, geom_col, id_col, where_sql, params = _fuente_sql_postgis(capa_key, alias='a', usuario=usuario)
    where_f, extra_p = _where_con_ids(where_sql, id_col, 'a', ids)
    props_map = {f['id']: f['properties'] for f in obtener_features(capa_key, ids=ids, usuario=usuario)}

    sql = f"""
        SELECT a.{id_col},
               ST_AsGeoJSON(ST_PointOnSurface(a.{geom_col}))::json,
               ROUND(ST_X(ST_PointOnSurface(a.{geom_col}))::numeric, 6)::float,
               ROUND(ST_Y(ST_PointOnSurface(a.{geom_col}))::numeric, 6)::float,
               ROUND(ST_Area(a.{geom_col}::geography)::numeric, 2)::float,
               ROUND(ST_Length(a.{geom_col}::geography)::numeric, 2)::float
        FROM {tabla} a
        WHERE ({where_f}) AND a.{geom_col} IS NOT NULL
        ORDER BY a.{id_col}
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, params + extra_p)
        rows = cursor.fetchall()

    features = []
    for fid, geom_json, lon, lat, a_m2, l_m in rows:
        orig = props_map.get(fid, {})
        features.append({
            'type': 'Feature',
            'id': fid,
            'geometry': geom_json,
            'properties': {
                'codigo': str(orig.get('codigo') or f'CTR-{fid}'),
                'nombre': str(orig.get('nombre') or orig.get('codigo') or f'Centroide #{fid}'),
                'capa_origen': meta['nombre'],
                'lat': lat,
                'lon': lon,
                'area_origen_m2': float(a_m2 or 0),
                'longitud_origen_m': float(l_m or 0),
            },
        })

    if not features:
        raise ValidationError('No existen geometrías para calcular centroides.')

    campos = [
        {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'capa_origen', 'etiqueta': 'Capa origen', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'area_origen_m2', 'etiqueta': 'Área origen (m²)', 'tipo': 'decimal', 'obligatorio': False, 'dominio': []},
    ]
    capa_guardada = None
    if guardar_como:
        capa_guardada = _crear_capa_resultado(
            guardar_como,
            'Point',
            campos,
            features,
            usuario=usuario,
            publicada=publicada,
            origen_geoproceso=f'centroides_{meta["codigo"]}',
        )

    return {
        'type': 'FeatureCollection',
        'geoproceso': 'centroides',
        'total': len(features),
        'features': features,
        'capa_guardada': capa_guardada,
    }


def _recorrer_coords(coords, acumulado):
    if not coords:
        return
    if isinstance(coords[0], (int, float)):
        acumulado.append((float(coords[0]), float(coords[1])))
    else:
        for sub in coords:
            _recorrer_coords(sub, acumulado)


def estadisticas_capa(capa_key, usuario=None):
    """Calcula estadísticas espaciales y descriptivas reales de una capa SIG."""
    meta = obtener_capa_meta(capa_key, usuario=usuario)
    features = obtener_features(capa_key, usuario=usuario)

    puntos = []
    areas = []
    longitudes = []
    pisos = []
    desglose_campo = None
    candidatos = ['categoria', 'uso', 'tipo', 'sede', 'publicado']
    campos_presentes = {c['nombre'] for c in meta.get('campos', [])}
    sim = meta.get('simbologia') or {}
    if sim.get('campo') and sim['campo'] in campos_presentes:
        desglose_campo = sim['campo']
    else:
        for cand in candidatos:
            if cand in campos_presentes:
                desglose_campo = cand
                break

    conteos = {}
    sedes = {}
    for feat in features:
        geom = feat.get('geometry') or {}
        if geom.get('coordinates'):
            _recorrer_coords(geom['coordinates'], puntos)
        props = feat.get('properties') or {}
        if props.get('area_m2') not in (None, ''):
            try:
                areas.append(float(props['area_m2']))
            except (TypeError, ValueError):
                pass
        if props.get('longitud_m') not in (None, ''):
            try:
                longitudes.append(float(props['longitud_m']))
            except (TypeError, ValueError):
                pass
        if props.get('pisos') not in (None, ''):
            try:
                pisos.append(int(props['pisos']))
            except (TypeError, ValueError):
                pass
        if desglose_campo:
            val = props.get(desglose_campo)
            etiq = 'Sin dato' if val in (None, '') else ('Sí' if val is True else ('No' if val is False else str(val)))
            conteos[etiq] = conteos.get(etiq, 0) + 1
        if props.get('sede'):
            s_key = str(props['sede'])
            sedes[s_key] = sedes.get(s_key, 0) + 1

    bbox = None
    if puntos:
        lons = [p[0] for p in puntos]
        lats = [p[1] for p in puntos]
        bbox = [round(min(lons), 6), round(min(lats), 6), round(max(lons), 6), round(max(lats), 6)]

    metricas = {}
    if areas:
        metricas['area_total_m2'] = round(sum(areas), 2)
        metricas['area_total_ha'] = round(sum(areas) / 10000.0, 4)
        metricas['area_promedio_m2'] = round(sum(areas) / len(areas), 2)
        metricas['area_min_m2'] = round(min(areas), 2)
        metricas['area_max_m2'] = round(max(areas), 2)
    if longitudes:
        metricas['longitud_total_m'] = round(sum(longitudes), 2)
        metricas['longitud_promedio_m'] = round(sum(longitudes) / len(longitudes), 2)
        metricas['longitud_min_m'] = round(min(longitudes), 2)
        metricas['longitud_max_m'] = round(max(longitudes), 2)
    if pisos:
        metricas['total_pisos'] = sum(pisos)
        metricas['promedio_pisos'] = round(sum(pisos) / len(pisos), 2)
        metricas['max_pisos'] = max(pisos)

    distribucion = [
        {'valor': k, 'cantidad': v}
        for k, v in sorted(conteos.items(), key=lambda x: (-x[1], x[0]))
    ]
    por_sede = [
        {'sede': k, 'cantidad': v}
        for k, v in sorted(sedes.items(), key=lambda x: (-x[1], x[0]))
    ]

    return {
        'capa': meta['key'],
        'nombre': meta['nombre'],
        'tipo_geometria': meta['tipo_geometria'],
        'total': len(features),
        'bbox_wgs84': bbox,
        'metricas': metricas,
        'campo_distribucion': desglose_campo,
        'distribucion': distribucion,
        'por_sede': por_sede,
    }


def transformar_coordenada(x_val, y_val, srid_origen=4326):
    """Transforma una coordenada entre WGS84 (4326) y UTM Zona 20S Santa Cruz (32720) usando PostGIS."""
    try:
        x = float(x_val)
        y = float(y_val)
        srid = int(srid_origen)
    except (TypeError, ValueError) as exc:
        raise ValidationError('Coordenadas o SRID inválidos.') from exc

    if srid not in (4326, 32720):
        raise ValidationError('Solo se admite WGS84 (4326) o UTM Zona 20S (32720).')

    if srid == 4326 and not (-90 <= y <= 90 and -180 <= x <= 180):
        raise ValidationError('Latitud (-90..90) o longitud (-180..180) fuera de rango.')
    if srid == 32720 and not (100000 <= x <= 900000 and 1000000 <= y <= 10000000):
        raise ValidationError('Coordenadas UTM Zona 20S fuera de rango válido.')

    with connection.cursor() as cursor:
        cursor.execute(
            """
            WITH p AS (
                SELECT ST_SetSRID(ST_MakePoint(%s, %s), %s) AS orig
            ),
            wgs AS (SELECT ST_Transform(orig, 4326) AS g FROM p),
            utm AS (SELECT ST_Transform(orig, 32720) AS g FROM p)
            SELECT ROUND(ST_Y(wgs.g)::numeric, 6)::float AS lat,
                   ROUND(ST_X(wgs.g)::numeric, 6)::float AS lon,
                   ROUND(ST_X(utm.g)::numeric, 2)::float AS este_m,
                   ROUND(ST_Y(utm.g)::numeric, 2)::float AS norte_m
            FROM wgs, utm
            """,
            [x, y, srid],
        )
        lat, lon, este_m, norte_m = cursor.fetchone()

    return {
        'wgs84': {'srid': 4326, 'lat': lat, 'lon': lon},
        'utm20s': {'srid': 32720, 'este_m': este_m, 'norte_m': norte_m},
    }


def auditar_topologia(capa_key=None, usuario=None):
    """Audita integridad geométrica y relaciones topológicas en PostGIS."""
    if not _es_editor_o_admin(usuario):
        raise PermissionDenied('Debes iniciar sesión con cuenta SIG autorizada para auditar topología.')

    invalidas = []
    solapamientos = []
    oficinas_desfasadas = []
    oficinas_sin_edificio = []
    duplicados = []

    with connection.cursor() as cursor:
        # 1. Validez geométrica en tablas núcleo y capas dinámicas
        fuentes_validez = [
            ('sys:edificios', 'geodatos_edificio', 'codigo', 'nombre'),
            ('sys:areas', 'geodatos_area', 'codigo', 'nombre'),
            ('sys:vias', 'geodatos_via', 'codigo', 'nombre'),
            ('capas_dinamicas', 'capas_entidad', 'capa_id::text', 'id::text'),
        ]
        for clave, tabla, col_cod, col_nom in fuentes_validez:
            if capa_key and capa_key != clave and not (capa_key.startswith('cap:') and clave == 'capas_dinamicas'):
                continue
            cursor.execute(
                f"""
                SELECT id, {col_cod}, {col_nom}, ST_IsValidReason(geom), ST_X(ST_PointOnSurface(geom)), ST_Y(ST_PointOnSurface(geom))
                FROM {tabla}
                WHERE geom IS NOT NULL AND NOT ST_IsValid(geom)
                LIMIT 50
                """
            )
            for fid, cod, nom, razon, lon, lat in cursor.fetchall():
                invalidas.append({
                    'capa': clave,
                    'id': fid,
                    'codigo': cod,
                    'nombre': nom,
                    'razon': razon,
                    'lon': round(float(lon), 6) if lon is not None else None,
                    'lat': round(float(lat), 6) if lat is not None else None,
                })

        # 2. Solapamientos entre polígonos de Edificios (> 0.5 m²)
        if not capa_key or capa_key == 'sys:edificios':
            cursor.execute(
                """
                SELECT a.id, a.codigo, b.id, b.codigo,
                       ROUND(ST_Area(ST_Intersection(a.geom, b.geom)::geography)::numeric, 2)::float AS area_solape_m2,
                       ST_X(ST_PointOnSurface(ST_Intersection(a.geom, b.geom))),
                       ST_Y(ST_PointOnSurface(ST_Intersection(a.geom, b.geom)))
                FROM geodatos_edificio a
                JOIN geodatos_edificio b ON a.id < b.id
                WHERE a.geom IS NOT NULL AND b.geom IS NOT NULL
                  AND ST_Intersects(a.geom, b.geom)
                  AND ST_Area(ST_Intersection(a.geom, b.geom)::geography) > 0.5
                LIMIT 30
                """
            )
            for ida, coda, idb, codb, a_sol, lon, lat in cursor.fetchall():
                solapamientos.append({
                    'capa': 'sys:edificios',
                    'entidad_a': coda,
                    'entidad_b': codb,
                    'area_m2': a_sol,
                    'lon': round(float(lon), 6) if lon is not None else None,
                    'lat': round(float(lat), 6) if lat is not None else None,
                })

        # 3. Consistencia Punto-en-Polígono (Oficina vs Edificio)
        cursor.execute(
            """
            SELECT a.id, a.codigo, a.nombre, e.codigo,
                   ROUND(ST_Distance(a.geom::geography, e.geom::geography)::numeric, 2)::float AS dist_m,
                   ST_X(a.geom), ST_Y(a.geom)
            FROM geodatos_ambiente a
            JOIN geodatos_edificio e ON a.edificio_id = e.id
            WHERE a.geom IS NOT NULL AND e.geom IS NOT NULL
              AND NOT ST_DWithin(a.geom::geography, e.geom::geography, 10)
            ORDER BY dist_m DESC
            LIMIT 30
            """
        )
        for fid, cod, nom, ed_cod, dist_m, lon, lat in cursor.fetchall():
            oficinas_desfasadas.append({
                'id': fid,
                'codigo': cod,
                'nombre': nom,
                'edificio': ed_cod,
                'distancia_m': dist_m,
                'lon': round(float(lon), 6),
                'lat': round(float(lat), 6),
            })

        cursor.execute(
            """
            SELECT a.id, a.codigo, a.nombre, e.id, e.codigo,
                   ST_X(a.geom), ST_Y(a.geom)
            FROM geodatos_ambiente a
            JOIN geodatos_edificio e ON ST_DWithin(a.geom::geography, e.geom::geography, 10)
            WHERE a.edificio_id IS NULL AND a.geom IS NOT NULL AND e.geom IS NOT NULL
              AND a.piso >= 0 AND a.piso < e.pisos
            LIMIT 30
            """
        )
        for aid, acod, anom, eid, ecod, lon, lat in cursor.fetchall():
            oficinas_sin_edificio.append({
                'id': aid,
                'codigo': acod,
                'nombre': anom,
                'edificio_sugerido_id': eid,
                'edificio_sugerido': ecod,
                'lon': round(float(lon), 6),
                'lat': round(float(lat), 6),
            })

        # 4. Puntos de oficinas casi duplicados (< 0.5 m y mismo piso)
        cursor.execute(
            """
            SELECT a.codigo, b.codigo, a.piso,
                   ROUND(ST_Distance(a.geom::geography, b.geom::geography)::numeric, 2)::float AS dist_m,
                   ST_X(a.geom), ST_Y(a.geom)
            FROM geodatos_ambiente a
            JOIN geodatos_ambiente b ON a.id < b.id AND a.piso = b.piso
            WHERE ST_DWithin(a.geom::geography, b.geom::geography, 0.5)
            LIMIT 25
            """
        )
        for coda, codb, piso, dist_m, lon, lat in cursor.fetchall():
            duplicados.append({
                'entidad_a': coda,
                'entidad_b': codb,
                'piso': piso,
                'distancia_m': dist_m,
                'lon': round(float(lon), 6),
                'lat': round(float(lat), 6),
            })

    total_hallazgos = (
        len(invalidas)
        + len(solapamientos)
        + len(oficinas_desfasadas)
        + len(oficinas_sin_edificio)
        + len(duplicados)
    )
    return {
        'estado': 'limpio' if total_hallazgos == 0 else 'con_hallazgos',
        'total_hallazgos': total_hallazgos,
        'geometrias_invalidas': invalidas,
        'solapamientos': solapamientos,
        'oficinas_desfasadas': oficinas_desfasadas,
        'oficinas_sin_edificio': oficinas_sin_edificio,
        'duplicados': duplicados,
    }


@transaction.atomic
def reparar_topologia(accion, usuario=None):
    """Repara geometrías inválidas con ST_MakeValid o vincula oficinas contenidas en edificios."""
    _exigir_permiso_edicion(usuario, requiere_admin=True)
    reparadas = 0
    if accion == 'reparar_geometrias':
        with connection.cursor() as cursor:
            for tabla, modelo_cls, capa_cod, dim_extract in (
                ('geodatos_edificio', Edificio, 'sys:edificios', 3),
                ('geodatos_area', Area, 'sys:areas', 3),
                ('geodatos_via', Via, 'sys:vias', 2),
            ):
                cursor.execute(
                    f'SELECT id, ST_AsText(ST_CollectionExtract(ST_MakeValid(geom), %s)) FROM {tabla} WHERE geom IS NOT NULL AND NOT ST_IsValid(geom)',
                    [dim_extract],
                )
                for fid, wkt_fix in cursor.fetchall():
                    if not wkt_fix:
                        continue
                    obj = modelo_cls.objects.get(pk=fid)
                    reparada = GEOSGeometry(wkt_fix, srid=4326)
                    if reparada.geom_type == 'Polygon' and modelo_cls in (Edificio, Area):
                        from django.contrib.gis.geos import MultiPolygon
                        reparada = MultiPolygon(reparada, srid=4326)
                    obj.geom = reparada
                    obj.save()
                    reparadas += 1
                    registrar_cambio(capa_cod, obj.codigo, 'editar', usuario=usuario, nuevos={'topologia': 'ST_MakeValid'})

            cursor.execute('SELECT id, ST_AsText(ST_MakeValid(geom)) FROM capas_entidad WHERE geom IS NOT NULL AND NOT ST_IsValid(geom)')
            for eid, wkt_fix in cursor.fetchall():
                if not wkt_fix:
                    continue
                ent = Entidad.objects.select_related('capa').get(pk=eid)
                reparada = GEOSGeometry(wkt_fix, srid=4326)
                if not reparada.empty:
                    ent.geom = reparada
                    ent.save()
                    reparadas += 1
                    registrar_cambio(f'cap:{ent.capa.codigo}', f'#{ent.id}', 'editar', usuario=usuario, nuevos={'topologia': 'ST_MakeValid'})
        return {'accion': accion, 'reparadas': reparadas}

    if accion == 'vincular_oficinas_edificio':
        huerfanas = Ambiente.objects.filter(edificio__isnull=True, geom__isnull=False)
        with connection.cursor() as cursor:
            for amb in huerfanas:
                cursor.execute(
                    """
                    SELECT id
                    FROM geodatos_edificio
                    WHERE geom IS NOT NULL
                      AND ST_DWithin(geom::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, 10)
                    ORDER BY ST_Distance(geom::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography) ASC
                    LIMIT 1
                    """,
                    [amb.geom.x, amb.geom.y, amb.geom.x, amb.geom.y],
                )
                row = cursor.fetchone()
                if not row:
                    continue
                ed = Edificio.objects.filter(pk=row[0]).first()
                if ed and 0 <= amb.piso < ed.pisos:
                    amb.edificio = ed
                    if ed.sede_id:
                        amb.sede_id = ed.sede_id
                    amb.save()
                    reparadas += 1
                    registrar_cambio('sys:ambientes', amb.codigo, 'editar', usuario=usuario, nuevos={'edificio': ed.codigo, 'topologia': 'auto_vincular'})
        return {'accion': accion, 'reparadas': reparadas}

    raise ValidationError('Acción de reparación desconocida.')
