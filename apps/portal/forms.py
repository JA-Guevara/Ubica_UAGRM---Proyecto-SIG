from django import forms
from django.contrib.auth.backends import AllowAllUsersModelBackend
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.gis.geos import Point

from apps.geodatos.models import Ambiente, Edificio, TipoAmbiente, Unidad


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
        queryset=TipoAmbiente.objects.all(),
        to_field_name="codigo",
    )
    unidad = forms.ModelChoiceField(
        queryset=Unidad.objects.all(),
        to_field_name="codigo",
        required=False,
    )
    edificio = forms.ModelChoiceField(
        queryset=Edificio.objects.all(),
        to_field_name="codigo",
        required=False,
    )
    alias = forms.CharField(required=False)
    servicios = forms.CharField(required=False)
    lat = forms.FloatField(
        min_value=-90,
        max_value=90,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )
    lon = forms.FloatField(
        min_value=-180,
        max_value=180,
        widget=forms.NumberInput(attrs={"step": "any"}),
    )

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
        widgets = {
            "telefono": forms.TextInput(attrs={"placeholder": "Ej.: 3-336-5533 int. 120"}),
            "referencia": forms.TextInput(
                attrs={"placeholder": "Ej.: Subiendo la escalera, segunda puerta a la izquierda"}
            ),
            "verificado_en": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        lat = cleaned_data.get("lat")
        lon = cleaned_data.get("lon")
        if lat is not None and lon is not None:
            self.instance.geom = Point(float(lon), float(lat), srid=4326)

        alias = cleaned_data.get("alias")
        if isinstance(alias, str):
            cleaned_data["alias"] = [
                valor.strip() for valor in alias.split(";") if valor.strip()
            ]

        servicios = cleaned_data.get("servicios")
        if isinstance(servicios, str):
            cleaned_data["servicios"] = [
                valor.strip() for valor in servicios.split(";") if valor.strip()
            ]
        return cleaned_data
