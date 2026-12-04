from django.contrib.auth.views import LoginView
from django.http import HttpResponse


class AccesoView(LoginView):
    def get(self, request, *args, **kwargs):
        return HttpResponse(status=501)

    def post(self, request, *args, **kwargs):
        return HttpResponse(status=501)


def salir(request):
    return HttpResponse(status=501)
