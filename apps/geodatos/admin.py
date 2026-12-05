from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.utils import timezone

from .models import (
    Ambiente,
    Area,
    Edificio,
    Foto,
    Grupo,
    PerfilUsuario,
    PuntoInteres,
    Sede,
    TipoAmbiente,
    TipoArea,
    TipoPunto,
    TipoVia,
    Unidad,
    Via,
)


class _PorGrupoGISAdmin(GISModelAdmin):
    def get_queryset(self, request):
        return super().get_queryset(request).editables_por(request.user)

    def get_readonly_fields(self, request, obj=None):
        campos = list(super().get_readonly_fields(request, obj))
        if not request.user.is_superuser and 'grupo' not in campos:
            campos.append('grupo')
        return campos

    def has_view_permission(self, request, obj=None):
        if not super().has_view_permission(request, obj):
            return False
        return obj is None or obj.puede_editar(request.user)

    def has_change_permission(self, request, obj=None):
        if not super().has_change_permission(request, obj):
            return False
        return obj is None or obj.puede_editar(request.user)

    def has_delete_permission(self, request, obj=None):
        if not super().has_delete_permission(request, obj):
            return False
        return obj is None or obj.puede_editar(request.user)

    def save_model(self, request, obj, form, change):
        if not change and not getattr(obj, 'grupo_id', None) and not request.user.is_superuser:
            perfil = getattr(request.user, 'perfilusuario', None)
            if perfil is not None:
                obj.grupo = perfil.grupo
        super().save_model(request, obj, form, change)


@admin.register(Sede)
class SedeAdmin(GISModelAdmin):
    list_display = ('codigo', 'nombre', 'tipo', 'municipio', 'area_m2')
    list_filter = ('tipo', 'municipio')
    search_fields = ('codigo', 'nombre', 'municipio', 'direccion')
    ordering = ('codigo',)


@admin.register(Edificio)
class EdificioAdmin(GISModelAdmin):
    list_display = ('codigo', 'nombre', 'sede', 'uso', 'pisos', 'grupo', 'area_m2')
    list_filter = ('sede', 'uso', 'grupo')
    search_fields = ('codigo', 'nombre', 'alias', 'descripcion')
    ordering = ('codigo',)


@admin.register(Ambiente)
class AmbienteAdmin(_PorGrupoGISAdmin):
    list_display = ('codigo', 'nombre', 'edificio', 'piso', 'publicado', 'verificado_en')
    list_filter = ('publicado', 'sede', 'tipo_ambiente', 'grupo')
    search_fields = ('codigo', 'nombre', 'referencia', 'encargado', 'telefono')
    ordering = ('codigo',)
    actions = ('publicar', 'retirar')

    def has_add_permission(self, request):
        return request.user.is_superuser and super().has_add_permission(request)

    def has_publicar_ambiente_permission(self, request):
        return request.user.has_perm('geodatos.publicar_ambiente')

    @admin.action(description='Publicar en el mapa', permissions=['publicar_ambiente'])
    def publicar(self, request, queryset):
        cantidad = queryset.update(publicado=True, actualizado_en=timezone.now())
        self.message_user(
            request,
            f'{cantidad} ambiente(s) publicado(s).',
            messages.SUCCESS,
        )

    @admin.action(description='Retirar del mapa', permissions=['publicar_ambiente'])
    def retirar(self, request, queryset):
        cantidad = queryset.update(publicado=False, actualizado_en=timezone.now())
        self.message_user(
            request,
            f'{cantidad} ambiente(s) retirado(s) del mapa.',
            messages.SUCCESS,
        )


@admin.register(PuntoInteres)
class PuntoInteresAdmin(_PorGrupoGISAdmin):
    list_display = ('codigo', 'nombre', 'tipo_punto', 'sede', 'accesible', 'publicado')
    list_filter = ('tipo_punto', 'sede', 'accesible', 'publicado', 'grupo')
    search_fields = ('codigo', 'nombre', 'nota', 'extintor_agente')
    ordering = ('codigo',)


@admin.register(Area)
class AreaAdmin(_PorGrupoGISAdmin):
    list_display = ('codigo', 'nombre', 'tipo_area', 'sede', 'area_m2', 'publicado')
    list_filter = ('tipo_area', 'sede', 'material', 'acceso', 'publicado', 'grupo')
    search_fields = ('codigo', 'nombre', 'nota')
    ordering = ('codigo',)


@admin.register(Via)
class ViaAdmin(_PorGrupoGISAdmin):
    list_display = ('codigo', 'nombre', 'tipo_via', 'sede', 'longitud_m', 'accesible', 'publicado')
    list_filter = ('tipo_via', 'sede', 'superficie', 'techado', 'accesible', 'publicado', 'grupo')
    search_fields = ('codigo', 'nombre')
    ordering = ('codigo',)


@admin.register(Foto)
class FotoAdmin(admin.ModelAdmin):
    list_display = ('ruta', 'tipo', 'principal', 'tomada_en', 'grupo')
    list_filter = ('tipo', 'principal', 'grupo')
    search_fields = ('ruta', 'descripcion')


@admin.register(Grupo)
class GrupoAdmin(admin.ModelAdmin):
    list_display = ('id', 'codigo', 'tema', 'contacto')
    search_fields = ('codigo', 'tema', 'contacto')
    ordering = ('id',)


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'sigla', 'tipo', 'padre', 'grupo')
    list_filter = ('tipo', 'grupo')
    search_fields = ('codigo', 'nombre', 'sigla', 'alias')
    ordering = ('codigo',)


class _CatalogoTipoAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'categoria', 'color', 'orden')
    list_filter = ('categoria',)
    search_fields = ('codigo', 'nombre', 'categoria')
    ordering = ('orden', 'codigo')


admin.site.register(TipoAmbiente, _CatalogoTipoAdmin)
admin.site.register(TipoPunto, _CatalogoTipoAdmin)
admin.site.register(TipoArea, _CatalogoTipoAdmin)
admin.site.register(TipoVia, _CatalogoTipoAdmin)


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'grupo')
    list_filter = ('grupo',)
    search_fields = ('usuario__username', 'usuario__first_name', 'usuario__last_name')


admin.site.site_header = 'UbicaUAGRM · Administración'
admin.site.site_title = 'UbicaUAGRM'
admin.site.index_title = 'Datos geográficos y usuarios'
admin.site.site_url = '/'
