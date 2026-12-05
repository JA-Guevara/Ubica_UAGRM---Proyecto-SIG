"""Vistas del Visor SIG, Layout imprimible, OpenAPI y endpoints REST/GeoJSON."""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import GEOSGeometry, GeometryCollection, Point
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from apps.geodatos.models import Ambiente, Area, Edificio, Grupo, PuntoInteres, Sede, Via

from .consultas import (
    _exigir_permiso_edicion,
    _grupo_usuario,
    actualizar_entidad_geometria,
    buffer_y_cercana,
    busqueda_global,
    crear_capa_desde_seleccion,
    crear_entidad_en_capa,
    editar_entidad_atributos,
    eliminar_entidad_de_capa,
    listar_capas,
    obtener_capa_meta,
    obtener_features,
    seleccionar_por_atributos,
    seleccionar_por_ubicacion,
    valores_unicos,
)
from .geoprocesos import (
    auditar_topologia,
    estadisticas_capa,
    geoproceso_buffer,
    geoproceso_centroides,
    geoproceso_interseccion,
    geoproceso_union_espacial,
    reparar_topologia,
    transformar_coordenada,
)
from .models import Capa, HistorialCambio, validar_esquema_campos
from .openapi import generar_esquema_openapi
from .plantillas import PLANTILLAS_CAPA
from .redes import calcular_ruta_peatonal
from .services import (
    codigo_limpio,
    exportar_csv_bytes,
    exportar_geojson_bytes,
    exportar_shapefile_zip_bytes,
    importar_archivo_capa,
    registrar_cambio,
)


def _json(datos, status=200):
    return JsonResponse(datos, status=status, json_dumps_params={'ensure_ascii': False})


