from django.http import HttpResponse


def ambiente_detalle(request, codigo):
    return HttpResponse(status=501)


def ambiente_qr(request, codigo):
    return HttpResponse(status=501)
