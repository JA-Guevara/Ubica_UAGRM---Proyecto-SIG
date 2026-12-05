"""Motor unificado de capas, consultas alfanuméricas, análisis espacial PostGIS y edición."""
import json
import unicodedata

from django.contrib.gis.geos import GEOSGeometry
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from apps.geodatos.models import (
    Ambiente,
    Area,
    Edificio,
    Grupo,
    PuntoInteres,
    Sede,
    TipoAmbiente,
    TipoArea,
    TipoPunto,
    TipoVia,
    Via,
)
from apps.geodatos.services import normalizar_uso

from .models import Capa, Entidad, HistorialCambio, validar_y_convertir_atributos
from .services import PALETA_CATEGORIAS, codigo_limpio, registrar_cambio


SISTEMA_CLAVES = ('sys:ambientes', 'sys:edificios', 'sys:puntos', 'sys:areas', 'sys:vias')


def _sin_tildes(texto):
    limpio = unicodedata.normalize('NFKD', str(texto or '').casefold())
    return ''.join(c for c in limpio if not unicodedata.combining(c))


def _grupo_usuario(usuario):
    if not getattr(usuario, 'is_authenticated', False):
        return None
    if getattr(usuario, 'is_superuser', False):
        return None
    perfil = getattr(usuario, 'perfilusuario', None)
    return getattr(perfil, 'grupo', None)


def _es_editor_o_admin(usuario):
    return bool(
        getattr(usuario, 'is_authenticated', False)
        and getattr(usuario, 'is_active', False)
        and getattr(usuario, 'is_staff', False)
    )


def _exigir_permiso_edicion(usuario, grupo_id=None, requiere_admin=False):
    if not _es_editor_o_admin(usuario):
        raise PermissionDenied('Debes iniciar sesión con cuenta autorizada para editar.')
    if getattr(usuario, 'is_superuser', False):
        return
    if requiere_admin:
        raise PermissionDenied('Solo un administrador puede realizar esta acción.')
    grupo = _grupo_usuario(usuario)
    if grupo is None:
        raise PermissionDenied('Tu cuenta no tiene un grupo asignado.')
    if grupo_id is not None and grupo_id != grupo.id:
        raise PermissionDenied('No puedes modificar entidades que pertenecen a otro grupo.')


