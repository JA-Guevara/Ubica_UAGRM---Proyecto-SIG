from django.urls import path

from .views import acceso, api, ficha, panel, publico

urlpatterns = [
    path('', publico.inicio, name='home'),
    path('api/mapa/ambientes/', api.ambientes_geojson, name='api_ambientes'),
    path('api/mapa/edificios/', api.edificios_geojson, name='api_edificios'),
    path('api/buscar/', api.buscar, name='api_buscar'),
    path('oficina/<str:codigo>/', ficha.ambiente_detalle, name='ambiente_detalle'),
    path('oficina/<str:codigo>/qr.svg', ficha.ambiente_qr, name='ambiente_qr'),
    path('acceso/', acceso.AccesoView.as_view(), name='login'),
    path('salir/', acceso.salir, name='logout'),
    path('panel/', panel.panel_inicio, name='panel'),
    path('panel/ambientes/nuevo/', panel.panel_crear, name='panel_crear'),
    path('panel/portal/', panel.panel_portal_config, name='panel_portal_config'),
    path('panel/bitacora/', panel.panel_bitacora, name='panel_bitacora'),
    path('panel/usuarios/', panel.panel_usuarios, name='panel_usuarios'),
    path(
        'panel/ambientes/<str:codigo>/publicacion/',
        panel.panel_publicacion,
        name='panel_publicacion',
    ),
    path(
        'panel/ambientes/<str:codigo>/editar/',
        panel.panel_editar,
        name='panel_editar',
    ),
    path(
        'panel/capas/<str:codigo>/publicar/',
        panel.panel_capa_publicacion,
        name='panel_capa_publicacion',
    ),
    path(
        'panel/capas/<str:codigo>/eliminar/',
        panel.panel_capa_eliminar,
        name='panel_capa_eliminar',
    ),
    path(
        'panel/entidad/<str:tipo>/<int:pk>/publicar/',
        panel.panel_entidad_publicacion,
        name='panel_entidad_publicacion',
    ),
    path(
        'panel/vicerrectorado/sincronizar/',
        panel.panel_sincronizar_vicerrectorado,
        name='panel_sincronizar_vicerrectorado',
    ),
]
