#!/usr/bin/env python3
"""Verificador de tareas · kit v2 del skill plan-trabajo-multiagente.

Uso (desde la raíz del código, la carpeta que contiene los repos):
    python docs/<paquete>/verificar.py <ID> [--base main] [--raiz <carpeta>] [--sin-comandos]

Comprueba, para la tarea <ID>:
  1. Archivos: que en el repo de la tarea solo cambiaron sus archivos permitidos
     (commits desde la rama base + cambios sin commit + archivos nuevos sin seguimiento).
  2. Comandos: que cada comando de verificación termina con código 0.
Termina con código 0 y «OK» si todo pasa; con código 1 si algo falla.
"""
import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass


def git(args, cwd):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.strip()


def cambiados(repo, base):
    out, notas = set(), []
    ok, top = git(["rev-parse", "--is-inside-work-tree"], repo)
    if ok != 0:
        return None, ["La carpeta del repo no es un repositorio git"]
    code, mb = git(["merge-base", base, "HEAD"], repo)
    if code == 0 and mb:
        _, s = git(["diff", "--name-only", "--relative", f"{mb}", "HEAD"], repo)
        out.update(x for x in s.splitlines() if x)
    else:
        notas.append(f"No encontré la rama base «{base}»: solo reviso cambios sin commit (usa --base <rama>)")
    for args in (["diff", "--name-only", "--relative"], ["diff", "--name-only", "--relative", "--cached"], ["ls-files", "--others", "--exclude-standard"]):
        _, s = git(args, repo)
        out.update(x for x in s.splitlines() if x)
    return sorted(out), notas


def permitido(path, reglas):
    p = path.replace("\\", "/")
    for r in reglas:
        r = r.replace("\\", "/")
        if p == r or (r.endswith("/") and p.startswith(r)) or fnmatch.fnmatch(p, r):
            return True
    return False


def ejecutar(cmd, cwd, shell_decl):
    if shell_decl.lower().startswith("power"):
        exe = "powershell" if os.name == "nt" else (shutil.which("pwsh") and "pwsh")
        if exe:
            return subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd], cwd=cwd).returncode
        print("  (PowerShell no está disponible: lo corro con bash)")
    if os.name == "nt":
        return subprocess.run(cmd, cwd=cwd, shell=True).returncode
    return subprocess.run(["bash", "-c", cmd], cwd=cwd).returncode


def buscar_repo(nombre, desde, raiz=None):
    if raiz:
        p = Path(raiz) / nombre
        return p if p.is_dir() else None
    for base in [Path.cwd(), *Path.cwd().parents, desde, *desde.parents]:
        if (base / nombre).is_dir():
            return base / nombre
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id")
    ap.add_argument("--base", help="rama base contra la que comparar (por defecto la del plan)")
    ap.add_argument("--raiz", help="carpeta que contiene los repos (por defecto se busca hacia arriba)")
    ap.add_argument("--sin-comandos", action="store_true", help="solo revisar archivos tocados")
    a = ap.parse_args()

    aqui = Path(__file__).resolve().parent
    cfg_path = aqui / "verificacion" / f"{a.id}.json"
    if not cfg_path.exists():
        disponibles = ", ".join(sorted(p.stem for p in (aqui / "verificacion").glob("*.json")))
        sys.exit(f"No existe la tarea {a.id}. Disponibles: {disponibles}")
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    repo = buscar_repo(cfg["repo"], aqui, a.raiz)
    if not repo:
        sys.exit(f"No encontré la carpeta {cfg['repo']}. Ejecuta desde la raíz del código o usa --raiz")

    print(f"Tarea {cfg['id']} · {cfg['titulo']}\nRepo: {repo}\n")
    fallas = 0

    print("1. Archivos tocados")
    lista, notas = cambiados(repo, a.base or cfg.get("rama_base", "main"))
    for n in notas:
        print("   aviso:", n)
    if lista is None:
        fallas += 1
    else:
        reglas = cfg["permitidos"] + cfg.get("tambien_permitidos", [])
        fuera = [p for p in lista if not permitido(p, reglas)]
        dentro = [p for p in lista if permitido(p, reglas)]
        for p in dentro:
            print("   ok    ", p)
        for p in fuera:
            print("   FUERA ", p)
        sin_tocar = [p for p in cfg["permitidos"] if not p.endswith("/") and p not in lista]
        for p in sin_tocar:
            print("   aviso: no cambió", p)
        if fuera:
            fallas += 1
            print(f"   FALLA: {len(fuera)} archivo(s) fuera de la tarea. Revierte esos cambios o anótalos en el cierre y avisa.")
        elif not lista:
            print("   aviso: no hay cambios")

    if not a.sin_comandos:
        print("\n2. Comandos")
        for cmd in cfg["comandos"]:
            print(f"   $ {cmd}", flush=True)
            code = ejecutar(cmd, repo, cfg.get("shell", "bash"))
            print(f"   {'ok' if code == 0 else 'FALLA'} (código {code})\n", flush=True)
            if code != 0:
                fallas += 1

    print("OK" if not fallas else f"FALLA · {fallas} comprobación(es) no pasaron")
    sys.exit(0 if not fallas else 1)


if __name__ == "__main__":
    main()
