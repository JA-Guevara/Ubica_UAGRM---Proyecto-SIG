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
]
