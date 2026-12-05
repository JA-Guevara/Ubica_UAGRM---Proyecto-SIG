from django.contrib import admin
from django.contrib.gis.admin import GISModelAdmin

from .models import Capa, Entidad, HistorialCambio


@admin.register(Capa)
class CapaAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'tipo_geometria', 'orden', 'visible', 'publicada', 'grupo')
    list_filter = ('tipo_geometria', 'visible', 'publicada', 'grupo')
    search_fields = ('codigo', 'nombre', 'descripcion')
    ordering = ('orden', 'codigo')


@admin.register(Entidad)
class EntidadAdmin(GISModelAdmin):
    list_display = ('id', 'capa', 'lat', 'lon', 'area_m2', 'longitud_m', 'actualizado_en')
    list_filter = ('capa', 'grupo')


@admin.register(HistorialCambio)
class HistorialCambioAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'capa_codigo', 'entidad_ref', 'accion', 'usuario_nombre')
    list_filter = ('accion', 'capa_codigo')
    search_fields = ('capa_codigo', 'entidad_ref', 'usuario_nombre')
    readonly_fields = ('fecha', 'capa_codigo', 'entidad_ref', 'accion', 'usuario', 'usuario_nombre', 'valores_anteriores', 'valores_nuevos')
