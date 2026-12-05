import io
import json

import segno
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from apps.geodatos.models import Ambiente


def ambiente_detalle(request, codigo):
    ambiente = get_object_or_404(
        Ambiente.objects.select_related(
            "tipo_ambiente",
            "unidad",
            "unidad__padre",
            "edificio",
            "edificio__sede",
            "sede",
            "grupo",
        ),
        codigo=codigo,
        publicado=True,
    )

    edificio_nombre = ""
    if ambiente.edificio:
        edificio_nombre = (
            ambiente.edificio.alias[0]
            if ambiente.edificio.alias
            else ambiente.edificio.nombre
        )

    edificio_geojson = None
    if ambiente.edificio and ambiente.edificio.geom:
        edificio_geojson = {
            "type": "Feature",
            "geometry": json.loads(ambiente.edificio.geom.geojson),
            "properties": {"codigo": ambiente.edificio.codigo, "nombre": edificio_nombre},
        }

    unidad = ambiente.unidad
    unidad_padre = unidad.padre if unidad else None
    contexto = {
        "ambiente": {
            "codigo": ambiente.codigo,
            "nombre": ambiente.nombre,
            "unidad": unidad.nombre if unidad else "",
            "unidad_padre": unidad_padre.nombre if unidad_padre else "",
            "edificio": edificio_nombre,
            "edificio_codigo": ambiente.edificio.codigo if ambiente.edificio else "",
            "sede": ambiente.sede.nombre if ambiente.sede else "",
            "piso_texto": ambiente.piso_texto(),
            "horario": ambiente.horario,
            "telefono": ambiente.telefono,
            "encargado": ambiente.encargado,
            "referencia": ambiente.referencia,
            "servicios": list(ambiente.servicios or []),
            "descripcion": ambiente.descripcion,
            "verificado_en": (
                ambiente.verificado_en.isoformat()
                if ambiente.verificado_en
                else None
            ),
            "lat": round(float(ambiente.geom.y), 6),
            "lon": round(float(ambiente.geom.x), 6),
            "grupo": ambiente.grupo.tema if ambiente.grupo else "",
        },
        "url_qr": f"/oficina/{ambiente.codigo}/qr.svg",
        "url_qr_descarga": f"/oficina/{ambiente.codigo}/qr.svg?descargar=1",
        "url_mapa": f"/?ambiente={ambiente.codigo}",
        "url_absoluta": request.build_absolute_uri(
            f"/oficina/{ambiente.codigo}/"
        ),
        "edificio_geojson": edificio_geojson,
    }
    return render(request, "portal/ficha.html", contexto)


def ambiente_qr(request, codigo):
    get_object_or_404(Ambiente, codigo=codigo, publicado=True)
    url = request.build_absolute_uri(f"/oficina/{codigo}/")
    qr = segno.make(url)
    salida = io.BytesIO()
    qr.save(salida, kind="svg", xmldecl=False)

    respuesta = HttpResponse(
        salida.getvalue(),
        content_type="image/svg+xml",
    )
    if request.GET.get("descargar") == "1":
        respuesta["Content-Disposition"] = (
            f'attachment; filename="QR-{codigo}.svg"'
        )
    return respuesta
