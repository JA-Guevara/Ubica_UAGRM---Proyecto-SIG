import csv
import io
import json

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.serializers import serialize
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.capas.consultas import listar_capas
from apps.capas.models import Capa, Entidad, HistorialCambio
from apps.capas.plantillas import PLANTILLAS_CAPA
from apps.capas.services import codigo_limpio, registrar_cambio
from apps.capas.views import _campus_uagrm_geojson
from apps.geodatos.models import Ambiente, Area, Edificio, Grupo, PerfilUsuario, PuntoInteres, Unidad, Via
from apps.geodatos.services import sede_por_ubicacion

from ..forms import AmbienteForm
from ..models import ConfiguracionPortal

MODULOS_VALIDOS = ("oficinas", "capas", "cargar", "visualizar", "infraestructura")


def _panel_contexto(request, ambientes=None):
    es_administrador = request.user.is_superuser
    perfil = getattr(request.user, "perfilusuario", None)
    grupo = None if es_administrador else getattr(perfil, "grupo", None)

    modulo = request.GET.get("modulo", "oficinas")
    if modulo not in MODULOS_VALIDOS or not es_administrador:
        modulo = "oficinas"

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

    ctx = {
        "grupo": grupo,
        "es_administrador": es_administrador,
        "sin_perfil": perfil is None and not es_administrador,
        "modulo": modulo,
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

    if es_administrador:
        capas_sig = listar_capas(usuario=request.user)
        capas_dinamicas = list(
            Capa.objects.select_related("grupo", "creado_por")
            .annotate(total_entidades=Count("entidades"))
            .order_by("orden", "codigo")
        )
        puntos_lista = list(
            PuntoInteres.objects.select_related("tipo_punto", "edificio", "sede", "grupo").order_by("codigo")[:60]
        )
        areas_lista = list(
            Area.objects.select_related("tipo_area", "sede", "grupo").order_by("codigo")[:60]
        )
        vias_lista = list(
            Via.objects.select_related("tipo_via", "sede", "grupo").order_by("codigo")[:60]
        )
        edificios_lista = list(
            Edificio.objects.select_related("sede", "grupo").order_by("codigo")
        )
        usuarios_lista = list(
            get_user_model().objects.select_related("perfilusuario__grupo").order_by("username")
        )
        grupos_lista = list(Grupo.objects.all().order_by("id"))
        capas_publicadas = sum(
            1 for c in capas_sig if c.get("es_sistema") or c.get("publicada")
        )
        entidades_total = (
            len(todos)
            + len(edificios_lista)
            + PuntoInteres.objects.count()
            + Area.objects.count()
            + Via.objects.count()
            + Entidad.objects.count()
        )
        ctx.update(
            {
                "capas_sig": capas_sig,
                "capas_dinamicas": capas_dinamicas,
                "plantillas_sig": PLANTILLAS_CAPA,
                "puntos_lista": puntos_lista,
                "areas_lista": areas_lista,
                "vias_lista": vias_lista,
                "edificios_lista": edificios_lista,
                "usuarios_lista": usuarios_lista,
                "grupos_lista": grupos_lista,
                "campus_uagrm_geojson": _campus_uagrm_geojson(),
                "resumen_sig": {
                    "capas_total": len(capas_sig),
                    "capas_publicadas": capas_publicadas,
                    "entidades_total": entidades_total,
                    "capas_dinamicas": len(capas_dinamicas),
                },
            }
        )

    return ctx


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


@staff_member_required(login_url="login")
@require_POST
def panel_capa_publicacion(request, codigo):
    """Alterna la publicación global de una capa SIG dinámica en el portal / y el visor."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Solo el administrador puede publicar o retirar capas SIG.")
    capa = get_object_or_404(Capa, codigo=codigo)
    capa.publicada = not capa.publicada
    capa.visible = capa.publicada
    capa.save(update_fields=["publicada", "visible", "actualizado_en"])
    registrar_cambio(
        f"cap:{capa.codigo}",
        capa.codigo,
        "publicar",
        usuario=request.user,
        nuevos={"publicada": capa.publicada, "visible": capa.visible},
    )
    if capa.publicada:
        messages.success(request, f"Capa «{capa.nombre}» publicada: ya aparece en el Portal Global (/) y Visor SIG.")
    else:
        messages.success(request, f"Capa «{capa.nombre}» retirada del Portal Global (/) (sigue visible para administradores).")
    return redirect(f"{reverse('panel')}?modulo=capas")


@staff_member_required(login_url="login")
def panel_crear(request):
    """Creación nativa de nueva oficina con ubicación interactiva en mapa (sin salir a /admin/)."""
    if not request.user.is_superuser and not request.user.has_perm("geodatos.add_ambiente"):
        return HttpResponseForbidden("No tienes permiso para crear oficinas.")

    perfil = getattr(request.user, "perfilusuario", None)
    if request.user.is_superuser:
        edificios = Edificio.objects.all()
        unidades = Unidad.objects.all()
        grupo_destino = Grupo.objects.order_by("id").first()
    elif perfil is not None:
        edificios = Edificio.objects.filter(grupo=perfil.grupo)
        unidades = Unidad.objects.filter(grupo=perfil.grupo)
        grupo_destino = perfil.grupo
    else:
        return HttpResponseForbidden("Tu cuenta no tiene grupo asignado.")

    if request.method == "POST":
        form = AmbienteForm(request.POST)
    else:
        form = AmbienteForm(initial={"lat": -17.7763, "lon": -63.1945, "piso": 0, "publicado": True})

    form.fields["edificio"].queryset = edificios
    form.fields["unidad"].queryset = unidades

    if request.method == "POST" and form.is_valid():
        amb = form.save(commit=False)
        codigo_manual = (request.POST.get("codigo") or "").strip()
        cod_base = codigo_limpio(codigo_manual or amb.nombre, prefijo="OF")
        cod = cod_base
        n = 1
        while Ambiente.objects.filter(codigo=cod).exists():
            cod = f"{cod_base[:54]}-{n}"
            n += 1
        amb.codigo = cod
        amb.grupo = grupo_destino
        amb.sede = amb.edificio.sede if (amb.edificio and amb.edificio.sede) else sede_por_ubicacion(amb.geom)
        amb.full_clean()
        amb.save()
        form.save_m2m()
        registrar_cambio(
            "sys:ambientes",
            amb.codigo,
            "crear",
            usuario=request.user,
            nuevos={"codigo": amb.codigo, "nombre": amb.nombre, "publicado": amb.publicado},
        )
        messages.success(request, f"Oficina «{amb.nombre}» ({amb.codigo}) creada correctamente.")
        return redirect("panel")

    edificios_geojson = json.loads(
        serialize("geojson", edificios, geometry_field="geom", fields=("codigo", "nombre", "pisos"))
    )
    return render(
        request,
        "portal/ambiente_form.html",
        {
            "ambiente": None,
            "es_creacion": True,
            "form": form,
            "edificios_geojson": edificios_geojson,
        },
    )


@staff_member_required(login_url="login")
def panel_portal_config(request):
    """Configuración administrable de qué mostrar en el Portal Público (/)."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Solo el administrador puede configurar el portal público.")

    cfg = ConfiguracionPortal.obtener()
    if request.method == "POST":
        cfg.titulo_portal = (request.POST.get("titulo_portal") or "").strip()[:120] or "¿Qué oficina buscas?"
        cfg.subtitulo_portal = (request.POST.get("subtitulo_portal") or "").strip()[:240]
        base = request.POST.get("mapa_base_inicial", "calles")
        cfg.mapa_base_inicial = base if base in ("calles", "satelite") else "calles"
        cfg.mostrar_campus_uagrm = bool(request.POST.get("mostrar_campus_uagrm"))
        cfg.mostrar_edificios = bool(request.POST.get("mostrar_edificios"))
        cfg.mostrar_filtros_sede = bool(request.POST.get("mostrar_filtros_sede"))
        cfg.mostrar_filtros_selects = bool(request.POST.get("mostrar_filtros_selects"))
        cfg.mostrar_coordenadas = bool(request.POST.get("mostrar_coordenadas"))
        cfg.mostrar_leyenda = bool(request.POST.get("mostrar_leyenda"))
        cfg.save()
        registrar_cambio(
            "portal",
            "principal",
            "editar",
            usuario=request.user,
            nuevos={"titulo": cfg.titulo_portal, "mapa_base": cfg.mapa_base_inicial, "edificios": cfg.mostrar_edificios},
        )
        messages.success(request, "Configuración del Portal Global (/) guardada y aplicada al instante.")
        return redirect("panel_portal_config")

    capas_dinamicas = list(
        Capa.objects.annotate(total_entidades=Count("entidades")).order_by("orden", "codigo")
    )
    return render(
        request,
        "portal/portal_config.html",
        {
            "cfg": cfg,
            "capas_dinamicas": capas_dinamicas,
            "es_administrador": True,
        },
    )


