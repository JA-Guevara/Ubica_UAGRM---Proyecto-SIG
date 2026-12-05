import json
import unicodedata

from django.db.models import Count, F, Func, Q, Subquery, TextField, Value

from apps.geodatos.models import Ambiente, Edificio


def _entidades_publicadas(sede=None):
    queryset = (
        Ambiente.objects.filter(publicado=True)
        .select_related(
            "tipo_ambiente",
            "unidad",
            "edificio",
            "sede",
            "edificio__sede",
        )
    )
    if sede:
        queryset = queryset.filter(sede__codigo=sede)
    return queryset


def ambientes_publicados(sede=None):
    return _entidades_publicadas(sede)


def edificios_con_publicados():
    ambiente_edificios = (
        Ambiente.objects.filter(publicado=True, edificio__isnull=False)
        .values("edificio_id")
        .distinct()
    )
    return (
        Edificio.objects.filter(
            pk__in=Subquery(ambiente_edificios.values("edificio_id"))
        )
        .select_related("sede")
        .annotate(
            ambientes_publicados_count=Count(
                "ambiente",
                filter=Q(ambiente__publicado=True),
            )
        )
        .order_by("nombre")
    )


def _texto_redondeado(value):
    return round(float(value), 6)


def ambiente_a_dict(ambiente):
    return {
        "type": "Feature",
        "id": ambiente.codigo,
        "geometry": {
            "type": "Point",
            "coordinates": [
                _texto_redondeado(ambiente.geom.x),
                _texto_redondeado(ambiente.geom.y),
            ],
        },
        "properties": {
            "codigo": ambiente.codigo,
            "nombre": ambiente.nombre,
            "alias": list(ambiente.alias or []),
            "tipo": {
                "codigo": ambiente.tipo_ambiente.codigo,
                "nombre": ambiente.tipo_ambiente.nombre,
                "categoria": ambiente.tipo_ambiente.categoria,
                "color": ambiente.tipo_ambiente.color,
            },
            "unidad": {
                "codigo": ambiente.unidad.codigo if ambiente.unidad else "",
                "sigla": ambiente.unidad.sigla if ambiente.unidad else "",
                "nombre": ambiente.unidad.nombre if ambiente.unidad else "",
            },
            "edificio": {
                "codigo": ambiente.edificio.codigo if ambiente.edificio else "",
                "nombre": ambiente.edificio.nombre if ambiente.edificio else "",
                "alias": list(ambiente.edificio.alias or []) if ambiente.edificio else [],
            },
            "sede": {
                "codigo": ambiente.sede.codigo if ambiente.sede else "",
                "nombre": ambiente.sede.nombre if ambiente.sede else "",
            },
            "piso": ambiente.piso,
            "piso_texto": ambiente.piso_texto(),
            "horario": ambiente.horario,
            "telefono": ambiente.telefono,
            "servicios": list(ambiente.servicios or []),
            "url_ficha": f"/oficina/{ambiente.codigo}/",
        },
    }


def _coordenadas_redondeadas(coordenadas):
    if isinstance(coordenadas, (list, tuple)):
        return [
            _coordenadas_redondeadas(valor)
            if isinstance(valor, (list, tuple))
            else _texto_redondeado(valor)
            for valor in coordenadas
        ]
    return _texto_redondeado(coordenadas)


def edificio_a_dict(edificio, ambientes_publicados_count=None):
    if ambientes_publicados_count is None:
        ambientes_publicados_count = getattr(
            edificio,
            "ambientes_publicados_count",
            0,
        )

    if edificio.geom:
        geometry = json.loads(edificio.geom.geojson)
        geometry["coordinates"] = _coordenadas_redondeadas(
            geometry["coordinates"]
        )
    else:
        geometry = None
    return {
        "type": "Feature",
        "id": edificio.codigo,
        "geometry": geometry,
        "properties": {
            "codigo": edificio.codigo,
            "nombre": edificio.nombre,
            "alias": list(edificio.alias or []),
            "uso": edificio.uso,
            "pisos": edificio.pisos,
            "area_m2": float(edificio.area_m2) if edificio.area_m2 is not None else None,
            "sede": edificio.sede.codigo if edificio.sede else "",
            "ambientes_publicados": ambientes_publicados_count,
        },
    }


