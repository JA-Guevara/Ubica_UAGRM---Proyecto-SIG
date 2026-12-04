from django import forms
from django.contrib.auth.backends import AllowAllUsersModelBackend
from django.contrib.auth.forms import AuthenticationForm

from .models import Ambiente


class AccesoForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Usuario o contraseña incorrectos. Vuelve a intentarlo.",
        "cuenta_sin_permiso": (
            "Tu cuenta no tiene acceso al panel. Pide permisos al administrador del sistema."
        ),
    }

    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if username and password:
            self.user_cache = AllowAllUsersModelBackend().authenticate(
                self.request, username=username, password=password
            )
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)
        return self.cleaned_data

    def confirm_login_allowed(self, user):
        if not user.is_active or not user.is_staff:
            raise forms.ValidationError(
                self.error_messages["cuenta_sin_permiso"],
                code="cuenta_sin_permiso",
            )


class AmbienteForm(forms.ModelForm):
    tipo_ambiente = forms.ModelChoiceField(
        queryset=Ambiente._meta.get_field("tipo_ambiente").remote_field.model.objects.all(),
        to_field_name="codigo",
    )
    unidad = forms.ModelChoiceField(
        queryset=Ambiente._meta.get_field("unidad").remote_field.model.objects.all(),
        to_field_name="codigo",
        required=False,
    )
    edificio = forms.ModelChoiceField(
        queryset=Ambiente._meta.get_field("edificio").remote_field.model.objects.all(),
        to_field_name="codigo",
        required=False,
    )
    alias = forms.CharField(required=False)
    servicios = forms.CharField(required=False)
    lat = forms.DecimalField(max_digits=9, decimal_places=6)
    lon = forms.DecimalField(max_digits=9, decimal_places=6)

    class Meta:
        model = Ambiente
        fields = [
            "nombre",
            "alias",
            "tipo_ambiente",
            "unidad",
            "edificio",
            "piso",
            "horario",
            "telefono",
            "encargado",
            "servicios",
            "referencia",
            "descripcion",
            "verificado_en",
            "publicado",
            "lat",
            "lon",
        ]
