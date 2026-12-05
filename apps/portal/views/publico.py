from django.shortcuts import render

from apps.portal.models import ConfiguracionPortal
from apps.portal.selectors import ambientes_publicados


def inicio(request):
    ambientes = list(
        ambientes_publicados().select_related(
            "tipo_ambiente",
            "unidad",
            "edificio",
            "sede",
        )
    )

    sedes = {}
    categorias = {}
    for ambiente in ambientes:
        if ambiente.sede:
            sede = ambiente.sede
            actual = sedes.setdefault(
                sede.codigo,
                {"codigo": sede.codigo, "nombre": sede.nombre, "total": 0},
            )
            actual["total"] += 1

        tipo = ambiente.tipo_ambiente
        categorias.setdefault(
            tipo.categoria,
            {
                "codigo": tipo.categoria,
                "nombre": {
                    "administrativo": "Oficina administrativa",
                    "academico": "Oficina académica",
                    "investigacion_extension": "Investigación y extensión",
                    "tecnologia": "Tecnología",
                    "servicios": "Servicios",
                    "salud_seguridad": "Salud y seguridad",
                }.get(tipo.categoria, tipo.categoria),
                "color": tipo.color,
            },
        )

    portal_cfg = ConfiguracionPortal.obtener()
    seleccion = (request.GET.get("ambiente") or "").strip() or ""
    contexto = {
        "portal_cfg": portal_cfg,
        "portal_cfg_dict": {
            "mapa_base_inicial": portal_cfg.mapa_base_inicial,
            "mostrar_campus_uagrm": portal_cfg.mostrar_campus_uagrm,
            "mostrar_edificios": portal_cfg.mostrar_edificios,
            "mostrar_coordenadas": portal_cfg.mostrar_coordenadas,
            "mostrar_leyenda": portal_cfg.mostrar_leyenda,
        },
        "total_publicados": len(ambientes),
        "sedes": [
            sedes[codigo]
            for codigo in ("CAMPUS", "CU", "VALLECITO", "MUSEO")
            if codigo in sedes
        ],
        "categorias": list(categorias.values()),
        "seleccion": seleccion,
        "url_api_ambientes": "/api/mapa/ambientes/",
        "url_api_edificios": "/api/mapa/edificios/",
        "url_api_buscar": "/api/buscar/",
    }
    return render(request, "portal/home.html", contexto)
