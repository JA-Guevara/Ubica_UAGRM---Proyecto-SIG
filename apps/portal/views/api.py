from django.http import JsonResponse
from apps.portal import selectors


def _json(data, status=200):
    return JsonResponse(
        data,
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )


def ambientes_geojson(request):
    sede = request.GET.get("sede")
    ambientes = list(selectors.ambientes_publicados(sede=sede))
    return _json(
        {
            "type": "FeatureCollection",
            "total": len(ambientes),
            "features": [
                selectors.ambiente_a_dict(ambiente)
                for ambiente in ambientes
            ],
        }
    )


def edificios_geojson(request):
    edificios = list(selectors.edificios_con_publicados())
    return _json(
        {
            "type": "FeatureCollection",
            "total": len(edificios),
            "features": [
                selectors.edificio_a_dict(edificio)
                for edificio in edificios
            ],
        }
    )


def buscar(request):
    q = (request.GET.get("q") or "").strip()
    if len(q) < 2:
        return _json(
            {
                "error": {
                    "codigo": "consulta_corta",
                    "mensaje": "Escribe al menos 2 letras para buscar.",
                }
            },
            status=400,
        )

    resultados = selectors.buscar(q) or []
    return _json(
        {
            "q": q,
            "total": len(resultados),
            "resultados": resultados,
        }
    )
