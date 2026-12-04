from django.http import JsonResponse


def _pendiente(request):
    return JsonResponse(
        {'error': {'codigo': 'pendiente'}},
        status=501,
    )


def ambientes_geojson(request):
    return _pendiente(request)


def edificios_geojson(request):
    return _pendiente(request)


def buscar(request):
    return _pendiente(request)
