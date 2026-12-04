from django.http import HttpResponse


def panel_inicio(request):
    return HttpResponse(status=501)


def panel_publicacion(request, codigo):
    return HttpResponse(status=501)


def panel_editar(request, codigo):
    return HttpResponse(status=501)
