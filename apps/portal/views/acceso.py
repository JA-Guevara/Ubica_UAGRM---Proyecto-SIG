from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme

from ..forms import AccesoForm


class AccesoView(LoginView):
    template_name = 'portal/login.html'
    form_class = AccesoForm
    redirect_authenticated_user = False

    def get(self, request, *args, **kwargs):
        usuario = request.user
        if usuario.is_authenticated and usuario.is_active and usuario.is_staff:
            return redirect('panel')
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            usuario = request.user
            if usuario.is_active and usuario.is_staff:
                return redirect('panel')
        return super().post(request, *args, **kwargs)

    def get_success_url(self):
        next_url = self.request.POST.get('next') or self.request.GET.get('next')
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return next_url
        return '/panel/'


@require_POST
def salir(request):
    logout(request)
    messages.success(request, 'Cerraste sesión.')
    return redirect('home')
