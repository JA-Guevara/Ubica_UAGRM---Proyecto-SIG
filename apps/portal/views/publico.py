from django.shortcuts import render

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

    seleccion = (request.GET.get("ambiente") or "").strip() or ""
    contexto = {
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
