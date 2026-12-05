import json

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.serializers import serialize
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.geodatos.models import Ambiente, Edificio

from ..forms import AmbienteForm


def _panel_contexto(request, ambientes=None):
    es_administrador = request.user.is_superuser
    perfil = getattr(request.user, "perfilusuario", None)
    grupo = None if es_administrador else getattr(perfil, "grupo", None)

    if ambientes is None:
        ambientes = Ambiente.objects.editables_por(request.user)

    estado = request.GET.get("estado", "todas")
    if estado not in ("todas", "publicadas", "borradores"):
        estado = "todas"
    q = request.GET.get("q", "").strip()

    ambientes = list(ambientes)
    if estado == "publicadas":
        ambientes = [ambiente for ambiente in ambientes if ambiente.publicado]
    elif estado == "borradores":
        ambientes = [ambiente for ambiente in ambientes if not ambiente.publicado]

    if q:
        import unicodedata

        def normalizar(texto):
            return "".join(
                caracter
                for caracter in unicodedata.normalize("NFKD", str(texto).lower())
                if not unicodedata.combining(caracter)
            )

        consulta = normalizar(q)
        ambientes = [
            ambiente
            for ambiente in ambientes
            if consulta
            in " ".join(
                (
                    normalizar(ambiente.nombre),
                    normalizar(ambiente.codigo),
                    " ".join(normalizar(valor) for valor in (ambiente.alias or [])),
                )
            )
        ]

    todos = list(Ambiente.objects.editables_por(request.user))
    publicadas = sum(1 for ambiente in todos if ambiente.publicado)
    borradores = sum(1 for ambiente in todos if not ambiente.publicado)
    sin_verificar = sum(1 for ambiente in todos if ambiente.verificado_en is None)

    if es_administrador:
        edificios = Edificio.objects.all()
    elif grupo is not None:
        edificios = Edificio.objects.filter(grupo=grupo)
    else:
        edificios = Edificio.objects.none()

    sedes = {edificio.sede_id for edificio in edificios if edificio.sede_id}

    return {
        "grupo": grupo,
        "es_administrador": es_administrador,
        "sin_perfil": perfil is None and not es_administrador,
        "resumen": {
            "publicadas": publicadas,
            "borradores": borradores,
            "sin_verificar": sin_verificar,
            "edificios": edificios.count(),
            "sedes": len(sedes),
        },
        "estado": estado,
        "q": q,
        "conteo_estados": {
            "todas": len(todos),
            "publicadas": publicadas,
            "borradores": borradores,
        },
        "ambientes": ambientes,
    }


@staff_member_required(login_url="login")
def panel_inicio(request):
    contexto = _panel_contexto(request)
    contexto["ambientes"] = sorted(contexto["ambientes"], key=lambda item: item.nombre.lower())
    return render(request, "portal/dashboard.html", contexto)


@staff_member_required(login_url="login")
@require_POST
def panel_publicacion(request, codigo):
    ambiente = get_object_or_404(Ambiente, codigo=codigo)
    if not ambiente.puede_editar(request.user):
        contexto = _panel_contexto(request)
        contexto["ambiente_ajeno"] = True
        return render(request, "portal/dashboard.html", contexto, status=403)
    if not request.user.has_perm("geodatos.publicar_ambiente"):
        return HttpResponseForbidden()

    ambiente.publicado = not ambiente.publicado
    ambiente.save(update_fields=["publicado", "actualizado_en"])
    if ambiente.publicado:
        messages.success(
            request,
            f"«{ambiente.nombre}» ahora está publicada en el mapa.",
        )
    else:
        messages.success(
            request,
            f"«{ambiente.nombre}» ya no aparece en el mapa público.",
        )
    return redirect("panel")


@staff_member_required(login_url="login")
def panel_editar(request, codigo):
    ambiente = get_object_or_404(Ambiente, codigo=codigo)
    if not ambiente.puede_editar(request.user):
        contexto = _panel_contexto(request)
        contexto["ambiente_ajeno"] = True
        return render(request, "portal/dashboard.html", contexto, status=403)
    if not request.user.has_perm("geodatos.change_ambiente"):
        return HttpResponseForbidden()

    perfil = getattr(request.user, "perfilusuario", None)
    if request.user.is_superuser:
        edificios = Edificio.objects.all()
    elif perfil is not None:
        edificios = Edificio.objects.filter(grupo=perfil.grupo)
    else:
        edificios = Edificio.objects.none()

    if request.method == "POST":
        form = AmbienteForm(request.POST, instance=ambiente)
    else:
        datos_iniciales = {
            "nombre": ambiente.nombre,
            "alias": "; ".join(ambiente.alias or []),
            "tipo_ambiente": ambiente.tipo_ambiente.codigo,
            "unidad": ambiente.unidad.codigo if ambiente.unidad else None,
            "edificio": ambiente.edificio.codigo if ambiente.edificio else None,
            "piso": ambiente.piso,
            "horario": ambiente.horario,
            "telefono": ambiente.telefono,
            "encargado": ambiente.encargado,
            "servicios": "; ".join(ambiente.servicios or []),
            "referencia": ambiente.referencia,
            "descripcion": ambiente.descripcion,
            "verificado_en": ambiente.verificado_en,
            "publicado": ambiente.publicado,
            "lat": ambiente.geom.y if ambiente.geom else "",
            "lon": ambiente.geom.x if ambiente.geom else "",
        }
        form = AmbienteForm(initial=datos_iniciales, instance=ambiente)

    form.fields["edificio"].queryset = edificios
    if perfil is not None or request.user.is_superuser:
        from apps.geodatos.models import Unidad
        grupo = perfil.grupo if perfil is not None else None
        form.fields["unidad"].queryset = (
            Unidad.objects.all() if request.user.is_superuser
            else Unidad.objects.filter(grupo=grupo)
        )

    if request.method == "POST" and form.is_valid():
        ambiente_guardado = form.save(commit=False)
        ambiente_guardado.grupo = ambiente.grupo
        ambiente_guardado.sede = ambiente_guardado.edificio.sede if ambiente_guardado.edificio else ambiente.sede
        ambiente_guardado.save()
        form.save_m2m()
        messages.success(
            request,
            f"Los cambios de «{ambiente_guardado.nombre}» se guardaron.",
        )
        return redirect("panel")

    edificios_geojson = json.loads(
        serialize(
            "geojson",
            edificios,
            geometry_field="geom",
            fields=("codigo", "nombre", "pisos"),
        )
    )
    return render(
        request,
        "portal/ambiente_form.html",
        {
            "ambiente": ambiente,
            "form": form,
            "edificios_geojson": edificios_geojson,
        },
    )
