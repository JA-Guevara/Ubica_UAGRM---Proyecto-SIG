#!/usr/bin/env python3
"""Paquete de caso de uso · construir_paquete.py (kit v2 del skill plan-trabajo-multiagente).

Valida paquete.json y genera, en la carpeta de salida:
  PLAN.md               plano maestro: trazabilidad, diagnóstico, olas, matriz de archivos con ancla
  ENMAQUETADO.md        guía visual por pantalla: estructura, componentes, estados, textos, responsivo
  CONTRATO.md           endpoints, errores, datos y fixtures
  contrato/fixtures/    un JSON por fixture (datos de ejemplo que la UI simula y el backend devuelve)
  tareas/<ID>.md        orden de trabajo autosuficiente por tarea
  verificacion/<ID>.json configuración que usa verificar.py
  verificar.py          verificador por tarea (copia del kit)

Uso:
  python3 construir_paquete.py paquete.json --salida <carpeta> [--repo <raíz del código>]

Con --repo comprueba contra el código real que existan los archivos a modificar y las anclas.
Sale con código 1 si hay errores. Los avisos no bloquean.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ESTADOS_BASE = ["cargando", "datos", "vacio", "error"]
ACCIONES = {"crear", "modificar", "reescribir", "eliminar", "mover"}
MODELOS = {"potente", "intermedio", "ligero"}
SECRETO = re.compile(
    r"(postgres(ql)?://[^\s:/@]+:[^\s@]+@"
    r"|mysql://[^\s:/@]+:[^\s@]+@"
    r"|\bsk-[A-Za-z0-9]{16,}"
    r"|\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"
    r"|(password|passwd|contraseña|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*['\"][^'\"\s]{6,}['\"])",
    re.I,
)

errores, avisos = [], []


def err(m):
    errores.append(m)


def aviso(m):
    avisos.append(m)


# ---------------------------------------------------------------- utilidades md
def c(s):
    s = str(s)
    return f"`` {s} ``" if "`" in s else f"`{s}`"


def cel(s):
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ")


def tabla(cab, filas):
    if not filas:
        return ""
    out = ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    out += ["| " + " | ".join(cel(x) for x in f) + " |" for f in filas]
    return "\n".join(out) + "\n"


def lista(xs, num=False):
    return "".join((f"{i}. " if num else "- ") + str(x) + "\n" for i, x in enumerate(xs, 1))


# ---------------------------------------------------------------- carga y normalización
def cargar(ruta):
    try:
        d = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        sys.exit(f"ERROR: no se pudo leer {ruta}: {e}")
    d.setdefault("META", {})
    for k in ("DIAGNOSTICO", "REGLAS", "REPOS", "AGENTES", "OLAS", "PANTALLAS", "ARCHIVOS", "PRUEBAS", "TAREAS", "FUERA_ALCANCE"):
        d.setdefault(k, [])
    d.setdefault("TRAZABILIDAD", {})
    d.setdefault("CONTRATO", {})
    ct = d["CONTRATO"]
    for k in ("endpoints", "errores", "datos", "otros"):
        ct.setdefault(k, [])
    ct.setdefault("fixtures", {})
    m = d["META"]
    m.setdefault("version", "1.0")
    m.setdefault("shell", "PowerShell")
    m.setdefault("rama_base", "main")
    m.setdefault("bitacora", "docs/bitacora-agentes.md")
    m.setdefault("prefijo_commit", "[{agente}]")
    m.setdefault("carpeta", f"docs/{m.get('slug', 'paquete')}")
    for t in d["TAREAS"]:
        for k in ("depende", "archivos", "pantallas", "endpoints", "pasos", "aceptacion", "comandos"):
            t.setdefault(k, [])
    for p in d["PANTALLAS"]:
        for k in ("roles", "componentes", "estados", "textos", "endpoints", "fixtures"):
            p.setdefault(k, [])
        p.setdefault("responsivo", {})
    for r in d["REPOS"]:
        for k in ("reglas", "suite", "tambien_permitidos"):
            r.setdefault(k, [])
    return d


# ---------------------------------------------------------------- validación
def validar(d, repo_raiz=None):
    m = d["META"]
    for k in ("titulo", "slug", "fecha", "alcance", "stack"):
        if not m.get(k):
            err(f"META.{k} es obligatorio")
    if not d["AGENTES"]:
        err("AGENTES no puede estar vacío")
    if not d["OLAS"]:
        err("OLAS no puede estar vacío")
    if not d["TAREAS"]:
        err("TAREAS no puede estar vacío")

    def unicos(lst, campo, nombre):
        vistos = set()
        for x in lst:
            v = x.get(campo)
            if not v:
                err(f"{nombre}: falta '{campo}' en {json.dumps(x, ensure_ascii=False)[:80]}")
            elif v in vistos:
                err(f"{nombre}: '{v}' repetido")
            vistos.add(v)
        return vistos

    repos = {r["id"]: r for r in d["REPOS"]}
    unicos(d["REPOS"], "id", "REPOS")
    for r in d["REPOS"]:
        if not r.get("carpeta"):
            err(f"REPOS {r.get('id')}: falta 'carpeta'")
        if not r.get("guia"):
            aviso(f"REPOS {r.get('id')}: sin 'guia' (CLAUDE.md o AGENTS.md del repo); las tareas no podrán apuntar a ella")
        if not r["suite"]:
            aviso(f"REPOS {r.get('id')}: sin 'suite' (comandos de la suite completa para el criterio global)")

    ags = {a["id"]: a for a in d["AGENTES"]}
    unicos(d["AGENTES"], "id", "AGENTES")
    for a in d["AGENTES"]:
        if a.get("repo") not in repos:
            err(f"Agente {a['id']}: repo '{a.get('repo')}' no existe en REPOS")
        if a.get("modelo") and a["modelo"] not in MODELOS:
            err(f"Agente {a['id']}: modelo debe ser uno de {sorted(MODELOS)}")
        if not a.get("rama"):
            aviso(f"Agente {a['id']}: sin rama")

    olas = [o.get("n") for o in d["OLAS"]]
    if olas != list(range(len(olas))):
        err(f"OLAS debe numerarse 0..{len(olas) - 1} en orden (hay {olas})")
    olas = set(olas)

    eps = unicos(d["CONTRATO"]["endpoints"], "id", "CONTRATO.endpoints")
    cods = {e.get("codigo") for e in d["CONTRATO"]["errores"]}
    for e in d["CONTRATO"]["endpoints"]:
        for k in ("metodo", "ruta"):
            if not e.get(k):
                err(f"Endpoint {e.get('id')}: falta '{k}'")
        for cd in e.get("errores", []):
            if cd not in cods:
                err(f"Endpoint {e.get('id')}: error '{cd}' no está en CONTRATO.errores")
    fx = d["CONTRATO"]["fixtures"]
    for nombre, f in fx.items():
        if not re.fullmatch(r"[a-z0-9_\-]+", nombre):
            err(f"Fixture '{nombre}': usa solo minúsculas, números, '_' o '-' (es nombre de archivo)")
        if not isinstance(f, dict) or "datos" not in f:
            err(f"Fixture '{nombre}': debe ser {{endpoint, tipo, datos}}")
            continue
        if f.get("endpoint") and f["endpoint"] not in eps:
            err(f"Fixture '{nombre}': endpoint '{f['endpoint']}' no existe")
        if f.get("tipo") not in ("peticion", "respuesta", "error"):
            err(f"Fixture '{nombre}': tipo debe ser peticion, respuesta o error")
    for e in d["CONTRATO"]["endpoints"]:
        if not any(f.get("endpoint") == e.get("id") and f.get("tipo") == "respuesta" for f in fx.values() if isinstance(f, dict)):
            aviso(f"Endpoint {e.get('id')} sin fixture de respuesta: la UI no tiene datos de ejemplo para simularlo")

    # archivos
    claves = {}
    for a in d["ARCHIVOS"]:
        p, ag, ola = a.get("path"), a.get("agente"), a.get("ola")
        if not p:
            err("ARCHIVOS: entrada sin path")
            continue
        if a.get("accion") not in ACCIONES:
            err(f"{p}: accion debe ser una de {sorted(ACCIONES)}")
        if ag not in ags:
            err(f"{p}: agente '{ag}' no existe")
        if ola not in olas:
            err(f"{p}: ola '{ola}' no existe")
        k = (p, ola)
        if k in claves:
            err(f"{p}: aparece dos veces en la ola {ola} (un archivo, un dueño por ola)")
        claves[k] = a
        if ag in ags and ags[ag].get("repo") in repos:
            carpeta = repos[ags[ag]["repo"]]["carpeta"].rstrip("/") + "/"
            if not p.startswith(carpeta):
                aviso(f"{p}: no está dentro del repo de {ag} ({carpeta})")
        if a.get("accion") == "crear" and not a.get("ancla") and not a.get("nota"):
            aviso(f"{p}: se crea sin ancla («imita a…») ni nota; el agente tendrá que inventar la estructura")
        if " · " in p or "," in p:
            aviso(f"{p}: parece agrupar varios archivos; usa una entrada por archivo")

    # tareas
    tids = unicos(d["TAREAS"], "id", "TAREAS")
    tmap = {t["id"]: t for t in d["TAREAS"]}
    asignado = {}
    for t in d["TAREAS"]:
        i = t["id"]
        if t.get("agente") not in ags:
            err(f"{i}: agente '{t.get('agente')}' no existe")
        if t.get("ola") not in olas:
            err(f"{i}: ola '{t.get('ola')}' no existe")
        if t.get("modelo") and t["modelo"] not in MODELOS:
            err(f"{i}: modelo debe ser uno de {sorted(MODELOS)}")
        if not t["archivos"]:
            err(f"{i}: sin archivos")
        if not t["pasos"]:
            err(f"{i}: sin pasos")
        if not t["aceptacion"]:
            err(f"{i}: sin criterio «Listo cuando»")
        if not t["comandos"]:
            err(f"{i}: sin comandos de verificación (el verificador no tendría nada que correr)")
        for cmd in t["comandos"]:
            if re.match(r"\s*(Set-Location|cd)\b", cmd, re.I):
                aviso(f"{i}: el comando «{cmd}» cambia de carpeta; los comandos ya corren en la raíz del repo")
        for p in t["archivos"]:
            a = claves.get((p, t.get("ola")))
            if not a:
                err(f"{i}: archivo {p} no está en ARCHIVOS para la ola {t.get('ola')}")
                continue
            if a.get("agente") != t.get("agente"):
                err(f"{i}: archivo {p} pertenece a {a.get('agente')}, no a {t.get('agente')}")
            if (p, t.get("ola")) in asignado:
                err(f"{p}: lo tienen dos tareas ({asignado[(p, t.get('ola'))]} y {i})")
            asignado[(p, t.get("ola"))] = i
        for e in t["endpoints"]:
            if e not in eps:
                err(f"{i}: endpoint '{e}' no existe")
        for dep in t["depende"]:
            if dep not in tmap:
                err(f"{i}: depende de '{dep}', que no existe")
                continue
            o = tmap[dep]
            if not (o.get("ola", 99) < t.get("ola", -1) or (o.get("ola") == t.get("ola") and o.get("agente") == t.get("agente"))):
                err(f"{i}: depende de {dep}, que no es de una ola anterior ni del mismo agente en la misma ola")
        n = len(t["pasos"])
        if n > 9:
            aviso(f"{i}: {n} pasos; probablemente son dos tareas")
    for k in claves:
        if k not in asignado:
            err(f"{k[0]} (ola {k[1]}): ninguna tarea lo tiene")

    # ciclos
    estado = {}

    def visita(x, pila):
        estado[x] = 1
        for y in tmap[x]["depende"]:
            if y not in tmap:
                continue
            if estado.get(y) == 1:
                err("Ciclo de dependencias: " + " → ".join(pila + [y]))
            elif not estado.get(y):
                visita(y, pila + [y])
        estado[x] = 2

    for x in tmap:
        if not estado.get(x):
            visita(x, [x])

    # pantallas
    pids = unicos(d["PANTALLAS"], "id", "PANTALLAS")
    for t in d["TAREAS"]:
        for p in t["pantallas"]:
            if p not in pids:
                err(f"{t['id']}: pantalla '{p}' no existe")
    for p in d["PANTALLAS"]:
        if not any(p["id"] in t["pantallas"] for t in d["TAREAS"]):
            err(f"Pantalla {p['id']}: ninguna tarea la implementa")
        ids = {e.get("id") for e in p["estados"]}
        faltan = [e for e in ESTADOS_BASE if e not in ids]
        if faltan and not p.get("estados_omitidos"):
            aviso(f"Pantalla {p['id']}: faltan estados {faltan} (o explica en 'estados_omitidos' por qué no aplican)")
        for e in p["endpoints"]:
            if e not in eps:
                err(f"Pantalla {p['id']}: endpoint '{e}' no existe")
        for f in p["fixtures"]:
            if f not in fx:
                err(f"Pantalla {p['id']}: fixture '{f}' no existe")
        if not p["componentes"]:
            aviso(f"Pantalla {p['id']}: sin componentes a reutilizar; el agente inventará estilos")
        if not p.get("wireframe"):
            aviso(f"Pantalla {p['id']}: sin wireframe")

    # pruebas
    for pr in d["PRUEBAS"]:
        a, w, ps = pr.get("archivo"), pr.get("escribe"), pr.get("pasa")
        if w not in tmap:
            err(f"Prueba {a}: 'escribe' = '{w}' no es una tarea")
            continue
        if a not in tmap[w]["archivos"]:
            err(f"Prueba {a}: no está en los archivos de {w}, que la escribe")
        if ps and ps not in tmap:
            err(f"Prueba {a}: 'pasa' = '{ps}' no es una tarea")
        elif ps and ps != w and tmap[ps].get("ola", 0) <= tmap[w].get("ola", 0):
            err(f"Prueba {a}: la escribe {w} y la debe pasar {ps}, que no es de una ola posterior")
        elif not ps or ps == w:
            aviso(f"Prueba {a}: la escribe la misma tarea que la debe pasar ({w}); preferible escribirla en la Ola 0")
        if not pr.get("casos"):
            err(f"Prueba {a}: sin casos")

    # secretos
    for hit in SECRETO.finditer(json.dumps(d, ensure_ascii=False)):
        err(f"Posible secreto en el plan: «{hit.group(0)[:40]}…». Usa solo nombres de variables de entorno.")

    # contra el código real
    if repo_raiz:
        raiz = Path(repo_raiz)
        if not raiz.is_dir():
            err(f"--repo {raiz} no es una carpeta")
            return
        creados = {}  # archivo -> primera ola en que se crea (puede modificarse en olas posteriores)
        for a in d["ARCHIVOS"]:
            if a.get("accion") == "crear":
                creados[a["path"]] = min(creados.get(a["path"], 99), a.get("ola", 0))
        for a in d["ARCHIVOS"]:
            p = raiz / a["path"]
            previo = creados.get(a["path"], 99) < a.get("ola", 0)
            if a.get("accion") in ("modificar", "reescribir", "eliminar", "mover") and not p.exists() and not previo:
                err(f"{a['path']}: acción '{a['accion']}' pero el archivo no existe en el repo")
            if a.get("accion") == "crear" and p.exists():
                aviso(f"{a['path']}: acción 'crear' pero ya existe; ¿debería ser 'modificar'?")
            if a.get("ancla") and not (raiz / a["ancla"]).exists():
                err(f"{a['path']}: el ancla {a['ancla']} no existe en el repo")
        for p in d["PANTALLAS"]:
            for cpt in p["componentes"]:
                for lado in ("web", "movil"):
                    r = cpt.get(lado + "_ruta")
                    if r and not (raiz / r).exists():
                        err(f"Pantalla {p['id']}: componente {cpt.get('nombre')} ({lado}) no existe en {r}")
        for r in d["REPOS"]:
            if r.get("guia") and not (raiz / r["guia"]).exists():
                aviso(f"Repo {r['id']}: la guía {r['guia']} no existe; créala o corrige la ruta")


# ---------------------------------------------------------------- generadores
def info_tarea(d):
    ags = {a["id"]: a for a in d["AGENTES"]}
    repos = {r["id"]: r for r in d["REPOS"]}
    arch = {(a["path"], a["ola"]): a for a in d["ARCHIVOS"]}
    return ags, repos, arch


def seccion_pantalla(d, p, nivel=2):
    h = "#" * nivel
    hh = "#" * (nivel + 1)
    tareas = [t["id"] for t in d["TAREAS"] if p["id"] in t["pantallas"]]
    o = [f"{h} {p['id']} · {p.get('titulo', '')}\n"]
    meta = []
    if p.get("ruta"):
        meta.append(f"Ruta: {c(p['ruta'])}")
    if p["endpoints"]:
        meta.append("Endpoints: " + ", ".join(p["endpoints"]))
    if tareas:
        meta.append("Tareas: " + ", ".join(tareas))
    if meta:
        o.append(" · ".join(meta) + "\n")
    if p.get("proposito"):
        o.append(f"\n{p['proposito']}\n")
    if p["roles"]:
        o.append(f"\n{hh} Quién la usa\n\n" + tabla(["Rol", "Qué puede hacer"], [[r.get("rol"), r.get("puede")] for r in p["roles"]]))
    if p.get("wireframe"):
        o.append(f"\n{hh} Estructura\n\n```text\n{p['wireframe'].rstrip()}\n```\n")
    if p["componentes"]:
        o.append(f"\n{hh} Componentes a reutilizar (no inventes otros)\n\n" + tabla(
            ["Elemento", "Web", "Móvil"],
            [[x.get("nombre"),
              " ".join(filter(None, [c(x["web"]) if x.get("web") else "", c(x["web_ruta"]) if x.get("web_ruta") else ""])) or "—",
              " ".join(filter(None, [c(x["movil"]) if x.get("movil") else "", c(x["movil_ruta"]) if x.get("movil_ruta") else ""])) or "—"]
             for x in p["componentes"]]))
    if p["estados"]:
        o.append(f"\n{hh} Estados\n\n" + tabla(["Estado", "Qué se muestra", "Texto exacto"],
                                              [[x.get("id"), x.get("muestra", ""), x.get("texto", "")] for x in p["estados"]]))
    if p.get("estados_omitidos"):
        o.append(f"\nEstados que no aplican: {p['estados_omitidos']}\n")
    if p["textos"]:
        o.append(f"\n{hh} Textos exactos\n\n" + tabla(["Dónde", "Texto"], [[x.get("donde"), x.get("texto")] for x in p["textos"]]))
    rs = p["responsivo"]
    if rs:
        nombres = {"web": "Web", "movil": "Móvil", "tablet": "Tablet"}
        o.append(f"\n{hh} Responsivo\n\n" + lista([f"**{nombres.get(k, k.capitalize())}:** {v}" for k, v in rs.items()]))
    if p["fixtures"]:
        o.append(f"\nDatos de ejemplo: " + ", ".join(c(f"contrato/fixtures/{f}.json") for f in p["fixtures"]) + "\n")
    ref = [x for x in (p.get("captura"), p.get("maqueta")) if x]
    if ref:
        o.append("\nReferencia visual: " + " · ".join(c(x) for x in ref) + "\n")
    return "".join(o)


def gen_enmaquetado(d):
    m = d["META"]
    o = [f"# Enmaquetado · {m['titulo']}\n\n",
         f"Guía visual del paquete {c(m['carpeta'])} (v{m['version']}, {m['fecha']}). Cada pantalla se arma con los componentes que ya existen; "
         "los estados y textos de esta guía son obligatorios y no se cambian sin acuerdo.\n"]
    if d["META"].get("sistema_visual"):
        o.append(f"\nSistema visual: {d['META']['sistema_visual']}\n")
    if not d["PANTALLAS"]:
        o.append("\nEste paquete no tiene pantallas.\n")
    for p in d["PANTALLAS"]:
        o.append("\n" + seccion_pantalla(d, p))
    return "".join(o)


def filas_endpoints(eps):
    return [[e["id"], e.get("metodo"), c(e.get("ruta")), e.get("permiso", "—"), e.get("entrada", "—"), e.get("salida", "—"), ", ".join(e.get("errores", [])) or "—"] for e in eps]


def gen_contrato(d):
    m, ct = d["META"], d["CONTRATO"]
    o = [f"# Contrato · {m['titulo']}\n\n"]
    if ct.get("openapi"):
        o.append(f"Fuente de verdad: {c(ct['openapi'])}, exportado de los esquemas del backend. Si este documento y el OpenAPI difieren, manda el OpenAPI y se corrige este documento.\n\n")
    else:
        o.append("Este documento fija los nombres que cruzan de un repo a otro. Nadie los cambia sin acuerdo.\n\n")
    if ct["endpoints"]:
        o.append("## Endpoints\n\n" + tabla(["ID", "Método", "Ruta", "Permiso", "Entrada", "Salida", "Errores"], filas_endpoints(ct["endpoints"])))
    if ct["errores"]:
        o.append("\n## Errores\n\n" + tabla(["Código", "HTTP", "Cuándo"], [[c(e.get("codigo")), e.get("http"), e.get("cuando")] for e in ct["errores"]]))
    if ct["datos"]:
        o.append("\n## Datos y permisos\n\n" + tabla(["Elemento", "Detalle"], [[c(x.get("elemento")), x.get("detalle")] for x in ct["datos"]]))
    if ct["fixtures"]:
        o.append("\n## Fixtures\n\nDatos de ejemplo: la UI los usa como simulación y las pruebas del backend comprueban que sus respuestas tienen esta forma.\n\n" +
                 tabla(["Nombre", "Archivo", "Endpoint", "Tipo"], [[n, c(f"contrato/fixtures/{n}.json"), f.get("endpoint", "—"), f.get("tipo")] for n, f in ct["fixtures"].items()]))
    if ct["otros"]:
        o.append("\n## Otros acuerdos\n\n" + lista(ct["otros"]))
    return "".join(o)


def carpeta_ola(d, n):
    """Subcarpeta de tareas por ola si META.tareas_por_ola es true: ola-0-contrato, ola-1-implementacion…"""
    if not d["META"].get("tareas_por_ola"):
        return ""
    import unicodedata
    tit = next((o.get("titulo", "") for o in d["OLAS"] if o.get("n") == n), "")
    pal = unicodedata.normalize("NFKD", tit.split()[0] if tit.split() else "ola").encode("ascii", "ignore").decode().lower()
    return f"ola-{n}-{pal}/"


def ruta_tarea(d, t):
    return f"tareas/{carpeta_ola(d, t.get('ola'))}{t['id']}.md"


def gen_plan(d):
    m, tz = d["META"], d["TRAZABILIDAD"]
    ags, repos, _ = info_tarea(d)
    o = [f"# {m['titulo']}\n\n",
         f"v{m['version']} · {m['fecha']} · {m['stack']}\n\n",
         f"**Alcance:** {m['alcance']}\n\n",
         f"Paquete: este plan · [ENMAQUETADO.md](ENMAQUETADO.md) · [CONTRATO.md](CONTRATO.md) · `tareas/` · `verificar.py`\n"]
    if m.get("fuente"):
        o.append(f"\nFuente del diagnóstico: {m['fuente']}\n")

    o.append("\n## 1. Trazabilidad\n\n")
    etiquetas = {"cu": "Caso de uso", "nombre": "Nombre", "paquete": "Paquete", "actores": "Actores", "precondicion": "Precondición"}
    filas = [[etiquetas[k], tz[k] if not isinstance(tz[k], list) else ", ".join(tz[k])] for k in etiquetas if tz.get(k)]
    o.append(tabla(["Campo", "Valor"], filas) if filas else "")
    for k, titulo in (("rn", "Reglas de negocio"), ("flujos", "Flujos alternos"), ("requisitos", "Requisitos")):
        if tz.get(k):
            o.append(f"\n**{titulo}**\n\n" + tabla(["ID", "Texto"], [[x.get("id"), x.get("texto")] for x in tz[k]]))

    if d["DIAGNOSTICO"]:
        ico = {"ok": "Listo", "warn": "Revisar", "bloq": "Bloqueante", "info": "Nota"}
        o.append("\n## 2. Diagnóstico\n\n" + tabla(["Estado", "Hallazgo", "Detalle"], [[ico.get(x.get("estado"), x.get("estado")), x.get("titulo"), x.get("detalle")] for x in d["DIAGNOSTICO"]]))

    o.append("\n## 3. Agentes\n\n" + tabla(["ID", "Nombre", "Repo", "Rama", "Modelo sugerido"],
                                         [[a["id"], a.get("nombre"), c(repos.get(a.get("repo"), {}).get("carpeta", a.get("repo"))), c(a.get("rama", "—")), a.get("modelo", "—")] for a in d["AGENTES"]]))

    o.append("\n## 4. Olas\n\n")
    cab = ["Agente"] + [f"Ola {x['n']} · {x.get('titulo', '')}" for x in d["OLAS"]]
    filas = []
    for a in d["AGENTES"]:
        fila = [f"{a['id']} {a.get('nombre', '')}"]
        for ola in d["OLAS"]:
            ts = [t["id"] for t in d["TAREAS"] if t.get("agente") == a["id"] and t.get("ola") == ola["n"]]
            fila.append(", ".join(ts) or "—")
        filas.append(fila)
    o.append(tabla(cab, filas))
    o.append("\n" + lista([f"**Ola {x['n']}** deja: {x.get('salida', '')}" for x in d["OLAS"]]))

    owner = {}
    for t in d["TAREAS"]:
        for p in t["archivos"]:
            owner[(p, t.get("ola"))] = t["id"]
    o.append("\n## 5. Matriz de archivos\n\n" + tabla(["Archivo", "Acción", "Dueño", "Ola", "Tarea", "Imita a (ancla) · nota"],
                                                  [[c(a["path"]), a.get("accion"), a.get("agente"), a.get("ola"), owner.get((a["path"], a.get("ola")), "—"),
                                                    " · ".join(filter(None, [c(a["ancla"]) if a.get("ancla") else "", a.get("nota", "")])) or "—"] for a in d["ARCHIVOS"]]))

    o.append("\n## 6. Tareas\n\n" + tabla(["ID", "Agente", "Ola", "Título", "Depende de", "Pantallas", "Modelo"],
                                         [[f"[{t['id']}]({ruta_tarea(d, t)})", t.get("agente"), t.get("ola"), t.get("titulo"), ", ".join(t["depende"]) or "—", ", ".join(t["pantallas"]) or "—", t.get("modelo") or ags.get(t.get("agente"), {}).get("modelo", "—")] for t in d["TAREAS"]]))

    if d["PRUEBAS"]:
        o.append("\n## 7. Pruebas de aceptación\n\n" + tabla(["Archivo", "La escribe", "La pone en verde", "Casos"],
                                                          [[c(p["archivo"]), p.get("escribe"), p.get("pasa") or p.get("escribe"), len(p.get("casos", []))] for p in d["PRUEBAS"]]))

    o.append("\n## 8. Criterio de finalización global\n\n")
    o.append(f"Cada tarea termina con `python {m['carpeta']}/verificar.py <ID>` en OK. El caso de uso termina cuando, además, la suite completa de cada repo pasa:\n\n")
    for r in d["REPOS"]:
        if r["suite"]:
            o.append(f"**{r['id']}** ({c(r['carpeta'])}):\n\n```\n" + "\n".join(r["suite"]) + "\n```\n\n")
    if d["FUERA_ALCANCE"]:
        o.append("## 9. Fuera de alcance\n\n" + lista(d["FUERA_ALCANCE"]))
    return "".join(o)


def gen_tarea(d, t):
    m, tz, ct = d["META"], d["TRAZABILIDAD"], d["CONTRATO"]
    ags, repos, arch = info_tarea(d)
    a = ags[t["agente"]]
    r = repos[a["repo"]]
    modelo = t.get("modelo") or a.get("modelo") or "—"
    dep = ", ".join(t["depende"]) or "—"
    o = [f"# {t['id']} · {t['titulo']}\n\n",
         tabla(["Agente", "Repo", "Ola", "Depende de", "Rama", "Modelo sugerido"],
               [[f"{a['id']} {a.get('nombre', '')}", c(r["carpeta"]), t["ola"], dep, c(a.get("rama", "—")), modelo]]),
         "\n"]
    lee = ["este archivo"]
    if r.get("guia"):
        lee.append(c(r["guia"]))
    o.append(f"**Lee solo:** {' y '.join(lee)}. Todo lo demás que necesitas está copiado aquí.\n\n")
    o.append("**No explores** el repositorio fuera de tus archivos y sus anclas. Si algo de esta tarea no cuadra con el código real, detente y anótalo en el cierre en vez de improvisar.\n")

    # contexto
    o.append("\n## Contexto\n\n" + m["alcance"].rstrip(".") + ".")
    if tz.get("cu"):
        o.append(f" Caso de uso {tz['cu']}" + (f" · {tz['nombre']}" if tz.get("nombre") else "") + ".")
    if tz.get("actores"):
        o.append(" Actores: " + ", ".join(tz["actores"]) + ".")
    o.append("\n")
    if tz.get("rn"):
        o.append("\n**Reglas de negocio**\n\n" + lista([f"{x['id']}: {x['texto']}" for x in tz["rn"]]))
    if tz.get("flujos"):
        o.append("\n**Flujos alternos**\n\n" + lista([f"{x['id']}: {x['texto']}" for x in tz["flujos"]]))

    # archivos
    o.append("\n## Archivos que puedes tocar (solo estos)\n\nRutas relativas a la raíz del código. Para crear un archivo, abre su ancla y copia su estructura, nombres y estilo.\n\n")
    filas = []
    for p in t["archivos"]:
        x = arch[(p, t["ola"])]
        filas.append([c(p), x.get("accion"), c(x["ancla"]) if x.get("ancla") else "—", x.get("nota", "")])
    o.append(tabla(["Archivo", "Acción", "Imita a (ancla)", "Nota"], filas))

    o.append("\n## Pasos\n\n" + lista(t["pasos"], num=True))

    # contrato
    eids = list(dict.fromkeys(t["endpoints"] + [e for p in d["PANTALLAS"] if p["id"] in t["pantallas"] for e in p["endpoints"]]))
    eps = [e for e in ct["endpoints"] if e["id"] in eids]
    if eps or t.get("datos"):
        o.append("\n## Contrato que usas\n\nCopiado de `CONTRATO.md`. Estos nombres no se cambian sin acuerdo.\n\n")
        if eps:
            o.append(tabla(["ID", "Método", "Ruta", "Permiso", "Entrada", "Salida", "Errores"], filas_endpoints(eps)))
            codigos = {cd for e in eps for cd in e.get("errores", [])}
            errs = [e for e in ct["errores"] if e.get("codigo") in codigos]
            if errs:
                o.append("\n" + tabla(["Error", "HTTP", "Cuándo"], [[c(e["codigo"]), e.get("http"), e.get("cuando")] for e in errs]))
        if t.get("datos") and ct["datos"]:
            o.append("\n" + tabla(["Elemento", "Detalle"], [[c(x.get("elemento")), x.get("detalle")] for x in ct["datos"]]))
        fxs = [(n, f) for n, f in ct["fixtures"].items() if f.get("endpoint") in eids]
        for n, f in fxs:
            txt = json.dumps(f["datos"], ensure_ascii=False, indent=2)
            ruta = f"{m['carpeta']}/contrato/fixtures/{n}.json"
            if len(txt) <= 1500:
                o.append(f"\nFixture {c(n)} ({f.get('tipo')} de {f.get('endpoint')}) · {c(ruta)}\n\n```json\n{txt}\n```\n")
            else:
                o.append(f"\nFixture {c(n)} ({f.get('tipo')} de {f.get('endpoint')}): {c(ruta)}\n")

    # pantallas
    pant = [p for p in d["PANTALLAS"] if p["id"] in t["pantallas"]]
    if pant:
        o.append("\n## Pantallas\n\nCopiadas de `ENMAQUETADO.md`. Implementa todos los estados. Puedes mejorar detalles visuales solo dentro de los componentes y variables del tema que ya existen, y anótalo en el cierre.\n")
        for p in pant:
            o.append("\n" + seccion_pantalla(d, p, nivel=3))

    # pruebas
    esc = [p for p in d["PRUEBAS"] if p.get("escribe") == t["id"]]
    pas = [p for p in d["PRUEBAS"] if (p.get("pasa") or p.get("escribe")) == t["id"] and p.get("escribe") != t["id"]]
    if esc or pas:
        o.append("\n## Pruebas\n")
        for p in esc:
            dueno = p.get("pasa") or t["id"]
            nota = "" if dueno == t["id"] else f" (las escribes ahora; deben fallar hasta que {dueno} implemente)"
            o.append(f"\n**Escribes** {c(p['archivo'])}{nota}:\n\n" + lista(p["casos"]))
        for p in pas:
            o.append(f"\n**Debes poner en verde** {c(p['archivo'])} (la escribió {p['escribe']}; no la modifiques salvo error evidente, y si lo haces anótalo):\n\n" + lista(p["casos"]))

    # listo
    ver = f"python {m['carpeta']}/verificar.py {t['id']}"
    o.append("\n## Listo cuando\n\n" + lista(t["aceptacion"] + [f"{c(ver)} termina en **OK**: comprueba que solo tocaste tus archivos y corre, en la raíz de {c(r['carpeta'])}:"]))
    o.append("\n```\n" + "\n".join(t["comandos"]) + "\n```\n")
    o.append(f"\nLos comandos son de {m['shell']}. Se ejecuta desde la raíz del código (la carpeta que contiene {c(r['carpeta'])}).\n")

    reglas = d["REGLAS"] + r["reglas"]
    if reglas:
        o.append("\n## Reglas\n\n" + lista(reglas))

    pref = m["prefijo_commit"].replace("{agente}", a["id"]).replace("{id}", t["id"])
    o.append(f"\n## Al terminar\n\n1. Commit en {c(a.get('rama', 'tu rama'))} con el prefijo {c(pref)}.\n"
             f"2. Agrega tu cierre al final de {c(m['bitacora'])} con este formato exacto:\n\n"
             f"```markdown\n### {t['id']} · <fecha> · {a['id']}\n- Archivos: <lista>\n- Verificación: {ver} → OK\n- Desviaciones del plan: <o «ninguna»>\n- Mejoras propuestas: <o «ninguna»; no las apliques fuera de tu alcance>\n```\n")
    return "".join(o)


def gen_verificacion(d, t):
    ags, repos, _ = info_tarea(d)
    r = repos[ags[t["agente"]]["repo"]]
    pref = r["carpeta"].rstrip("/") + "/"
    return {
        "id": t["id"],
        "titulo": t["titulo"],
        "repo": r["carpeta"].rstrip("/"),
        "rama_base": d["META"]["rama_base"],
        "shell": d["META"]["shell"],
        "permitidos": [p[len(pref):] if p.startswith(pref) else p for p in t["archivos"]],
        "tambien_permitidos": r["tambien_permitidos"],
        "comandos": t["comandos"],
    }


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paquete")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--repo", help="raíz del código (carpeta que contiene los repos) para verificar rutas y anclas")
    ap.add_argument("--solo-validar", action="store_true")
    a = ap.parse_args()

    d = cargar(a.paquete)
    validar(d, a.repo)
    for x in avisos:
        print("AVISO:", x)
    for x in errores:
        print("ERROR:", x)
    if errores:
        print(f"\n{len(errores)} errores, {len(avisos)} avisos. No se generó nada.")
        sys.exit(1)
    if a.solo_validar:
        print(f"OK · {len(avisos)} avisos")
        return

    sal = Path(a.salida)
    for sub in ("tareas", "verificacion", "contrato/fixtures"):
        p = sal / sub
        if p.exists():
            shutil.rmtree(p)
        p.mkdir(parents=True)
    (sal / "PLAN.md").write_text(gen_plan(d), encoding="utf-8")
    (sal / "ENMAQUETADO.md").write_text(gen_enmaquetado(d), encoding="utf-8")
    (sal / "CONTRATO.md").write_text(gen_contrato(d), encoding="utf-8")
    for n, f in d["CONTRATO"]["fixtures"].items():
        (sal / "contrato/fixtures" / f"{n}.json").write_text(json.dumps(f["datos"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for t in d["TAREAS"]:
        dest = sal / ruta_tarea(d, t)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(gen_tarea(d, t), encoding="utf-8")
        (sal / "verificacion" / f"{t['id']}.json").write_text(json.dumps(gen_verificacion(d, t), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ver = Path(__file__).with_name("verificar.py")
    if ver.exists():
        shutil.copy(ver, sal / "verificar.py")
    else:
        aviso("No encontré verificar.py junto al script; cópialo a mano al paquete")
    src = Path(a.paquete).resolve()
    if src.parent != sal.resolve():
        shutil.copy(src, sal / "paquete.json")

    tam = {p.name: len(p.read_text(encoding="utf-8")) for p in sorted((sal / "tareas").rglob("*.md"))}
    print(f"OK · {len(d['TAREAS'])} tareas · {len(d['PANTALLAS'])} pantallas · {len(d['CONTRATO']['fixtures'])} fixtures · {len(avisos)} avisos")
    print("Tamaño de cada tarea (≈ tokens):", ", ".join(f"{k[:-3]} {v // 4}" for k, v in tam.items()))


if __name__ == "__main__":
    main()
