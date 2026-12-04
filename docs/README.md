# Documentación de UbicaUAGRM

Planes de trabajo por **etapa**. Cada etapa es un paquete multiagente independiente; dentro, las tareas están separadas por **ola** (la ola N empieza cuando la N−1 está fusionada en `main`).

```text
docs/
├─ README.md                    este índice y tablero de control
├─ bitacora-agentes.md          cierre de cada tarea (lo escribe el agente al terminar)
├─ 00-fundamentos/
│  └─ postgis-componentes.md    PostgreSQL + PostGIS en Supabase: qué pieza hace qué
├─ etapa-1-portal/              portal público, acceso del personal, panel y admin
│  ├─ PLAN.md                   diagnóstico, agentes, olas, matriz de archivos y pruebas
│  ├─ ENMAQUETADO.md            pantallas, estados y textos exactos
│  ├─ CONTRATO.md               rutas, errores, datos y fixtures
│  ├─ contrato/fixtures/        JSON de ejemplo que validan las pruebas
│  ├─ tareas/
│  │  ├─ ola-0-contrato/        O0.1 · W0.1 · W0.2 · W0.3
│  │  ├─ ola-1-implementacion/  O1.1 · O1.2 · W1.1 · W1.2 · W1.3 · W1.4 · W1.5
│  │  └─ ola-2-integracion/     Q2.1
│  ├─ verificacion/             configuración de verificar.py por tarea
│  ├─ verificar.py              python UbicaUAGRM/docs/etapa-1-portal/verificar.py <ID>
│  ├─ capturas/                 referencia visual (claro, oscuro, móvil)
│  ├─ maqueta/maqueta-CU-01.html  enmaquetado navegable (abrir en el navegador)
│  └─ paquete.json              fuente única del paquete (no edites los .md generados)
└─ _kit/construir_paquete.py    regenera un paquete desde su paquete.json
```

## Tablero de control

| Etapa | Alcance | Estado |
|---|---|---|
| 0 · Base | Estructura Django, configuración por `.env`, PostGIS activo, comandos `verificar` y `proteger_tablas` | Hecha |
| **1 · Portal** | Modelo común (grupo, sede, edificio, unidad, tipo de ambiente, ambiente), importador del GeoPackage, portal público con búsqueda y QR, acceso del personal, panel por grupo, admin con mapa | **Planificada · lista para la Ola 0** |
| 2 · Capas complementarias | Puntos de interés, áreas, vías y fotos | Pendiente |
| 3 · Herramientas SIG | Consultas por atributos y por ubicación, buffer, crear capa desde selección | Pendiente |
| 4 · Salidas | Rutas (ítem 22), layout e impresión del plano | Pendiente |

### Etapa 1 · avance por tarea

Marca `[x]` cuando `verificar.py <ID>` dé **OK** y el cierre esté en la bitácora.

| Ola | Tarea | Agente | Estado |
|---|---|---|---|
| 0 | O0.1 Modelo de datos, reglas y pruebas de datos | A1 | [ ] |
| 0 | W0.1 Rutas del portal y sistema visual con tema | A2 | [ ] |
| 0 | W0.3 Pruebas del portal público y la API | A2 | [ ] |
| 0 | W0.2 Formularios y pruebas de acceso y panel | A3 | [ ] |
| — | Fusionar ramas de la Ola 0 en `main` | Responsable | [ ] |
| 1 | O1.1 Cálculos al guardar e importador | A1 | [ ] |
| 1 | O1.2 Admin con mapa, marca y roles | A1 | [ ] |
| 1 | W1.1 API del mapa y búsqueda | A2 | [ ] |
| 1 | W1.2 Portal público | A2 | [ ] |
| 1 | W1.3 Ficha con QR y 404 | A2 | [ ] |
| 1 | W1.4 Acceso del personal | A3 | [ ] |
| 1 | W1.5 Panel y edición con mapa | A3 | [ ] |
| — | Fusionar ramas de la Ola 1 en `main` | Responsable | [ ] |
| 2 | Q2.1 Retirar Office, limpiar y suite completa | A1 | [ ] |

## Cómo se ejecuta una tarea

1. Antes de la Ola 0 (una sola vez, en la raíz de `UbicaUAGRM`): `git init -b main`, `git add -A`, `git commit -m "Base del proyecto y plan etapa 1"`. Confirma `manage.py verificar` en verde.
2. A cada agente: «Ejecuta `docs/etapa-1-portal/tareas/<ola>/<ID>.md`». Trabaja en su rama `feat/cu-01-portal-A<n>`.
3. Al terminar, el agente corre `python UbicaUAGRM/docs/etapa-1-portal/verificar.py <ID>` y escribe su cierre en `bitacora-agentes.md`.
4. Cuando todas las tareas de una ola están en OK, fusiona sus ramas en `main` y recién entonces lanza la siguiente ola.

## Cambiar un plan

Edita `paquete.json` de la etapa, sube `META.version` y regenera desde la carpeta que contiene `UbicaUAGRM`:

```powershell
python UbicaUAGRM\docs\_kit\construir_paquete.py UbicaUAGRM\docs\etapa-1-portal\paquete.json --salida UbicaUAGRM\docs\etapa-1-portal --repo .
```
