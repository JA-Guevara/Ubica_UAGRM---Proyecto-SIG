from django.urls import path

from . import views

urlpatterns = [
    path('visor/', views.visor, name='visor'),
    path('visor/layout/', views.visor_layout, name='visor_layout'),
    path('api/schema/', views.api_schema, name='api_schema'),
    path('api/docs/', views.api_docs, name='api_docs'),
    path('api/sig/capas/', views.api_sig_capas, name='api_sig_capas'),
    path('api/sig/campus/geojson/', views.api_sig_campus, name='api_sig_campus'),
    path('api/sig/capas/crear/', views.api_sig_capa_crear, name='api_sig_capa_crear'),
    path('api/sig/capas/importar/', views.api_sig_capa_importar, name='api_sig_capa_importar'),
    path('api/sig/capas/desde-seleccion/', views.api_sig_capa_seleccion, name='api_sig_capa_seleccion'),
    path('api/sig/capas/<str:capa_key>/propiedades/', views.api_sig_capa_propiedades, name='api_sig_capa_propiedades'),
    path('api/sig/capas/<str:capa_key>/eliminar/', views.api_sig_capa_eliminar, name='api_sig_capa_eliminar'),
    path('api/sig/capas/<str:capa_key>/geojson/', views.api_sig_capa_geojson, name='api_sig_capa_geojson'),
    path('api/sig/capas/<str:capa_key>/valores/', views.api_sig_capa_valores, name='api_sig_capa_valores'),
    path('api/sig/capas/<str:capa_key>/exportar/<str:formato>/', views.api_sig_capa_exportar, name='api_sig_capa_exportar'),
    path('api/sig/capas/<str:capa_key>/entidades/', views.api_sig_entidad_crear, name='api_sig_entidad_crear'),
    path('api/sig/capas/<str:capa_key>/entidades/<int:entidad_id>/editar/', views.api_sig_entidad_editar, name='api_sig_entidad_editar'),
    path('api/sig/capas/<str:capa_key>/entidades/<int:entidad_id>/eliminar/', views.api_sig_entidad_eliminar, name='api_sig_entidad_eliminar'),
    path('api/sig/capas/<str:capa_key>/historial/', views.api_sig_historial, name='api_sig_historial'),
    path('api/sig/buscar/', views.api_sig_buscar, name='api_sig_buscar'),
    path('api/sig/consultar/atributos/', views.api_sig_sel_atributos, name='api_sig_sel_atributos'),
    path('api/sig/consultar/ubicacion/', views.api_sig_sel_ubicacion, name='api_sig_sel_ubicacion'),
    path('api/sig/consultar/buffer/', views.api_sig_buffer, name='api_sig_buffer'),
    path('api/sig/infraestructura/', views.api_sig_infraestructura, name='api_sig_infraestructura'),
]