def _cuerpo_json(request):
    try:
        return json.loads((request.body or b'{}').decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError('El cuerpo de la petición debe ser JSON válido.') from exc


def _mensaje_error(exc):
    if hasattr(exc, 'message_dict'):
        partes = []
        for campo, msgs in exc.message_dict.items():
            partes.append(f'{campo}: {" ".join(str(m) for m in msgs)}' if campo != '__all__' else ' '.join(str(m) for m in msgs))
        return ' | '.join(partes)
    if hasattr(exc, 'messages'):
        return ' '.join(str(m) for m in exc.messages)
    return str(exc)


def _resumen_infraestructura():
    area_edificios = Edificio.objects.aggregate(total=Sum('area_m2'))['total'] or 0
    area_zonas = Area.objects.filter(publicado=True).aggregate(total=Sum('area_m2'))['total'] or 0
    long_vias = Via.objects.filter(publicado=True).aggregate(total=Sum('longitud_m'))['total'] or 0
    filas = [
        {'capa': 'Edificios', 'geometria': 'Polígono', 'cantidad': Edificio.objects.count(), 'medida': f'{float(area_edificios):,.2f} m²'},
        {'capa': 'Oficinas y ambientes', 'geometria': 'Punto', 'cantidad': Ambiente.objects.filter(publicado=True).count(), 'medida': '—'},
        {'capa': 'Puntos de interés', 'geometria': 'Punto', 'cantidad': PuntoInteres.objects.filter(publicado=True).count(), 'medida': '—'},
        {'capa': 'Áreas, canchas y parqueos', 'geometria': 'Polígono', 'cantidad': Area.objects.filter(publicado=True).count(), 'medida': f'{float(area_zonas):,.2f} m²'},
        {'capa': 'Senderos y vías', 'geometria': 'Línea', 'cantidad': Via.objects.filter(publicado=True).count(), 'medida': f'{float(long_vias):,.2f} m'},
    ]
    for capa in Capa.objects.filter(publicada=True):
        ents = capa.entidades.all()
        if capa.tipo_geometria == 'Polygon':
            tot = ents.aggregate(total=Sum('area_m2'))['total'] or 0
            med = f'{float(tot):,.2f} m²'
        elif capa.tipo_geometria == 'LineString':
            tot = ents.aggregate(total=Sum('longitud_m'))['total'] or 0
            med = f'{float(tot):,.2f} m'
        else:
            med = '—'
        filas.append({
            'capa': capa.nombre,
            'geometria': capa.get_tipo_geometria_display(),
            'cantidad': ents.count(),
            'medida': med,
        })
    return filas


@ensure_csrf_cookie
@require_GET
def visor(request):
    """Visor SIG web estilo ArcMap en /visor/ (RF-01..RF-24)."""
    capas = listar_capas(usuario=request.user)
    puede_editar = bool(request.user.is_authenticated and request.user.is_active and request.user.is_staff)
    return render(
        request,
        'capas/visor.html',
        {
            'capas': capas,
            'plantillas': PLANTILLAS_CAPA,
            'puede_editar': puede_editar,
            'es_administrador': bool(request.user.is_authenticated and request.user.is_superuser),
            'grupo_usuario': _grupo_usuario(request.user),
            'campus_uagrm_geojson': _campus_uagrm_geojson(),
        },
    )


def _campus_oficial_geojson():
    """Lee el polígono oficial OSM del Campus Universitario UAGRM (45.52 ha) si está disponible."""
    ruta = Path(settings.BASE_DIR) / 'data' / 'vicerrectorado' / 'campus_uagrm.geojson'
    if not ruta.exists():
        return None
    try:
        fc = json.loads(ruta.read_text(encoding='utf-8'))
        features = fc.get('features') or []
        return features[0] if features else None
    except Exception:
        return None


def _sede_en_santacruz_uagrm(geoms):
    """Indica si las geometrías de una sede corresponden al campus real de Santa Cruz."""
    if not geoms:
        return True
    try:
        c = geoms[0].centroid
        return -63.23 <= c.x <= -63.16 and -17.81 <= c.y <= -17.74
    except Exception:
        return False


def _campus_uagrm_geojson():
    """Genera perímetros institucionales UAGRM priorizando el límite oficial completo de 45.52 ha."""
    features = []
    campus_osm = _campus_oficial_geojson()
    campus_emitido = False

    for sede in Sede.objects.all().order_by('codigo'):
        geoms = [e.geom for e in Edificio.objects.filter(sede=sede, geom__isnull=False)]
        geoms.extend(a.geom for a in Area.objects.filter(sede=sede, publicado=True, geom__isnull=False))
        if not geoms:
            geoms.extend(amb.geom for amb in Ambiente.objects.filter(sede=sede, publicado=True, geom__isnull=False))

        if sede.codigo == 'CAMPUS' and campus_osm and _sede_en_santacruz_uagrm(geoms):
            geom_dict = campus_osm.get('geometry')
            area_m2 = 455200.0
            try:
                g = GEOSGeometry(json.dumps(geom_dict), srid=4326)
                area_m2 = round(float(g.transform(32720, clone=True).area), 2)
            except Exception:
                pass
            features.append({
                'type': 'Feature',
                'id': 'CAMPUS',
                'geometry': geom_dict,
                'properties': {
                    'codigo': 'CAMPUS',
                    'nombre': 'Universidad Autónoma Gabriel René Moreno · Campus Universitario y Central',
                    'sede': sede.nombre,
                    'area_m2': area_m2,
                    'area_ha': round(area_m2 / 10000.0, 2),
                    'fuente': 'OpenStreetMap (rel. 3366971) + PostGIS UAGRM',
                },
            })
            campus_emitido = True
            continue

        if not geoms:
            continue
        try:
            union_m = GeometryCollection([g.transform(32720, clone=True) for g in geoms], srid=32720).unary_union
            perimetro_m = union_m.convex_hull.buffer(22).simplify(1.2, preserve_topology=True)
            area_m2 = round(float(perimetro_m.area), 2)
            perimetro_wgs = perimetro_m.transform(4326, clone=True)
        except Exception:
            union_wgs = GeometryCollection(geoms, srid=4326).unary_union
            perimetro_wgs = union_wgs.convex_hull.buffer(0.0002)
            area_m2 = 0.0
        features.append({
            'type': 'Feature',
            'id': sede.codigo,
            'geometry': json.loads(perimetro_wgs.geojson),
            'properties': {
                'codigo': sede.codigo,
                'nombre': f'Universidad UAGRM · {sede.nombre}',
                'sede': sede.nombre,
                'area_m2': area_m2,
                'area_ha': round(area_m2 / 10000.0, 2),
                'fuente': 'PostGIS UbicaUAGRM',
            },
        })

    if not campus_emitido and campus_osm and not features:
        geom_dict = campus_osm.get('geometry')
        features.append({
            'type': 'Feature',
            'id': 'CAMPUS',
            'geometry': geom_dict,
            'properties': {
                'codigo': 'CAMPUS',
                'nombre': 'Universidad Autónoma Gabriel René Moreno · Campus Universitario y Central',
                'sede': 'Campus Universitario',
                'area_m2': 455200.0,
                'area_ha': 45.52,
                'fuente': 'OpenStreetMap (rel. 3366971)',
            },
        })
    return {'type': 'FeatureCollection', 'features': features}


@require_GET
def api_sig_campus(request):
    """GeoJSON oficial del perímetro del Campus UAGRM y sus sedes."""
    return _json(_campus_uagrm_geojson())


@require_GET
def visor_layout(request):
    """Vista de impresión cartográfica / exportación a PDF (RF-25 / RF-26)."""
    titulo = request.GET.get('titulo', '').strip() or 'Plano Digital Universitario · UAGRM (Vicerrectorado · Capa 5)'
    autores = request.GET.get('autores', '').strip() or 'Grupo 5 · Vicerrectorado (2) · INF442-SA'
    capas_param = [c for c in (request.GET.get('capas') or '').split(',') if c.strip()]
    capas = listar_capas(usuario=request.user)
    if capas_param:
        activas = [c for c in capas if c['key'] in capas_param]
    else:
        activas = capas
    return render(
        request,
        'capas/layout.html',
        {
            'titulo': titulo,
            'autores': autores,
            'fecha': timezone.localdate(),
            'capas_activas': activas,
            'infraestructura': _resumen_infraestructura(),
            'campus_uagrm_geojson': _campus_uagrm_geojson(),
            'bbox': request.GET.get('bbox', ''),
        },
    )


@require_GET
def api_schema(request):
    """Devuelve especificación OpenAPI 3.0.3 JSON (RF-32)."""
    base_url = request.build_absolute_uri('/').rstrip('/')
    return _json(generar_esquema_openapi(base_url=base_url))


@require_GET
def api_docs(request):
    """Documentación interactiva de la API REST/GeoJSON (RF-32)."""
    esquema = generar_esquema_openapi(base_url=request.build_absolute_uri('/').rstrip('/'))
    return render(request, 'capas/api_docs.html', {'esquema': esquema})


@require_GET
def api_sig_capas(request):
    capas = listar_capas(usuario=request.user)
    return _json({'capas': capas, 'plantillas': PLANTILLAS_CAPA})


@require_POST
def api_sig_capa_crear(request):
    try:
        _exigir_permiso_edicion(request.user, requiere_admin=True)
        datos = _cuerpo_json(request)
        plantilla_key = datos.get('plantilla')
        if plantilla_key:
            if plantilla_key not in PLANTILLAS_CAPA:
                raise ValidationError('Plantilla no encontrada.')
            base = PLANTILLAS_CAPA[plantilla_key]
            nombre = datos.get('nombre') or base['nombre']
            tipo_geometria = base['tipo_geometria']
            campos = datos.get('campos') or base['campos']
            simbologia = datos.get('simbologia') or base['simbologia']
            descripcion = datos.get('descripcion') or base['descripcion']
        else:
            nombre = (datos.get('nombre') or '').strip()
            if not nombre:
                raise ValidationError('El nombre de la capa es obligatorio.')
            tipo_geometria = datos.get('tipo_geometria') or 'Point'
            campos = datos.get('campos') or []
            simbologia = datos.get('simbologia') or {}
            descripcion = datos.get('descripcion') or ''

        base_cod = codigo_limpio(datos.get('codigo') or nombre, prefijo='CAPA')
        cod = base_cod
        n = 1
        while Capa.objects.filter(codigo=cod).exists():
            cod = f'{base_cod[:55]}-{n}'
            n += 1

        grupo = None
        if datos.get('grupo_id'):
            grupo = Grupo.objects.filter(pk=datos['grupo_id']).first()

        capa = Capa(
            codigo=cod,
            nombre=nombre[:180],
            descripcion=descripcion,
            tipo_geometria=tipo_geometria,
            campos=campos,
            simbologia=simbologia,
            orden=100 + Capa.objects.count() * 10,
            visible=bool(datos.get('visible', True)),
            publicada=bool(datos.get('publicada', True)),
            grupo=grupo,
            creado_por=request.user,
        )
        capa.full_clean()
        capa.save()
        registrar_cambio(f'cap:{capa.codigo}', capa.codigo, 'crear', usuario=request.user, nuevos={'nombre': capa.nombre, 'tipo': capa.tipo_geometria})
        return _json({'capa': obtener_capa_meta(f'cap:{capa.codigo}', usuario=request.user)}, status=201)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_capa_importar(request):
    try:
        _exigir_permiso_edicion(request.user, requiere_admin=True)
        archivo = request.FILES.get('archivo')
        if not archivo:
            raise ValidationError('Debes adjuntar un archivo vectorial (.gpkg, .geojson, .zip, .kml, .kmz o .csv).')
        nombre = (request.POST.get('nombre') or '').strip() or None
        codigo = (request.POST.get('codigo') or '').strip() or None
        srid_csv = int(request.POST.get('srid') or 4326)
        grupo_id = request.POST.get('grupo_id')
        grupo = Grupo.objects.filter(pk=grupo_id).first() if grupo_id else None
        capa_destino = (request.POST.get('capa_destino') or '').strip() or None
        publicar = str(request.POST.get('publicar', '1')).strip().lower() not in ('0', 'false', 'no')
        capa_key, total = importar_archivo_capa(
            archivo,
            nombre=nombre,
            codigo=codigo,
            usuario=request.user,
            grupo=grupo,
            srid_csv=srid_csv,
            capa_origen=(request.POST.get('capa') or '').strip() or None,
            capa_destino=capa_destino,
            publicar=publicar,
        )
        status_code = 200 if capa_destino else 201
        return _json({'capa': obtener_capa_meta(capa_key, usuario=request.user), 'importadas': total, 'anexadas': bool(capa_destino)}, status=status_code)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_capa_propiedades(request, capa_key):
    try:
        _exigir_permiso_edicion(request.user, requiere_admin=True)
        if not capa_key.startswith('cap:'):
            raise ValidationError('Las capas del núcleo tienen esquema fijo; edita sus atributos en las herramientas de Visor o Oficinas.')
        codigo = capa_key.split(':', 1)[1]
        capa = Capa.objects.get(codigo=codigo)
        datos = _cuerpo_json(request)
        if 'nombre' in datos and str(datos['nombre']).strip():
            capa.nombre = str(datos['nombre']).strip()[:180]
        if 'descripcion' in datos:
            capa.descripcion = str(datos['descripcion'] or '')
        if 'orden' in datos:
            capa.orden = int(datos['orden'])
        if 'visible' in datos:
            capa.visible = bool(datos['visible'])
        if 'publicada' in datos:
            capa.publicada = bool(datos['publicada'])
        if 'campos' in datos:
            capa.campos = validar_esquema_campos(datos['campos'])
        if 'simbologia' in datos and isinstance(datos['simbologia'], dict):
            capa.simbologia = {**(capa.simbologia or {}), **datos['simbologia']}
        capa.full_clean()
        capa.save()
        registrar_cambio(capa_key, capa.codigo, 'editar', usuario=request.user, nuevos={'nombre': capa.nombre, 'orden': capa.orden, 'publicada': capa.publicada})
        return _json({'capa': obtener_capa_meta(capa_key, usuario=request.user)})
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (Capa.DoesNotExist, ValidationError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_capa_eliminar(request, capa_key):
    try:
        _exigir_permiso_edicion(request.user, requiere_admin=True)
        if not capa_key.startswith('cap:'):
            raise ValidationError('No se pueden eliminar capas base institucionales desde el visor.')
        codigo = capa_key.split(':', 1)[1]
        capa = Capa.objects.get(codigo=codigo)
        nombre = capa.nombre
        capa.delete()
        registrar_cambio(capa_key, codigo, 'eliminar', usuario=request.user, anteriores={'nombre': nombre})
        return _json({'eliminada': capa_key})
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (Capa.DoesNotExist, ValidationError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_GET
def api_sig_capa_geojson(request, capa_key):
    try:
        ids_param = request.GET.get('ids', '').strip()
        ids = [int(x) for x in ids_param.split(',') if x.strip().isdigit()] if ids_param else None
        meta = obtener_capa_meta(capa_key, usuario=request.user)
        features = obtener_features(capa_key, ids=ids, usuario=request.user)
        return _json({
            'type': 'FeatureCollection',
            'capa': meta,
            'total': len(features),
            'features': features,
        })
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_GET
def api_sig_capa_valores(request, capa_key):
    try:
        campo = request.GET.get('campo', '').strip()
        if not campo:
            raise ValidationError('Indica el parámetro campo.')
        return _json({'campo': campo, 'valores': valores_unicos(capa_key, campo, usuario=request.user)})
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_GET
def api_sig_capa_exportar(request, capa_key, formato):
    try:
        ids_param = request.GET.get('ids', '').strip()
        ids = [int(x) for x in ids_param.split(',') if x.strip().isdigit()] if ids_param else None
        meta = obtener_capa_meta(capa_key, usuario=request.user)
        features = obtener_features(capa_key, ids=ids, usuario=request.user)
        nombre = meta['codigo'].lower()
        if formato == 'geojson':
            contenido = exportar_geojson_bytes(meta, features)
            resp = HttpResponse(contenido, content_type='application/geo+json; charset=utf-8')
            resp['Content-Disposition'] = f'attachment; filename="{nombre}.geojson"'
            return resp
        if formato == 'csv':
            contenido = exportar_csv_bytes(meta, features)
            resp = HttpResponse(contenido, content_type='text/csv; charset=utf-8')
            resp['Content-Disposition'] = f'attachment; filename="{nombre}.csv"'
            return resp
        if formato == 'shp':
            contenido = exportar_shapefile_zip_bytes(meta, features)
            resp = HttpResponse(contenido, content_type='application/zip')
            resp['Content-Disposition'] = f'attachment; filename="{nombre}_shp.zip"'
            return resp
        raise ValidationError('Formato de exportación no válido (usa geojson, csv o shp).')
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_entidad_crear(request, capa_key):
    try:
        datos = _cuerpo_json(request)
        geometry = datos.get('geometry')
        if not geometry and 'lat' in datos and 'lon' in datos:
            pt = Point(float(datos['lon']), float(datos['lat']), srid=4326)
            geometry = json.loads(pt.geojson)
        if not geometry:
            raise ValidationError('Debes enviar geometry o coordenadas lat/lon.')
        feature = crear_entidad_en_capa(capa_key, geometry, datos.get('atributos') or {}, request.user)
        return _json({'feature': feature}, status=201)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, ValueError, KeyError, Exception) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_entidad_editar(request, capa_key, entidad_id):
    try:
        datos = _cuerpo_json(request)
        feature = None
        if 'atributos' in datos and datos['atributos']:
            feature = editar_entidad_atributos(capa_key, entidad_id, datos['atributos'], request.user)
        if 'geometry' in datos and datos['geometry']:
            feature = actualizar_entidad_geometria(capa_key, entidad_id, datos['geometry'], request.user)
        if feature is None:
            raise ValidationError('Debes enviar atributos o geometry para actualizar.')
        return _json({'feature': feature})
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)
    except Exception as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_entidad_eliminar(request, capa_key, entidad_id):
    try:
        eliminar_entidad_de_capa(capa_key, entidad_id, request.user)
        return _json({'eliminada': entidad_id})
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except Exception as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_GET
def api_sig_historial(request, capa_key):
    try:
        _exigir_permiso_edicion(request.user)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    qs = HistorialCambio.objects.filter(capa_codigo=capa_key)[:50]
    items = [
        {
            'id': h.id,
            'capa': h.capa_codigo,
            'entidad': h.entidad_ref,
            'accion': h.accion,
            'usuario': h.usuario_nombre,
            'fecha': timezone.localtime(h.fecha).strftime('%d/%m/%Y %H:%M'),
            'valores_anteriores': h.valores_anteriores,
            'valores_nuevos': h.valores_nuevos,
        }
        for h in qs
    ]
    return _json({'historial': items})


@require_GET
def api_sig_buscar(request):
    q = (request.GET.get('q') or '').strip()
    if len(q) < 2:
        return _json({'error': {'codigo': 'consulta_corta', 'mensaje': 'Escribe al menos 2 letras para buscar.'}}, status=400)
    resultados = busqueda_global(q, usuario=request.user)
    return _json({'q': q, 'total': len(resultados), 'resultados': resultados})


@require_POST
def api_sig_sel_atributos(request):
    try:
        datos = _cuerpo_json(request)
        res = seleccionar_por_atributos(
            datos['capa'],
            datos.get('reglas') or [],
            logica=datos.get('logica', 'AND'),
            modo=datos.get('modo', 'nueva'),
            seleccion_actual=datos.get('seleccion_actual') or [],
            usuario=request.user,
        )
        return _json(res)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_sel_ubicacion(request):
    try:
        datos = _cuerpo_json(request)
        res = seleccionar_por_ubicacion(
            datos['capa_objetivo'],
            datos['capa_origen'],
            datos['predicado'],
            distancia_m=float(datos.get('distancia_m') or 0),
            ids_origen=datos.get('ids_origen') or None,
            modo=datos.get('modo', 'nueva'),
            seleccion_actual=datos.get('seleccion_actual') or [],
            usuario=request.user,
        )
        return _json(res)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_buffer(request):
    try:
        datos = _cuerpo_json(request)
        res = buffer_y_cercana(
            datos['lat'],
            datos['lon'],
            datos.get('radio_m', 100),
            capas_keys=datos.get('capas') or None,
            usuario=request.user,
        )
        return _json(res)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_capa_seleccion(request):
    try:
        _exigir_permiso_edicion(request.user, requiere_admin=False)
        datos = _cuerpo_json(request)
        capa = crear_capa_desde_seleccion(
            datos.get('nombre', ''),
            datos.get('codigo', ''),
            datos['capa_origen'],
            datos.get('ids') or [],
            usuario=request.user,
        )
        return _json({'capa': obtener_capa_meta(f'cap:{capa.codigo}', usuario=request.user)}, status=201)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_GET
def api_sig_infraestructura(request):
    return _json({'resumen': _resumen_infraestructura()})


@require_GET
def api_sig_capa_estadisticas(request, capa_key):
    try:
        return _json(estadisticas_capa(capa_key, usuario=request.user))
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_geo_buffer(request):
    try:
        datos = _cuerpo_json(request)
        res = geoproceso_buffer(
            datos['capa'],
            datos.get('radio_m', 50),
            ids=datos.get('ids') or None,
            disolver=bool(datos.get('disolver', False)),
            guardar_como=(datos.get('guardar_como') or '').strip() or None,
            publicada=bool(datos.get('publicada', False)),
            usuario=request.user,
        )
        return _json(res, status=201 if res.get('capa_guardada') else 200)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_geo_union(request):
    try:
        datos = _cuerpo_json(request)
        res = geoproceso_union_espacial(
            datos['capa_poligonos'],
            datos['capa_objetivo'],
            ids_poligonos=datos.get('ids_poligonos') or None,
            guardar_como=(datos.get('guardar_como') or '').strip() or None,
            publicada=bool(datos.get('publicada', False)),
            usuario=request.user,
        )
        return _json(res, status=201 if res.get('capa_guardada') else 200)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_geo_interseccion(request):
    try:
        datos = _cuerpo_json(request)
        res = geoproceso_interseccion(
            datos['capa_entrada'],
            datos['capa_mascara'],
            modo=datos.get('modo', 'interseccion'),
            ids_entrada=datos.get('ids_entrada') or None,
            ids_mascara=datos.get('ids_mascara') or None,
            guardar_como=(datos.get('guardar_como') or '').strip() or None,
            publicada=bool(datos.get('publicada', False)),
            usuario=request.user,
        )
        return _json(res, status=201 if res.get('capa_guardada') else 200)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_geo_centroides(request):
    try:
        datos = _cuerpo_json(request)
        res = geoproceso_centroides(
            datos['capa'],
            ids=datos.get('ids') or None,
            guardar_como=(datos.get('guardar_como') or '').strip() or None,
            publicada=bool(datos.get('publicada', False)),
            usuario=request.user,
        )
        return _json(res, status=201 if res.get('capa_guardada') else 200)
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except (ValidationError, KeyError, ValueError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


def api_sig_coord_transformar(request):
    try:
        if request.method == 'POST':
            datos = _cuerpo_json(request)
            x_val = datos.get('x')
            y_val = datos.get('y')
            srid = datos.get('srid', 4326)
        else:
            x_val = request.GET.get('x')
            y_val = request.GET.get('y')
            srid = request.GET.get('srid', 4326)
        return _json(transformar_coordenada(x_val, y_val, srid_origen=srid))
    except (ValidationError, ValueError, TypeError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_GET
def api_sig_topologia_auditar(request):
    try:
        capa_key = (request.GET.get('capa') or '').strip() or None
        return _json(auditar_topologia(capa_key=capa_key, usuario=request.user))
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


@require_POST
def api_sig_topologia_reparar(request):
    try:
        datos = _cuerpo_json(request)
        return _json(reparar_topologia(datos.get('accion', ''), usuario=request.user))
    except PermissionDenied as exc:
        return _json({'error': str(exc)}, status=403)
    except ValidationError as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


def api_sig_ruta(request):
    try:
        if request.method == 'POST':
            datos = _cuerpo_json(request)
            o_lat = datos['origen_lat']
            o_lon = datos['origen_lon']
            d_lat = datos['destino_lat']
            d_lon = datos['destino_lon']
            solo_acc = bool(datos.get('solo_accesibles', False))
        else:
            o_lat = request.GET['origen_lat']
            o_lon = request.GET['origen_lon']
            d_lat = request.GET['destino_lat']
            d_lon = request.GET['destino_lon']
            solo_acc = str(request.GET.get('solo_accesibles', '0')).lower() in ('1', 'true', 'si')
        return _json(
            calcular_ruta_peatonal(o_lat, o_lon, d_lat, d_lon, solo_accesibles=solo_acc, usuario=request.user)
        )
    except (ValidationError, KeyError, ValueError, TypeError) as exc:
        return _json({'error': _mensaje_error(exc)}, status=400)


EJEMPLOS_SIG_DESCARGA = {
    'centros_salud': ('centros_salud_campus_prueba.geojson', 'application/geo+json; charset=utf-8'),
    'areas_verdes': ('areas_verdes_prueba.geojson', 'application/geo+json; charset=utf-8'),
    'extintores_utm': ('extintores_seguridad_utm20s.csv', 'text/csv; charset=utf-8'),
}


@require_GET
def api_sig_ejemplo(request, nombre):
    """Entrega archivos vectoriales de ejemplo listos para probar la importación multi-formato."""
    item = EJEMPLOS_SIG_DESCARGA.get(nombre)
    if not item:
        return _json({'error': 'Archivo de ejemplo no encontrado.'}, status=404)
    archivo_nombre, mime = item
    ruta = Path(settings.BASE_DIR) / 'data' / 'ejemplos' / archivo_nombre
    if not ruta.is_file():
        return _json({'error': 'Archivo de ejemplo no disponible en el servidor.'}, status=404)
    resp = HttpResponse(ruta.read_bytes(), content_type=mime)
    resp['Content-Disposition'] = f'attachment; filename="{archivo_nombre}"'
    return resp
