"""Análisis de redes peatonales y cálculo de rutas óptimas sobre senderos/vías del campus."""
import heapq
import math

from django.core.exceptions import ValidationError

from apps.geodatos.models import Via

from .consultas import _es_editor_o_admin


VELOCIDAD_PEATONAL_M_MIN = 75.0  # ~4.5 km/h caminando en campus


def _haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _nodo_key(lon, lat):
    # Precisión ~11 cm para unir intersecciones reales de LineStrings
    return (round(float(lon), 6), round(float(lat), 6))


def _lineas_de_via(geom):
    if geom is None or geom.empty:
        return []
    if geom.geom_type == 'LineString':
        return [list(geom.coords)]
    if geom.geom_type == 'MultiLineString':
        return [list(part.coords) for part in geom]
    return []


def _dijkstra(grafo, inicio, fin):
    cola = [(0.0, inicio)]
    dist = {inicio: 0.0}
    prev = {}
    via_nombre = {}
    while cola:
        d_act, u = heapq.heappop(cola)
        if d_act > dist.get(u, float('inf')):
            continue
        if u == fin:
            break
        for v, peso, nombre_via in grafo.get(u, ()):
            nd = d_act + peso
            if nd < dist.get(v, float('inf')):
                dist[v] = nd
                prev[v] = u
                via_nombre[v] = nombre_via
                heapq.heappush(cola, (nd, v))
    if fin not in dist:
        return None, float('inf'), []
    camino = []
    tramos = []
    cur = fin
    while cur is not None:
        camino.append(cur)
        if cur in via_nombre and via_nombre[cur]:
            tramos.append(via_nombre[cur])
        cur = prev.get(cur)
    camino.reverse()
    tramos.reverse()
    # Deduplicar preservando orden
    tramos_unicos = list(dict.fromkeys(tramos))
    return camino, dist[fin], tramos_unicos


def calcular_ruta_peatonal(origen_lat, origen_lon, destino_lat, destino_lon, solo_accesibles=False, usuario=None):
    """Calcula la ruta peatonal más corta entre A y B usando la red sys:vias o guía geodésica directa."""
    try:
        o_lat = float(origen_lat)
        o_lon = float(origen_lon)
        d_lat = float(destino_lat)
        d_lon = float(destino_lon)
    except (TypeError, ValueError) as exc:
        raise ValidationError('Coordenadas de origen y destino inválidas.') from exc

    if not (-90 <= o_lat <= 90 and -90 <= d_lat <= 90 and -180 <= o_lon <= 180 and -180 <= d_lon <= 180):
        raise ValidationError('Latitud o longitud fuera de rango WGS84.')

    staff = _es_editor_o_admin(usuario)
    qs = Via.objects.select_related('tipo_via').filter(geom__isnull=False)
    if not staff:
        qs = qs.filter(publicado=True)
    if solo_accesibles:
        qs = qs.filter(accesible=True)
    vias = list(qs)

    grafo = {}
    nodos_coords = set()
    for via in vias:
        etiq = via.nombre or via.codigo
        for linea in _lineas_de_via(via.geom):
            for i in range(len(linea) - 1):
                lon1, lat1 = linea[i][0], linea[i][1]
                lon2, lat2 = linea[i + 1][0], linea[i + 1][1]
                u = _nodo_key(lon1, lat1)
                v = _nodo_key(lon2, lat2)
                if u == v:
                    continue
                w = _haversine_m(lat1, lon1, lat2, lon2)
                grafo.setdefault(u, []).append((v, w, etiq))
                grafo.setdefault(v, []).append((u, w, etiq))
                nodos_coords.add(u)
                nodos_coords.add(v)

    dist_directa = _haversine_m(o_lat, o_lon, d_lat, d_lon)

    if nodos_coords and dist_directa > 1.0:
        nodo_o = min(nodos_coords, key=lambda n: _haversine_m(o_lat, o_lon, n[1], n[0]))
        nodo_d = min(nodos_coords, key=lambda n: _haversine_m(d_lat, d_lon, n[1], n[0]))
        d_a_red_o = _haversine_m(o_lat, o_lon, nodo_o[1], nodo_o[0])
        d_a_red_d = _haversine_m(d_lat, d_lon, nodo_d[1], nodo_d[0])

        if d_a_red_o <= 250.0 and d_a_red_d <= 250.0:
            camino_red, dist_red, tramos = _dijkstra(grafo, nodo_o, nodo_d)
            if camino_red is not None:
                total_m = d_a_red_o + dist_red + d_a_red_d
                # Usar red si no obliga a un rodeo desproporcionado (> 3.2x de la línea recta)
                if dist_directa < 15.0 or total_m <= dist_directa * 3.2:
                    coords_ruta = [[round(o_lon, 6), round(o_lat, 6)]]
                    for n in camino_red:
                        pt = [n[0], n[1]]
                        if coords_ruta[-1] != pt:
                            coords_ruta.append(pt)
                    fin_pt = [round(d_lon, 6), round(d_lat, 6)]
                    if coords_ruta[-1] != fin_pt:
                        coords_ruta.append(fin_pt)
                    distancia_final = round(total_m, 1)
                    return {
                        'modo': 'red_peatonal',
                        'distancia_m': distancia_final,
                        'tiempo_min': round(max(0.2, distancia_final / VELOCIDAD_PEATONAL_M_MIN), 1),
                        'tramos_usados': tramos,
                        'total_vias_red': len(vias),
                        'solo_accesibles': bool(solo_accesibles),
                        'geojson': {
                            'type': 'Feature',
                            'geometry': {'type': 'LineString', 'coordinates': coords_ruta},
                            'properties': {
                                'modo': 'red_peatonal',
                                'distancia_m': distancia_final,
                                'tramos': tramos,
                            },
                        },
                    }

    distancia_final = round(dist_directa, 1)
    return {
        'modo': 'geodesica_directa',
        'distancia_m': distancia_final,
        'tiempo_min': round(max(0.2, distancia_final / VELOCIDAD_PEATONAL_M_MIN), 1),
        'tramos_usados': [],
        'total_vias_red': len(vias),
        'solo_accesibles': bool(solo_accesibles),
        'geojson': {
            'type': 'Feature',
            'geometry': {
                'type': 'LineString',
                'coordinates': [[round(o_lon, 6), round(o_lat, 6)], [round(d_lon, 6), round(d_lat, 6)]],
            },
            'properties': {
                'modo': 'geodesica_directa',
                'distancia_m': distancia_final,
            },
        },
    }
