import re
import unicodedata

from django.contrib.gis.geos import GEOSGeometry
from django.core.exceptions import ValidationError
from django.db import connection


def area_m2(geom):
    """Calcula superficie geodésica en m² usando PostGIS geography."""
    if geom is None or geom.empty:
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT ROUND(ST_Area(ST_Transform(ST_GeomFromText(%s, %s), 4326)::geography)::numeric, 2)',
            [geom.wkt, geom.srid or 4326],
        )
        return cursor.fetchone()[0]


def longitud_m(geom):
    """Calcula longitud geodésica en metros usando PostGIS geography."""
    if geom is None or geom.empty:
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT ROUND(ST_Length(ST_Transform(ST_GeomFromText(%s, %s), 4326)::geography)::numeric, 2)',
            [geom.wkt, geom.srid or 4326],
        )
        return cursor.fetchone()[0]


def centro(geom):
    """Devuelve un punto sobre la superficie del polígono en EPSG:4326."""
    if geom is None or geom.empty:
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT ST_AsText(ST_PointOnSurface(ST_Transform(ST_GeomFromText(%s, %s), 4326)))',
            [geom.wkt, geom.srid or 4326],
        )
        wkt = cursor.fetchone()[0]
    return GEOSGeometry(wkt, srid=4326)


def validar_punto_edificio(geom, edificio, piso):
    """Valida RN4 (distancia <= 10 m al edificio) y RN7 (piso dentro de 0..pisos-1)."""
    if not edificio:
        return
    if geom is not None and edificio.geom is not None:
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT ST_Distance(ST_GeomFromText(%s, 4326)::geography, '
                'ST_GeomFromText(%s, 4326)::geography)',
                [geom.wkt, edificio.geom.wkt],
            )
            distancia = round(cursor.fetchone()[0])
        if distancia > 10:
            raise ValidationError(
                f'La ubicación está a {distancia} m del edificio {edificio.codigo}; '
                'el máximo es 10 m. Mueve el punto dentro o junto al edificio.'
            )
    if piso is not None and (piso < 0 or piso >= edificio.pisos):
        raise ValidationError({
            'piso': (
                f'El edificio {edificio.codigo} tiene {edificio.pisos} piso(s): '
                f'usa un valor entre 0 y {edificio.pisos - 1}.'
            )
        })


def sede_por_ubicacion(geom):
    """Busca la sede cuyo polígono intersecta la geometría indicada."""
    if geom is None or geom.empty:
        return None
    from apps.geodatos.models import Sede

    return Sede.objects.filter(geom__isnull=False, geom__intersects=geom).first()


def normalizar_uso(texto):
    texto = unicodedata.normalize('NFKD', str(texto or '').strip().casefold())
    return ''.join(caracter for caracter in texto if not unicodedata.combining(caracter))


def dividir_lista(texto):
    if not texto:
        return []
    return [elemento.strip() for elemento in re.split(r'[;,]', str(texto)) if elemento.strip()]