@staff_member_required(login_url="login")
def panel_bitacora(request):
    """Módulo nativo de bitácora / auditoría de cambios GIS y administrativos."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Solo el administrador puede consultar la bitácora del sistema.")

    qs = HistorialCambio.objects.all()
    capa_f = (request.GET.get("capa") or "").strip()
    accion_f = (request.GET.get("accion") or "").strip()
    q = (request.GET.get("q") or "").strip()

    if capa_f:
        qs = qs.filter(capa_codigo=capa_f)
    if accion_f:
        qs = qs.filter(accion=accion_f)
    if q:
        qs = qs.filter(
            Q(usuario_nombre__icontains=q)
            | Q(entidad_ref__icontains=q)
            | Q(capa_codigo__icontains=q)
        )

    if request.GET.get("formato") == "csv":
        salida = io.StringIO()
        escritor = csv.writer(salida)
        escritor.writerow(["Fecha", "Usuario", "Capa", "Entidad", "Accion", "Antes", "Despues"])
        for h in qs[:500]:
            escritor.writerow([
                h.fecha.strftime("%Y-%m-%d %H:%M:%S"),
                h.usuario_nombre,
                h.capa_codigo,
                h.entidad_ref,
                h.get_accion_display(),
                json.dumps(h.valores_anteriores, ensure_ascii=False),
                json.dumps(h.valores_nuevos, ensure_ascii=False),
            ])
        resp = HttpResponse(("\ufeff" + salida.getvalue()).encode("utf-8"), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="bitacora_ubicauagrm.csv"'
        return resp

    capas_unicas = list(
        HistorialCambio.objects.values_list("capa_codigo", flat=True).distinct().order_by("capa_codigo")
    )
    return render(
        request,
        "portal/bitacora.html",
        {
            "registros": list(qs[:200]),
            "capas_unicas": capas_unicas,
            "acciones": HistorialCambio.ACCION_CHOICES,
            "capa_f": capa_f,
            "accion_f": accion_f,
            "q": q,
            "total_registros": qs.count(),
            "es_administrador": True,
        },
    )


@staff_member_required(login_url="login")
def panel_usuarios(request):
    """Módulo nativo de gestión de usuarios, roles y grupos (sin depender de /admin/)."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Solo el administrador puede gestionar usuarios y roles.")

    UserModel = get_user_model()
    grupos = list(Grupo.objects.all().order_by("id"))
    grupo_editores, _ = Group.objects.get_or_create(name="Editores")

    if request.method == "POST":
        accion = request.POST.get("accion")
        if accion == "crear":
            username = (request.POST.get("username") or "").strip()
            email = (request.POST.get("email") or "").strip()
            password = request.POST.get("password") or ""
            rol = request.POST.get("rol", "editor")
            grupo_id = request.POST.get("grupo_id")
            if not username or not password:
                messages.error(request, "Usuario y contraseña obligatorios para crear cuenta.")
            elif UserModel.objects.filter(username=username).exists():
                messages.error(request, f"El usuario «{username}» ya existe.")
            else:
                u = UserModel.objects.create_user(username=username, email=email, password=password)
                if rol == "admin":
                    u.is_superuser = True
                    u.is_staff = True
                elif rol == "editor":
                    u.is_superuser = False
                    u.is_staff = True
                    u.groups.add(grupo_editores)
                else:
                    u.is_superuser = False
                    u.is_staff = False
                u.save()
                if grupo_id and rol != "admin":
                    grp = Grupo.objects.filter(pk=grupo_id).first()
                    if grp:
                        PerfilUsuario.objects.update_or_create(usuario=u, defaults={"grupo": grp})
                registrar_cambio(
                    "usuarios",
                    u.username,
                    "crear",
                    usuario=request.user,
                    nuevos={"rol": rol, "grupo_id": grupo_id or None},
                )
                messages.success(request, f"Usuario «{u.username}» creado correctamente como {rol}.")
            return redirect("panel_usuarios")

        if accion == "actualizar":
            uid = request.POST.get("user_id")
            u = get_object_or_404(UserModel, pk=uid)
            rol = request.POST.get("rol", "editor")
            grupo_id = request.POST.get("grupo_id")
            activo = bool(request.POST.get("is_active"))
            if u.pk == request.user.pk and (not activo or rol != "admin"):
                messages.error(request, "No puedes quitar tu propio rol de administrador ni desactivar tu sesión actual.")
                return redirect("panel_usuarios")

            u.is_active = activo
            if rol == "admin":
                u.is_superuser = True
                u.is_staff = True
                u.groups.clear()
            elif rol == "editor":
                u.is_superuser = False
                u.is_staff = True
                u.groups.add(grupo_editores)
            else:
                u.is_superuser = False
                u.is_staff = False
                u.groups.clear()
            u.save()

            if rol == "admin" or not grupo_id:
                PerfilUsuario.objects.filter(usuario=u).delete()
            else:
                grp = Grupo.objects.filter(pk=grupo_id).first()
                if grp:
                    PerfilUsuario.objects.update_or_create(usuario=u, defaults={"grupo": grp})

            registrar_cambio(
                "usuarios",
                u.username,
                "editar",
                usuario=request.user,
                nuevos={"rol": rol, "grupo_id": grupo_id or None, "activo": u.is_active},
            )
            messages.success(request, f"Permisos y grupo de «{u.username}» actualizados.")
            return redirect("panel_usuarios")

    usuarios = list(UserModel.objects.select_related("perfilusuario__grupo").order_by("-is_superuser", "username"))
    return render(
        request,
        "portal/usuarios.html",
        {
            "usuarios": usuarios,
            "grupos": grupos,
            "es_administrador": True,
        },
    )