def buscar(q):
    q = (q or "").strip()
    if len(q) < 2:
        return None

    alias_texto = Func(
        F("alias"),
        Value(" "),
        function="array_to_string",
        output_field=TextField(),
    )
    servicios_texto = Func(
        F("servicios"),
        Value(" "),
        function="array_to_string",
        output_field=TextField(),
    )

    coincidencias = (
        Ambiente.objects.filter(publicado=True)
        .select_related(
            "tipo_ambiente",
            "unidad",
            "edificio",
            "sede",
            "edificio__sede",
        )
        .annotate(
            alias_texto=alias_texto,
            servicios_texto=servicios_texto,
        )
        .filter(
            Q(nombre__unaccent__icontains=q)
            | Q(alias_texto__unaccent__icontains=q)
            | Q(unidad__nombre__unaccent__icontains=q)
            | Q(unidad__sigla__unaccent__icontains=q)
            | Q(servicios_texto__unaccent__icontains=q)
            | Q(edificio__nombre__unaccent__icontains=q)
        )
        .order_by("nombre")[:20]
    )

    resultados = []
    for ambiente in coincidencias:
        coincide_en = _coincide_en(ambiente, q)
        unidad_nombre = ambiente.unidad.nombre if ambiente.unidad else ""
        edificio_alias = (
            list(ambiente.edificio.alias or [])[0]
            if ambiente.edificio and ambiente.edificio.alias
            else (ambiente.edificio.nombre if ambiente.edificio else "")
        )
        partes_subtitulo = [
            unidad_nombre or (ambiente.unidad.sigla if ambiente.unidad else ""),
            edificio_alias,
            ambiente.piso_texto(),
        ]
        subtitulo = " · ".join(parte for parte in partes_subtitulo if parte)
        resultados.append(
            {
                "codigo": ambiente.codigo,
                "nombre": ambiente.nombre,
                "subtitulo": subtitulo,
                "categoria": ambiente.tipo_ambiente.categoria,
                "color": ambiente.tipo_ambiente.color,
                "lat": _texto_redondeado(ambiente.geom.y),
                "lon": _texto_redondeado(ambiente.geom.x),
                "url_ficha": f"/oficina/{ambiente.codigo}/",
                "coincide_en": coincide_en,
            }
        )
    return resultados


def _coincide_en(ambiente, q):
    normalizado = _sin_tildes(q).lower()
    nombre = _sin_tildes(ambiente.nombre or "").lower()
    alias = _sin_tildes(" ".join(ambiente.alias or [])).lower()
    unidad = _sin_tildes(" ".join(
        [
            ambiente.unidad.nombre if ambiente.unidad else "",
            ambiente.unidad.sigla if ambiente.unidad else "",
        ]
    )).lower()
    servicios = _sin_tildes(" ".join(ambiente.servicios or [])).lower()
    edificio_nombre = _sin_tildes(
        ambiente.edificio.nombre if ambiente.edificio else ""
    ).lower()
    edificio_alias = _sin_tildes(" ".join(
        ambiente.edificio.alias or []
    )).lower() if ambiente.edificio else ""

    if normalizado in nombre:
        return "nombre"
    if normalizado in alias:
        return "alias"
    if normalizado in unidad:
        return "unidad"
    if normalizado in servicios:
        return "servicios"
    if normalizado in edificio_nombre.lower() or normalizado in edificio_alias:
        return "edificio"
    return "nombre"


def _sin_tildes(texto):
    return "".join(
        caracter
        for caracter in unicodedata.normalize("NFD", texto)
        if unicodedata.category(caracter) != "Mn"
    )
