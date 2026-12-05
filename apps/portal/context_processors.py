from django.conf import settings


def mapas_base(request):
    return {'mapas_base': settings.MAPAS_BASE}