@staff_member_required(login_url="login")
@require_POST
def panel_capa_eliminar(request, codigo):
    """Elimina una capa dinámica creada o importada en PostGIS (solo Administrador)."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Solo el administrador puede eliminar capas SIG.")
    capa = get_object_or_404(Capa, codigo=codigo)
    nombre = capa.nombre
    capa.delete()
    messages.success(request, f"Capa «{nombre}» eliminada del catálogo SIG.")
    return redirect(f"{reverse('panel')}?modulo=capas")


@staff_member_required(login_url="login")
@require_POST
def panel_entidad_publicacion(request, tipo, pk):
    """Publica o retira del Portal Global puntos de interés, áreas o senderos del campus."""
    modelos = {"punto": PuntoInteres, "area": Area, "via": Via}
    modelo = modelos.get(tipo)
    if modelo is None:
        raise Http404("Tipo de entidad inválido.")
    obj = get_object_or_404(modelo, pk=pk)
    if not request.user.is_superuser and not obj.puede_editar(request.user):
        return HttpResponseForbidden("No tienes permiso sobre esta entidad.")
    obj.publicado = not obj.publicado
    obj.save(update_fields=["publicado", "actualizado_en"])
    estado_txt = "publicada en el Portal Global" if obj.publicado else "retirada del Portal Global"
    messages.success(request, f"«{obj.nombre or obj.codigo}» quedó {estado_txt}.")
    return redirect(f"{reverse('panel')}?modulo=infraestructura")


@staff_member_required(login_url="login")
@require_POST
def panel_sincronizar_vicerrectorado(request):
    """Sincroniza y actualiza las capas oficiales del Vicerrectorado (oficinas, edificios y entorno)."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Solo el administrador puede sincronizar datos oficiales del Vicerrectorado.")
    salida = io.StringIO()
    call_command("cargar_datos_vicerrectorado", stdout=salida)
    resumen = salida.getvalue().strip().splitlines()
    detalle = resumen[-1] if resumen else "Capas sincronizadas."
    messages.success(
        request,
        f"Sincronización oficial del Vicerrectorado completada ({detalle}). Portal Global actualizado.",
    )
    return redirect(f"{reverse('panel')}?modulo=cargar")