def _meta_sistema(incluir_internos=True):
    campos_amb = [
        {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
        {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
        {'nombre': 'tipo', 'etiqueta': 'Tipo', 'tipo': 'texto', 'obligatorio': False, 'dominio': list(TipoAmbiente.objects.values_list('codigo', flat=True))},
        {'nombre': 'categoria', 'etiqueta': 'Categoría', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'edificio', 'etiqueta': 'Edificio', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'unidad', 'etiqueta': 'Unidad', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'sede', 'etiqueta': 'Sede', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'piso', 'etiqueta': 'Piso', 'tipo': 'entero', 'obligatorio': False, 'dominio': []},
        {'nombre': 'telefono', 'etiqueta': 'Teléfono', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'horario', 'etiqueta': 'Horario', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
        {'nombre': 'referencia', 'etiqueta': 'Referencia', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
    ]
    if incluir_internos:
        campos_amb.insert(8, {'nombre': 'encargado', 'etiqueta': 'Encargado', 'tipo': 'texto', 'obligatorio': False, 'dominio': []})
        campos_amb.append({'nombre': 'publicado', 'etiqueta': 'Publicado', 'tipo': 'booleano', 'obligatorio': False, 'dominio': []})
    return {
        'sys:ambientes': {
            'key': 'sys:ambientes',
            'codigo': 'AMB-VICE',
            'nombre': 'Oficinas y ambientes',
            'descripcion': 'Puntos de oficinas, aulas y ambientes institucionales.',
            'tipo_geometria': 'Point',
            'orden': 10,
            'visible': True,
            'es_sistema': True,
            'grupo_id': None,
            'campos': campos_amb,
            'simbologia': {
                'modo': 'categoria',
                'color': '#1F6FEB',
                'campo': 'categoria',
                'colores': {
                    'administrativo': '#1F6FEB',
                    'academico': '#8250DF',
                    'investigacion_extension': '#CF222E',
                    'tecnologia': '#2DA44E',
                    'servicios': '#BC4C00',
                    'salud_seguridad': '#DB2777',
                },
                'campo_etiqueta': 'nombre',
            },
        },
        'sys:edificios': {
            'key': 'sys:edificios',
            'codigo': 'EDI-VICE',
            'nombre': 'Edificios',
            'descripcion': 'Polígonos de edificios y módulos universitarios.',
            'tipo_geometria': 'Polygon',
            'orden': 20,
            'visible': True,
            'es_sistema': True,
            'grupo_id': None,
            'campos': [
                {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
                {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
                {'nombre': 'sede', 'etiqueta': 'Sede', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['CAMPUS', 'CU', 'VALLECITO', 'MUSEO']},
                {'nombre': 'uso', 'etiqueta': 'Uso', 'tipo': 'texto', 'obligatorio': True, 'dominio': ['academico', 'administrativo', 'servicios', 'deportivo', 'mixto']},
                {'nombre': 'pisos', 'etiqueta': 'Pisos', 'tipo': 'entero', 'obligatorio': True, 'dominio': []},
                {'nombre': 'ascensor', 'etiqueta': 'Ascensor', 'tipo': 'booleano', 'obligatorio': False, 'dominio': []},
                {'nombre': 'area_m2', 'etiqueta': 'Área (m²)', 'tipo': 'decimal', 'obligatorio': False, 'dominio': []},
            ],
            'simbologia': {
                'modo': 'categoria',
                'color': '#78213F',
                'campo': 'uso',
                'colores': {
                    'administrativo': '#1F6FEB',
                    'academico': '#8250DF',
                    'servicios': '#BC4C00',
                    'deportivo': '#1A7F37',
                    'mixto': '#78213F',
                },
                'campo_etiqueta': 'nombre',
            },
        },
        'sys:puntos': {
            'key': 'sys:puntos',
            'codigo': 'PTS-INFRA',
            'nombre': 'Puntos de interés (entradas, extintores)',
            'descripcion': 'Entradas, extintores, botiquines, rampas y sanitarios.',
            'tipo_geometria': 'Point',
            'orden': 30,
            'visible': True,
            'es_sistema': True,
            'grupo_id': None,
            'campos': [
                {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
                {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
                {'nombre': 'tipo', 'etiqueta': 'Tipo', 'tipo': 'texto', 'obligatorio': True, 'dominio': list(TipoPunto.objects.values_list('codigo', flat=True))},
                {'nombre': 'categoria', 'etiqueta': 'Categoría', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
                {'nombre': 'sede', 'etiqueta': 'Sede', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['CAMPUS', 'CU', 'VALLECITO', 'MUSEO']},
                {'nombre': 'piso', 'etiqueta': 'Piso', 'tipo': 'entero', 'obligatorio': False, 'dominio': []},
                {'nombre': 'accesible', 'etiqueta': 'Accesible', 'tipo': 'booleano', 'obligatorio': False, 'dominio': []},
                {'nombre': 'extintor_agente', 'etiqueta': 'Agente extintor', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['', 'PQS', 'CO2', 'AGUA', 'ESPUMA', 'K']},
                {'nombre': 'nota', 'etiqueta': 'Nota', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
            ],
            'simbologia': {
                'modo': 'categoria',
                'color': '#D1242F',
                'campo': 'categoria',
                'colores': {
                    'acceso': '#24292F',
                    'seguridad': '#D1242F',
                    'servicios_basicos': '#0969DA',
                },
                'campo_etiqueta': 'nombre',
            },
        },
        'sys:areas': {
            'key': 'sys:areas',
            'codigo': 'AREAS-CAMPUS',
            'nombre': 'Áreas, canchas y parqueos',
            'descripcion': 'Áreas verdes, jardines, canchas deportivas y estacionamientos.',
            'tipo_geometria': 'Polygon',
            'orden': 40,
            'visible': True,
            'es_sistema': True,
            'grupo_id': None,
            'campos': [
                {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
                {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
                {'nombre': 'tipo', 'etiqueta': 'Tipo', 'tipo': 'texto', 'obligatorio': True, 'dominio': list(TipoArea.objects.values_list('codigo', flat=True))},
                {'nombre': 'categoria', 'etiqueta': 'Categoría', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
                {'nombre': 'sede', 'etiqueta': 'Sede', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['CAMPUS', 'CU', 'VALLECITO', 'MUSEO']},
                {'nombre': 'material', 'etiqueta': 'Material', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['', 'cesped_natural', 'cesped_sintetico', 'cemento', 'tierra', 'pavimento', 'ripio']},
                {'nombre': 'acceso', 'etiqueta': 'Acceso', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['publico', 'restringido']},
                {'nombre': 'area_m2', 'etiqueta': 'Área (m²)', 'tipo': 'decimal', 'obligatorio': False, 'dominio': []},
            ],
            'simbologia': {
                'modo': 'categoria',
                'color': '#1A7F37',
                'campo': 'categoria',
                'colores': {
                    'deportivo': '#1A7F37',
                    'area_verde': '#82C91E',
                    'estacionamiento': '#8C959F',
                },
                'campo_etiqueta': 'nombre',
            },
        },
        'sys:vias': {
            'key': 'sys:vias',
            'codigo': 'VIAS-CAMPUS',
            'nombre': 'Senderos y vías internas',
            'descripcion': 'Red de senderos peatonales, pasillos y vías internas.',
            'tipo_geometria': 'LineString',
            'orden': 50,
            'visible': True,
            'es_sistema': True,
            'grupo_id': None,
            'campos': [
                {'nombre': 'codigo', 'etiqueta': 'Código', 'tipo': 'texto', 'obligatorio': True, 'dominio': []},
                {'nombre': 'nombre', 'etiqueta': 'Nombre', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
                {'nombre': 'tipo', 'etiqueta': 'Tipo', 'tipo': 'texto', 'obligatorio': True, 'dominio': list(TipoVia.objects.values_list('codigo', flat=True))},
                {'nombre': 'categoria', 'etiqueta': 'Categoría', 'tipo': 'texto', 'obligatorio': False, 'dominio': []},
                {'nombre': 'sede', 'etiqueta': 'Sede', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['CAMPUS', 'CU', 'VALLECITO', 'MUSEO']},
                {'nombre': 'superficie', 'etiqueta': 'Superficie', 'tipo': 'texto', 'obligatorio': False, 'dominio': ['', 'asfalto', 'cemento', 'adoquin', 'tierra', 'ripio']},
                {'nombre': 'techado', 'etiqueta': 'Techado', 'tipo': 'booleano', 'obligatorio': False, 'dominio': []},
                {'nombre': 'accesible', 'etiqueta': 'Accesible', 'tipo': 'booleano', 'obligatorio': False, 'dominio': []},
                {'nombre': 'longitud_m', 'etiqueta': 'Longitud (m)', 'tipo': 'decimal', 'obligatorio': False, 'dominio': []},
            ],
            'simbologia': {
                'modo': 'categoria',
                'color': '#A0522D',
                'campo': 'categoria',
                'colores': {
                    'peatonal': '#A0522D',
                    'vehicular': '#444C56',
                },
                'campo_etiqueta': 'nombre',
            },
        },
    }


def obtener_capa_meta(capa_key, usuario=None):
    """Devuelve metadatos y esquema normalizados para una capa del sistema o dinámica."""
    staff = _es_editor_o_admin(usuario)
    sistema = _meta_sistema(incluir_internos=staff)
    if capa_key in sistema:
        info = sistema[capa_key]
        info['total'] = len(obtener_features(capa_key, usuario=usuario))
        return info
    if not str(capa_key).startswith('cap:'):
        raise ValidationError(f'Capa desconocida: {capa_key}')
    codigo = capa_key.split(':', 1)[1]
    capa = Capa.objects.filter(codigo=codigo).first()
    if capa is None or (not capa.publicada and not staff):
        raise ValidationError(f'Capa no encontrada: {codigo}')
    return {
        'key': f'cap:{capa.codigo}',
        'id': capa.id,
        'codigo': capa.codigo,
        'nombre': capa.nombre,
        'descripcion': capa.descripcion,
        'tipo_geometria': capa.tipo_geometria,
        'orden': capa.orden,
        'visible': capa.visible,
        'publicada': capa.publicada,
        'es_sistema': False,
        'grupo_id': capa.grupo_id if staff else None,
        'campos': capa.campos or [],
        'simbologia': capa.simbologia or {'modo': 'unico', 'color': '#1F6FEB', 'campo': '', 'colores': {}, 'campo_etiqueta': ''},
        'total': capa.entidades.count(),
    }


def listar_capas(usuario=None):
    """Lista todas las capas visibles (sistema + dinámicas) ordenadas por prioridad."""
    resultado = []
    for clave in SISTEMA_CLAVES:
        resultado.append(obtener_capa_meta(clave, usuario=usuario))
    qs = Capa.objects.all()
    if not _es_editor_o_admin(usuario):
        qs = qs.filter(publicada=True)
    for capa in qs:
        resultado.append(obtener_capa_meta(f'cap:{capa.codigo}', usuario=usuario))
    resultado.sort(key=lambda c: (c['orden'], c['codigo']))
    return resultado


def _feature_sistema_ambiente(amb, incluir_internos=True):
    props = {
        'id': amb.id,
        'codigo': amb.codigo,
        'nombre': amb.nombre,
        'tipo': amb.tipo_ambiente.codigo if amb.tipo_ambiente else '',
        'categoria': amb.tipo_ambiente.categoria if amb.tipo_ambiente else '',
        'color': amb.tipo_ambiente.color if amb.tipo_ambiente else '#1F6FEB',
        'edificio': amb.edificio.codigo if amb.edificio else '',
        'unidad': amb.unidad.nombre if amb.unidad else '',
        'sigla': amb.unidad.sigla if amb.unidad else '',
        'sede': amb.sede.codigo if amb.sede else '',
        'piso': amb.piso,
        'telefono': amb.telefono,
        'horario': amb.horario,
        'referencia': amb.referencia,
        'lat': round(float(amb.geom.y), 6) if amb.geom else None,
        'lon': round(float(amb.geom.x), 6) if amb.geom else None,
        'url_ficha': f'/oficina/{amb.codigo}/' if amb.publicado else '',
    }
    if incluir_internos:
        props['encargado'] = amb.encargado
        props['publicado'] = amb.publicado
        props['grupo_id'] = amb.grupo_id
    return {
        'type': 'Feature',
        'id': amb.id,
        'geometry': json.loads(amb.geom.geojson) if amb.geom else None,
        'properties': props,
    }


def _feature_sistema_edificio(ed, incluir_internos=True):
    pt = ed.centro or (ed.geom.point_on_surface if ed.geom else None)
    props = {
        'id': ed.id,
        'codigo': ed.codigo,
        'nombre': ed.nombre,
        'sede': ed.sede.codigo if ed.sede else '',
        'uso': ed.uso,
        'pisos': ed.pisos,
        'ascensor': ed.ascensor,
        'area_m2': float(ed.area_m2) if ed.area_m2 is not None else None,
        'lat': round(float(pt.y), 6) if pt else None,
        'lon': round(float(pt.x), 6) if pt else None,
    }
    if incluir_internos:
        props['grupo_id'] = ed.grupo_id
    return {
        'type': 'Feature',
        'id': ed.id,
        'geometry': json.loads(ed.geom.geojson) if ed.geom else None,
        'properties': props,
    }


def _feature_sistema_punto(p, incluir_internos=True):
    props = {
        'id': p.id,
        'codigo': p.codigo,
        'nombre': p.nombre or p.tipo_punto.nombre,
        'tipo': p.tipo_punto.codigo,
        'categoria': p.tipo_punto.categoria,
        'color': p.tipo_punto.color,
        'edificio': p.edificio.codigo if p.edificio else '',
        'sede': p.sede.codigo if p.sede else '',
        'piso': p.piso,
        'accesible': p.accesible,
        'extintor_agente': p.extintor_agente,
        'nota': p.nota,
        'lat': round(float(p.geom.y), 6) if p.geom else None,
        'lon': round(float(p.geom.x), 6) if p.geom else None,
    }
    if incluir_internos:
        props['grupo_id'] = p.grupo_id
    return {
        'type': 'Feature',
        'id': p.id,
        'geometry': json.loads(p.geom.geojson) if p.geom else None,
        'properties': props,
    }


def _feature_sistema_area(a, incluir_internos=True):
    pt = a.geom.point_on_surface if a.geom else None
    props = {
        'id': a.id,
        'codigo': a.codigo,
        'nombre': a.nombre or a.tipo_area.nombre,
        'tipo': a.tipo_area.codigo,
        'categoria': a.tipo_area.categoria,
        'color': a.tipo_area.color,
        'sede': a.sede.codigo if a.sede else '',
        'material': a.material,
        'capacidad': a.capacidad,
        'acceso': a.acceso,
        'area_m2': float(a.area_m2) if a.area_m2 is not None else None,
        'lat': round(float(pt.y), 6) if pt else None,
        'lon': round(float(pt.x), 6) if pt else None,
    }
    if incluir_internos:
        props['grupo_id'] = a.grupo_id
    return {
        'type': 'Feature',
        'id': a.id,
        'geometry': json.loads(a.geom.geojson) if a.geom else None,
        'properties': props,
    }


def _feature_sistema_via(v, incluir_internos=True):
    pt = v.geom.centroid if v.geom else None
    props = {
        'id': v.id,
        'codigo': v.codigo,
        'nombre': v.nombre or v.tipo_via.nombre,
        'tipo': v.tipo_via.codigo,
        'categoria': v.tipo_via.categoria,
        'color': v.tipo_via.color,
        'sede': v.sede.codigo if v.sede else '',
        'superficie': v.superficie,
        'techado': v.techado,
        'accesible': v.accesible,
        'longitud_m': float(v.longitud_m) if v.longitud_m is not None else None,
        'lat': round(float(pt.y), 6) if pt else None,
        'lon': round(float(pt.x), 6) if pt else None,
    }
    if incluir_internos:
        props['grupo_id'] = v.grupo_id
    return {
        'type': 'Feature',
        'id': v.id,
        'geometry': json.loads(v.geom.geojson) if v.geom else None,
        'properties': props,
    }


def _feature_dinamica(entidad, incluir_internos=True):
    props = dict(entidad.atributos or {})
    props.update({
        'id': entidad.id,
        'lat': entidad.lat,
        'lon': entidad.lon,
        'area_m2': float(entidad.area_m2) if entidad.area_m2 is not None else None,
        'longitud_m': float(entidad.longitud_m) if entidad.longitud_m is not None else None,
    })
    if incluir_internos:
        props['grupo_id'] = entidad.grupo_id
    return {
        'type': 'Feature',
        'id': entidad.id,
        'geometry': json.loads(entidad.geom.geojson) if entidad.geom else None,
        'properties': props,
    }


def obtener_features(capa_key, ids=None, usuario=None):
    """Obtiene los features GeoJSON de cualquier capa del visor."""
    staff = _es_editor_o_admin(usuario)
    if capa_key == 'sys:ambientes':
        qs = Ambiente.objects.select_related('tipo_ambiente', 'edificio', 'unidad', 'sede')
        if not staff:
            qs = qs.filter(publicado=True)
        if ids is not None:
            qs = qs.filter(id__in=ids)
        return [_feature_sistema_ambiente(a, incluir_internos=staff) for a in qs.order_by('codigo')]
    if capa_key == 'sys:edificios':
        qs = Edificio.objects.select_related('sede').filter(geom__isnull=False)
        if ids is not None:
            qs = qs.filter(id__in=ids)
        return [_feature_sistema_edificio(e, incluir_internos=staff) for e in qs.order_by('codigo')]
    if capa_key == 'sys:puntos':
        qs = PuntoInteres.objects.select_related('tipo_punto', 'edificio', 'sede')
        if not staff:
            qs = qs.filter(publicado=True)
        if ids is not None:
            qs = qs.filter(id__in=ids)
        return [_feature_sistema_punto(p, incluir_internos=staff) for p in qs.order_by('codigo')]
    if capa_key == 'sys:areas':
        qs = Area.objects.select_related('tipo_area', 'sede')
        if not staff:
            qs = qs.filter(publicado=True)
        if ids is not None:
            qs = qs.filter(id__in=ids)
        return [_feature_sistema_area(a, incluir_internos=staff) for a in qs.order_by('codigo')]
    if capa_key == 'sys:vias':
        qs = Via.objects.select_related('tipo_via', 'sede')
        if not staff:
            qs = qs.filter(publicado=True)
        if ids is not None:
            qs = qs.filter(id__in=ids)
        return [_feature_sistema_via(v, incluir_internos=staff) for v in qs.order_by('codigo')]

    codigo = capa_key.split(':', 1)[1] if ':' in str(capa_key) else str(capa_key)
    capa = Capa.objects.filter(codigo=codigo).first()
    if capa is None or (not capa.publicada and not staff):
        raise ValidationError(f'Capa no encontrada: {capa_key}')
    qs = capa.entidades.all().order_by('id')
    if ids is not None:
        qs = qs.filter(id__in=ids)
    return [_feature_dinamica(e, incluir_internos=staff) for e in qs]


def valores_unicos(capa_key, campo, usuario=None):
    """Lista los valores únicos presentes en un campo de la capa (RF-18)."""
    meta = obtener_capa_meta(capa_key, usuario=usuario)
    campos_validos = {c['nombre'] for c in meta['campos']} | {'id', 'lat', 'lon', 'area_m2', 'longitud_m'}
    if campo not in campos_validos:
        raise ValidationError(f'Campo inválido para «{meta["nombre"]}»: {campo}.')
    vistos = []
    set_vistos = set()
    for feat in obtener_features(capa_key, usuario=usuario):
        val = feat['properties'].get(campo)
        if val in (None, ''):
            continue
        txt = str(val)
        if txt not in set_vistos:
            set_vistos.add(txt)
            vistos.append(val)
    return sorted(vistos, key=lambda x: str(x).casefold())[:200]


def _combinar_seleccion(actual, nuevos, modo):
    base = [int(x) for x in (actual or [])]
    hits = [int(x) for x in nuevos]
    set_base = set(base)
    set_hits = set(hits)
    if modo == 'anadir':
        return sorted(set_base | set_hits)
    if modo == 'quitar':
        return sorted(set_base - set_hits)
    if modo == 'desde_seleccion':
        return sorted(set_base & set_hits)
    return sorted(set_hits)


def _cumple_regla(valor_real, operador, valor_buscado):
    if operador == 'LIKE':
        return _sin_tildes(valor_buscado) in _sin_tildes(valor_real)
    if operador == '=':
        return _sin_tildes(valor_real) == _sin_tildes(valor_buscado)
    if operador == '<>':
        return _sin_tildes(valor_real) != _sin_tildes(valor_buscado)
    try:
        a = float(valor_real)
        b = float(valor_buscado)
    except (TypeError, ValueError):
        a = str(valor_real or '')
        b = str(valor_buscado or '')
    if operador == '>':
        return a > b
    if operador == '<':
        return a < b
    if operador == '>=':
        return a >= b
    if operador == '<=':
        return a <= b
    raise ValidationError(f'Operador no válido: {operador}')


def seleccionar_por_atributos(capa_key, reglas, logica='AND', modo='nueva', seleccion_actual=None, usuario=None):
    """Select by Attributes: =, <>, >, <, >=, <=, LIKE con AND/OR y modos de selección (RF-18/RF-19)."""
    meta = obtener_capa_meta(capa_key, usuario=usuario)
    campos_validos = {c['nombre'] for c in meta['campos']} | {'id', 'lat', 'lon', 'area_m2', 'longitud_m'}
    for regla in reglas:
        if regla.get('campo') not in campos_validos:
            raise ValidationError(f'Campo inválido: {regla.get("campo")}')
        if regla.get('operador') not in ('=', '<>', '>', '<', '>=', '<=', 'LIKE'):
            raise ValidationError(f'Operador inválido: {regla.get("operador")}')

    features = obtener_features(capa_key, usuario=usuario)
    coincidentes = []
    for feat in features:
        props = feat['properties']
        if not reglas:
            coincidentes.append(feat['id'])
            continue
        evaluaciones = [
            _cumple_regla(props.get(r['campo']), r['operador'], r.get('valor', ''))
            for r in reglas
        ]
        pasa = all(evaluaciones) if str(logica).upper() == 'AND' else any(evaluaciones)
        if pasa:
            coincidentes.append(feat['id'])

    finales = _combinar_seleccion(seleccion_actual, coincidentes, modo)
    return {'capa': capa_key, 'coincidentes': len(coincidentes), 'ids': finales}


def _fuente_sql_postgis(capa_key, alias='a', usuario=None):
    """Mapea capa_key a tabla segura y condición base parametrizada (sin concatenar entradas del usuario)."""
    staff = _es_editor_o_admin(usuario)
    mapa = {
        'sys:ambientes': ('geodatos_ambiente', 'geom', 'id', [] if staff else [f'{alias}.publicado = TRUE'], []),
        'sys:edificios': ('geodatos_edificio', 'geom', 'id', [f'{alias}.geom IS NOT NULL'], []),
        'sys:puntos': ('geodatos_puntointeres', 'geom', 'id', [] if staff else [f'{alias}.publicado = TRUE'], []),
        'sys:areas': ('geodatos_area', 'geom', 'id', [] if staff else [f'{alias}.publicado = TRUE'], []),
        'sys:vias': ('geodatos_via', 'geom', 'id', [] if staff else [f'{alias}.publicado = TRUE'], []),
    }
    if capa_key in mapa:
        tabla, geom_col, id_col, conds, params = mapa[capa_key]
        return tabla, geom_col, id_col, (' AND '.join(conds) or 'TRUE'), params

    codigo = capa_key.split(':', 1)[1] if ':' in str(capa_key) else str(capa_key)
    capa = Capa.objects.filter(codigo=codigo).first()
    if capa is None or (not capa.publicada and not staff):
        raise ValidationError(f'Capa no encontrada: {capa_key}')
    return 'capas_entidad', 'geom', 'id', f'{alias}.capa_id = %s', [capa.id]


def seleccionar_por_ubicacion(
    objetivo_key,
    origen_key,
    predicado,
    distancia_m=0,
    ids_origen=None,
    modo='nueva',
    seleccion_actual=None,
    usuario=None,
):
    """Select by Location ejecutado nativamente con PostGIS y geography (RF-20 / RNF-01)."""
    if predicado not in ('intersecta', 'dentro_de', 'contiene', 'a_distancia'):
        raise ValidationError(f'Predicado espacial no válido: {predicado}.')

    t_obj, g_obj, id_obj, w_obj, p_obj = _fuente_sql_postgis(objetivo_key, alias='a', usuario=usuario)
    t_ori, g_ori, id_ori, w_ori, p_ori = _fuente_sql_postgis(origen_key, alias='b', usuario=usuario)

    where_ori = w_ori
    params_ori = list(p_ori)
    if ids_origen:
        where_ori = f'({where_ori}) AND b.{id_ori} = ANY(%s)'
        params_ori.append([int(x) for x in ids_origen])

    if predicado == 'intersecta':
        cond_espacial = f'ST_Intersects(a.{g_obj}, b.{g_ori})'
        params_esp = []
    elif predicado == 'dentro_de':
        cond_espacial = f'ST_Within(a.{g_obj}, b.{g_ori})'
        params_esp = []
    elif predicado == 'contiene':
        cond_espacial = f'ST_Contains(a.{g_obj}, b.{g_ori})'
        params_esp = []
    else:
        cond_espacial = f'ST_DWithin(a.{g_obj}::geography, b.{g_ori}::geography, %s)'
        params_esp = [float(distancia_m or 0)]

    sql = f"""
        SELECT DISTINCT a.{id_obj}
        FROM {t_obj} a
        JOIN {t_ori} b ON {cond_espacial}
        WHERE ({w_obj}) AND ({where_ori})
        ORDER BY a.{id_obj}
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, params_esp + p_obj + params_ori)
        hits = [fila[0] for fila in cursor.fetchall()]

    finales = _combinar_seleccion(seleccion_actual, hits, modo)
    return {'capa': objetivo_key, 'coincidentes': len(hits), 'ids': finales}


def buffer_y_cercana(lat, lon, radio_m, capas_keys=None, usuario=None):
    """Calcula buffer geodésico en PostGIS y encuentra entidades dentro del radio y la más cercana (RF-22)."""
    lat = float(lat)
    lon = float(lon)
    radio_m = max(1.0, min(float(radio_m), 10000.0))
    capas_buscar = list(capas_keys or [c['key'] for c in listar_capas(usuario=usuario)])

    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT ST_AsGeoJSON(ST_Buffer(ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s)::geometry)',
            [lon, lat, radio_m],
        )
        buffer_geom = json.loads(cursor.fetchone()[0])

    dentro = []
    mas_cercana = None

    for key in capas_buscar:
        meta = obtener_capa_meta(key, usuario=usuario)
        tabla, geom_col, id_col, where_sql, params = _fuente_sql_postgis(key, alias='t', usuario=usuario)
        sql_dentro = f"""
            SELECT t.{id_col},
                   ROUND(ST_Distance(t.{geom_col}::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)::numeric, 2)::float AS dist_m,
                   ST_AsGeoJSON(t.{geom_col})::json,
                   ST_X(ST_ClosestPoint(t.{geom_col}, ST_SetSRID(ST_MakePoint(%s, %s), 4326))),
                   ST_Y(ST_ClosestPoint(t.{geom_col}, ST_SetSRID(ST_MakePoint(%s, %s), 4326)))
            FROM {tabla} t
            WHERE ({where_sql})
              AND ST_DWithin(t.{geom_col}::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s)
            ORDER BY dist_m ASC
        """
        sql_cercana = f"""
            SELECT t.{id_col},
                   ROUND(ST_Distance(t.{geom_col}::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography)::numeric, 2)::float AS dist_m,
                   ST_X(ST_ClosestPoint(t.{geom_col}, ST_SetSRID(ST_MakePoint(%s, %s), 4326))),
                   ST_Y(ST_ClosestPoint(t.{geom_col}, ST_SetSRID(ST_MakePoint(%s, %s), 4326)))
            FROM {tabla} t
            WHERE ({where_sql})
            ORDER BY t.{geom_col} <-> ST_SetSRID(ST_MakePoint(%s, %s), 4326)
            LIMIT 1
        """
        mapa_feats = {f['id']: f for f in obtener_features(key, usuario=usuario)}
        with connection.cursor() as cursor:
            cursor.execute(sql_dentro, [lon, lat, lon, lat, lon, lat] + params + [lon, lat, radio_m])
            for fid, dist_m, geom_json, cx, cy in cursor.fetchall():
                feat = mapa_feats.get(fid)
                if not feat:
                    continue
                props = feat['properties']
                dentro.append({
                    'capa': key,
                    'capa_nombre': meta['nombre'],
                    'id': fid,
                    'codigo': props.get('codigo') or f'#{fid}',
                    'nombre': props.get('nombre') or props.get('codigo') or f'{meta["nombre"]} #{fid}',
                    'distancia_m': dist_m,
                    'lon': cx,
                    'lat': cy,
                    'geometry': geom_json,
                })

            cursor.execute(sql_cercana, [lon, lat, lon, lat, lon, lat] + params + [lon, lat])
            row = cursor.fetchone()
            if row:
                fid, dist_m, cx, cy = row
                feat = mapa_feats.get(fid)
                if feat and (mas_cercana is None or dist_m < mas_cercana['distancia_m']):
                    props = feat['properties']
                    mas_cercana = {
                        'capa': key,
                        'capa_nombre': meta['nombre'],
                        'id': fid,
                        'codigo': props.get('codigo') or f'#{fid}',
                        'nombre': props.get('nombre') or props.get('codigo') or f'{meta["nombre"]} #{fid}',
                        'distancia_m': dist_m,
                        'lon': cx,
                        'lat': cy,
                    }

    dentro.sort(key=lambda item: item['distancia_m'])
    return {
        'centro': {'lat': lat, 'lon': lon},
        'radio_m': radio_m,
        'buffer_geojson': {'type': 'Feature', 'geometry': buffer_geom, 'properties': {'radio_m': radio_m}},
        'total': len(dentro),
        'resultados': dentro,
        'mas_cercana': mas_cercana,
    }


def busqueda_global(consulta, usuario=None):
    """Busca texto en todas las capas activas y devuelve ficha resumida + coordenadas (RF-17)."""
    q = _sin_tildes(consulta).strip()
    if len(q) < 2:
        return []
    resultados = []
    for capa_meta in listar_capas(usuario=usuario):
        key = capa_meta['key']
        for feat in obtener_features(key, usuario=usuario):
            props = feat['properties']
            texto = ' '.join(_sin_tildes(v) for v in props.values() if v not in (None, '', []))
            if q in texto:
                resultados.append({
                    'capa': key,
                    'capa_nombre': capa_meta['nombre'],
                    'id': feat['id'],
                    'codigo': props.get('codigo') or f'#{feat["id"]}',
                    'nombre': props.get('nombre') or props.get('codigo') or f'{capa_meta["nombre"]} #{feat["id"]}',
                    'color': props.get('color') or capa_meta['simbologia'].get('color', '#1F6FEB'),
                    'lat': props.get('lat'),
                    'lon': props.get('lon'),
                    'geometry': feat['geometry'],
                    'properties': props,
                })
    return resultados[:60]


@transaction.atomic
def crear_capa_desde_seleccion(nombre, codigo, origen_key, ids, usuario=None):
    """Materializa entidades seleccionadas en una nueva Capa vectorial persistida en PostGIS (RF-23)."""
    if not ids:
        raise ValidationError('Selecciona al menos una entidad para crear la capa.')
    meta_origen = obtener_capa_meta(origen_key, usuario=usuario)
    features = obtener_features(origen_key, ids=[int(x) for x in ids], usuario=usuario)
    if not features:
        raise ValidationError('No se encontraron entidades para la selección indicada.')

    base_cod = codigo_limpio(codigo or nombre, prefijo='SEL')
    cod_final = base_cod
    n = 1
    while Capa.objects.filter(codigo=cod_final).exists():
        cod_final = f'{base_cod[:55]}-{n}'
        n += 1

    grupo = _grupo_usuario(usuario) or Grupo.objects.order_by('id').first()
    capa = Capa(
        codigo=cod_final,
        nombre=(nombre or f'{meta_origen["nombre"]} (selección)').strip()[:180],
        descripcion=f'Capa derivada de selección sobre {meta_origen["nombre"]}.',
        tipo_geometria=meta_origen['tipo_geometria'],
        campos=meta_origen['campos'],
        simbologia=meta_origen['simbologia'],
        orden=100 + Capa.objects.count() * 10,
        grupo=grupo,
        creado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
    )
    capa.full_clean()
    capa.save()

    campos_validos = {c['nombre'] for c in capa.campos}
    for feat in features:
        geom = GEOSGeometry(json.dumps(feat['geometry']), srid=4326)
        attrs = {k: v for k, v in feat['properties'].items() if k in campos_validos}
        ent = Entidad(
            capa=capa,
            geom=geom,
            atributos=attrs,
            grupo=grupo,
            creado_por=usuario if getattr(usuario, 'is_authenticated', False) else None,
        )
        ent.full_clean()
        ent.save()

    registrar_cambio(capa.codigo, capa.codigo, 'crear', usuario=usuario, nuevos={'entidades': len(features)})
    return capa


@transaction.atomic
def editar_entidad_atributos(capa_key, entidad_id, cambios, usuario):
    """Edita atributos de una entidad con validación de permisos, tipos y dominios + historial (RF-09 / RF-16)."""
    if not isinstance(cambios, dict) or not cambios:
        raise ValidationError('No se enviaron cambios para guardar.')

    if capa_key == 'sys:ambientes':
        obj = Ambiente.objects.select_related('edificio', 'tipo_ambiente', 'unidad', 'sede').get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id)
        anteriores = {k: getattr(obj, k, None) for k in cambios if hasattr(obj, k)}
        for k, v in cambios.items():
            if k in ('nombre', 'horario', 'telefono', 'encargado', 'referencia', 'descripcion'):
                setattr(obj, k, '' if v is None else str(v))
            elif k == 'piso':
                obj.piso = int(v)
            elif k == 'publicado':
                if not usuario.has_perm('geodatos.publicar_ambiente') and not usuario.is_superuser:
                    raise PermissionDenied('Sin permiso para publicar ambientes.')
                obj.publicado = bool(v) if isinstance(v, bool) else str(v).lower() in ('true', '1', 'si', 'sí')
        obj.full_clean()
        obj.save()
        nuevos = {k: getattr(obj, k, None) for k in anteriores}
        registrar_cambio(capa_key, obj.codigo, 'editar', usuario=usuario, anteriores=anteriores, nuevos=nuevos)
        return _feature_sistema_ambiente(obj)

    if capa_key == 'sys:edificios':
        obj = Edificio.objects.get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id)
        anteriores = {k: getattr(obj, k, None) for k in cambios if hasattr(obj, k)}
        for k, v in cambios.items():
            if k in ('nombre', 'descripcion'):
                setattr(obj, k, '' if v is None else str(v))
            elif k == 'uso':
                obj.uso = normalizar_uso(v)
            elif k == 'pisos':
                obj.pisos = int(v)
            elif k == 'ascensor':
                obj.ascensor = bool(v) if isinstance(v, bool) else str(v).lower() in ('true', '1', 'si', 'sí')
        obj.full_clean()
        obj.save()
        nuevos = {k: getattr(obj, k, None) for k in anteriores}
        registrar_cambio(capa_key, obj.codigo, 'editar', usuario=usuario, anteriores=anteriores, nuevos=nuevos)
        return _feature_sistema_edificio(obj)

    if capa_key == 'sys:puntos':
        obj = PuntoInteres.objects.get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id)
        anteriores = {'nombre': obj.nombre, 'accesible': obj.accesible, 'nota': obj.nota, 'piso': obj.piso, 'extintor_agente': obj.extintor_agente}
        for k, v in cambios.items():
            if k in ('nombre', 'nota', 'extintor_agente'):
                setattr(obj, k, '' if v is None else str(v))
            elif k == 'piso':
                obj.piso = int(v)
            elif k == 'accesible':
                obj.accesible = bool(v) if isinstance(v, bool) else str(v).lower() in ('true', '1', 'si', 'sí')
            elif k == 'tipo':
                obj.tipo_punto = TipoPunto.objects.get(codigo=v)
        obj.full_clean()
        obj.save()
        nuevos = {'nombre': obj.nombre, 'accesible': obj.accesible, 'nota': obj.nota, 'piso': obj.piso, 'extintor_agente': obj.extintor_agente}
        registrar_cambio(capa_key, obj.codigo, 'editar', usuario=usuario, anteriores=anteriores, nuevos=nuevos)
        return _feature_sistema_punto(obj)

    if capa_key == 'sys:areas':
        obj = Area.objects.get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id)
        anteriores = {'nombre': obj.nombre, 'material': obj.material, 'acceso': obj.acceso, 'nota': obj.nota}
        for k, v in cambios.items():
            if k in ('nombre', 'material', 'acceso', 'nota'):
                setattr(obj, k, '' if v is None else str(v))
            elif k == 'tipo':
                obj.tipo_area = TipoArea.objects.get(codigo=v)
        obj.full_clean()
        obj.save()
        nuevos = {'nombre': obj.nombre, 'material': obj.material, 'acceso': obj.acceso, 'nota': obj.nota}
        registrar_cambio(capa_key, obj.codigo, 'editar', usuario=usuario, anteriores=anteriores, nuevos=nuevos)
        return _feature_sistema_area(obj)

    if capa_key == 'sys:vias':
        obj = Via.objects.get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id)
        anteriores = {'nombre': obj.nombre, 'superficie': obj.superficie, 'techado': obj.techado, 'accesible': obj.accesible}
        for k, v in cambios.items():
            if k in ('nombre', 'superficie'):
                setattr(obj, k, '' if v is None else str(v))
            elif k in ('techado', 'accesible'):
                setattr(obj, k, bool(v) if isinstance(v, bool) else str(v).lower() in ('true', '1', 'si', 'sí'))
            elif k == 'tipo':
                obj.tipo_via = TipoVia.objects.get(codigo=v)
        obj.full_clean()
        obj.save()
        nuevos = {'nombre': obj.nombre, 'superficie': obj.superficie, 'techado': obj.techado, 'accesible': obj.accesible}
        registrar_cambio(capa_key, obj.codigo, 'editar', usuario=usuario, anteriores=anteriores, nuevos=nuevos)
        return _feature_sistema_via(obj)

    codigo = capa_key.split(':', 1)[1]
    ent = Entidad.objects.select_related('capa').get(pk=entidad_id, capa__codigo=codigo)
    _exigir_permiso_edicion(usuario, grupo_id=ent.grupo_id or ent.capa.grupo_id)
    anteriores = dict(ent.atributos or {})
    combinados = {**anteriores, **cambios}
    ent.atributos = validar_y_convertir_atributos(ent.capa.campos, combinados)
    ent.full_clean()
    ent.save()
    registrar_cambio(capa_key, f'#{ent.id}', 'editar', usuario=usuario, anteriores=anteriores, nuevos=ent.atributos)
    return _feature_dinamica(ent)


@transaction.atomic
def crear_entidad_en_capa(capa_key, geometry_dict, atributos, usuario):
    """Digitaliza y persiste una nueva entidad geométrica (Punto, Línea o Polígono) en PostGIS (RF-12)."""
    geom = GEOSGeometry(json.dumps(geometry_dict), srid=4326)
    grupo = _grupo_usuario(usuario) or Grupo.objects.order_by('id').first()
    _exigir_permiso_edicion(usuario, grupo_id=grupo.id if grupo else None)

    if capa_key == 'sys:puntos':
        tipo_cod = (atributos or {}).get('tipo') or 'ENTRADA'
        tipo = TipoPunto.objects.get(codigo=tipo_cod)
        cod = codigo_limpio((atributos or {}).get('codigo') or f'CAMPUS-{tipo_cod}-{PuntoInteres.objects.count() + 1}', prefijo='PT')
        obj = PuntoInteres(
            codigo=cod,
            tipo_punto=tipo,
            nombre=str((atributos or {}).get('nombre', '')),
            accesible=bool((atributos or {}).get('accesible', False)),
            nota=str((atributos or {}).get('nota', '')),
            extintor_agente=str((atributos or {}).get('extintor_agente', '')),
            geom=geom,
            grupo=grupo,
        )
        obj.full_clean()
        obj.save()
        registrar_cambio(capa_key, obj.codigo, 'crear', usuario=usuario, nuevos={'codigo': obj.codigo})
        return _feature_sistema_punto(obj)

    if capa_key == 'sys:areas':
        if geom.geom_type == 'Polygon':
            from django.contrib.gis.geos import MultiPolygon
            geom = MultiPolygon(geom, srid=4326)
        tipo_cod = (atributos or {}).get('tipo') or 'AREA_VERDE'
        tipo = TipoArea.objects.get(codigo=tipo_cod)
        cod = codigo_limpio((atributos or {}).get('codigo') or f'CAMPUS-{tipo_cod}-{Area.objects.count() + 1}', prefijo='AR')
        obj = Area(
            codigo=cod,
            tipo_area=tipo,
            nombre=str((atributos or {}).get('nombre', '')),
            material=str((atributos or {}).get('material', '')),
            acceso=str((atributos or {}).get('acceso', 'publico') or 'publico'),
            nota=str((atributos or {}).get('nota', '')),
            geom=geom,
            grupo=grupo,
        )
        obj.full_clean()
        obj.save()
        registrar_cambio(capa_key, obj.codigo, 'crear', usuario=usuario, nuevos={'codigo': obj.codigo, 'area_m2': str(obj.area_m2)})
        return _feature_sistema_area(obj)

    if capa_key == 'sys:vias':
        tipo_cod = (atributos or {}).get('tipo') or 'SENDERO'
        tipo = TipoVia.objects.get(codigo=tipo_cod)
        cod = codigo_limpio((atributos or {}).get('codigo') or f'CAMPUS-V{Via.objects.count() + 1:03d}', prefijo='VIA')
        obj = Via(
            codigo=cod,
            tipo_via=tipo,
            nombre=str((atributos or {}).get('nombre', '')),
            superficie=str((atributos or {}).get('superficie', '')),
            techado=bool((atributos or {}).get('techado', False)),
            accesible=bool((atributos or {}).get('accesible', True)),
            geom=geom,
            grupo=grupo,
        )
        obj.full_clean()
        obj.save()
        registrar_cambio(capa_key, obj.codigo, 'crear', usuario=usuario, nuevos={'codigo': obj.codigo, 'longitud_m': str(obj.longitud_m)})
        return _feature_sistema_via(obj)

    if capa_key == 'sys:ambientes':
        from apps.geodatos.services import sede_por_ubicacion
        tipo_cod = (atributos or {}).get('tipo') or 'OFICINA'
        tipo = TipoAmbiente.objects.filter(codigo=tipo_cod).first() or TipoAmbiente.objects.first()
        cod_base = codigo_limpio((atributos or {}).get('codigo') or f'AMB-SIG-{Ambiente.objects.count() + 1}', prefijo='AMB')
        cod = cod_base
        n = 1
        while Ambiente.objects.filter(codigo=cod).exists():
            cod = f'{cod_base[:54]}-{n}'
            n += 1
        ed = Edificio.objects.filter(geom__intersects=geom).first()
        sede = ed.sede if (ed and ed.sede) else sede_por_ubicacion(geom)
        obj = Ambiente(
            codigo=cod,
            nombre=str((atributos or {}).get('nombre') or cod)[:180],
            tipo_ambiente=tipo,
            edificio=ed,
            sede=sede,
            piso=int((atributos or {}).get('piso') or 0),
            publicado=bool((atributos or {}).get('publicado', False)),
            geom=geom,
            grupo=grupo,
        )
        obj.full_clean()
        obj.save()
        registrar_cambio(capa_key, obj.codigo, 'crear', usuario=usuario, nuevos={'codigo': obj.codigo, 'nombre': obj.nombre})
        return _feature_sistema_ambiente(obj)

    if capa_key == 'sys:edificios':
        _exigir_permiso_edicion(usuario, requiere_admin=True)
        from django.contrib.gis.geos import MultiPolygon
        from apps.geodatos.services import sede_por_ubicacion
        if geom.geom_type == 'Polygon':
            geom = MultiPolygon(geom, srid=4326)
        cod_base = codigo_limpio((atributos or {}).get('codigo') or f'EDF-SIG-{Edificio.objects.count() + 1}', prefijo='EDF')
        cod = cod_base
        n = 1
        while Edificio.objects.filter(codigo=cod).exists():
            cod = f'{cod_base[:54]}-{n}'
            n += 1
        sede = sede_por_ubicacion(geom)
        obj = Edificio(
            codigo=cod,
            nombre=str((atributos or {}).get('nombre') or cod)[:180],
            sede=sede,
            uso=normalizar_uso((atributos or {}).get('uso') or 'administrativo'),
            pisos=max(1, int((atributos or {}).get('pisos') or 1)),
            geom=geom,
            grupo=grupo,
        )
        obj.full_clean()
        obj.save()
        registrar_cambio(capa_key, obj.codigo, 'crear', usuario=usuario, nuevos={'codigo': obj.codigo, 'nombre': obj.nombre})
        return _feature_sistema_edificio(obj)

    codigo = capa_key.split(':', 1)[1]
    capa = Capa.objects.get(codigo=codigo)
    _exigir_permiso_edicion(usuario, grupo_id=capa.grupo_id)
    ent = Entidad(
        capa=capa,
        geom=geom,
        atributos=atributos or {},
        grupo=grupo if not getattr(usuario, 'is_superuser', False) else capa.grupo,
        creado_por=usuario,
    )
    ent.full_clean()
    ent.save()
    registrar_cambio(capa_key, f'#{ent.id}', 'crear', usuario=usuario, nuevos={'atributos': ent.atributos})
    return _feature_dinamica(ent)


@transaction.atomic
def actualizar_entidad_geometria(capa_key, entidad_id, geometry_dict, usuario):
    """Mueve o actualiza vértices de una entidad y registra historial (RF-13 / RF-16)."""
    geom = GEOSGeometry(json.dumps(geometry_dict), srid=4326)
    modelos = {
        'sys:ambientes': (Ambiente, _feature_sistema_ambiente),
        'sys:edificios': (Edificio, _feature_sistema_edificio),
        'sys:puntos': (PuntoInteres, _feature_sistema_punto),
        'sys:areas': (Area, _feature_sistema_area),
        'sys:vias': (Via, _feature_sistema_via),
    }
    if capa_key in modelos:
        modelo, serializador = modelos[capa_key]
        obj = modelo.objects.get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id)
        if capa_key in ('sys:edificios', 'sys:areas') and geom.geom_type == 'Polygon':
            from django.contrib.gis.geos import MultiPolygon
            geom = MultiPolygon(geom, srid=4326)
        ant = {'wkt': obj.geom.wkt if obj.geom else None}
        obj.geom = geom
        obj.full_clean()
        obj.save()
        registrar_cambio(capa_key, obj.codigo, 'editar', usuario=usuario, anteriores=ant, nuevos={'wkt': obj.geom.wkt})
        return serializador(obj)

    codigo = capa_key.split(':', 1)[1]
    ent = Entidad.objects.select_related('capa').get(pk=entidad_id, capa__codigo=codigo)
    _exigir_permiso_edicion(usuario, grupo_id=ent.grupo_id or ent.capa.grupo_id)
    ant = {'wkt': ent.geom.wkt}
    ent.geom = geom
    ent.full_clean()
    ent.save()
    registrar_cambio(capa_key, f'#{ent.id}', 'editar', usuario=usuario, anteriores=ant, nuevos={'wkt': ent.geom.wkt})
    return _feature_dinamica(ent)


@transaction.atomic
def eliminar_entidad_de_capa(capa_key, entidad_id, usuario):
    """Elimina una entidad con verificación de permisos y registro en historial (RF-13 / RF-16)."""
    modelos = {
        'sys:ambientes': Ambiente,
        'sys:edificios': Edificio,
        'sys:puntos': PuntoInteres,
        'sys:areas': Area,
        'sys:vias': Via,
    }
    if capa_key in modelos:
        obj = modelos[capa_key].objects.get(pk=entidad_id)
        _exigir_permiso_edicion(usuario, grupo_id=obj.grupo_id, requiere_admin=(capa_key in ('sys:ambientes', 'sys:edificios')))
        ref = obj.codigo
        obj.delete()
        registrar_cambio(capa_key, ref, 'eliminar', usuario=usuario)
        return

    codigo = capa_key.split(':', 1)[1]
    ent = Entidad.objects.select_related('capa').get(pk=entidad_id, capa__codigo=codigo)
    _exigir_permiso_edicion(usuario, grupo_id=ent.grupo_id or ent.capa.grupo_id)
    ant = dict(ent.atributos or {})
    ent.delete()
    registrar_cambio(capa_key, f'#{entidad_id}', 'eliminar', usuario=usuario, anteriores=ant)
