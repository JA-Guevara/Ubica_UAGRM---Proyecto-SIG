# Revisión de la documentación del proyecto · 04/12/2026

Análisis cruzado de todos los documentos del proyecto UbicaUAGRM contra el código que hay hoy en la carpeta.

## 1. Qué se revisó

| # | Documento | Dónde está | Qué es | Estado |
|---|---|---|---|---|
| D1 | Diseño BD SIG UAGRM v1.0 (grupo Rectorado 2) | `Proyecto\Diseno-BD-SIG-UAGRM.docx` | Modelo de datos común para los 22 grupos: tablas, convenciones de código, reglas, vistas y plantilla de campos | **Vigente: es la norma** |
| D2 | Modelo de dominio (Enterprise Architect) | `Proyecto\Modelo de Dominio - Base de datos SIG UAGRM.png` | Diagrama de clases de D1 | Vigente |
| D3 | Requerimientos del sistema | Documento de Claude «SIG UAGRM – Requerimientos del sistema» | Objetivos, alcance, 35 RF, 15 RNF, capas | **Desactualizado** |
| D4 | Pizarra de arquitectura | Pizarra de Claude «SIG web UAGRM · Capa 5» | Componentes, capas y preguntas abiertas | **Desactualizada** |
| D5 | README del repositorio | `UbicaUAGRM\README.md` | Puesta en marcha, rutas y tema | Casi al día |
| D6 | Guía para agentes | `UbicaUAGRM\CLAUDE.md` | Estructura, comandos y reglas | Al día |
| D7 | Índice y tablero | `docs\README.md` | Etapas y avance por tarea | **El avance no refleja la realidad** |
| D8 | PostGIS en la nube | `docs\00-fundamentos\postgis-componentes.md` | Explicación de componentes | Al día |
| D9 | Paquete etapa 1 (v1.1) | `docs\etapa-1-portal\` (PLAN, CONTRATO, ENMAQUETADO, tareas, maquetas) | Plan multiagente | Al día, salvo los puntos 3.4 y 3.6 |
| D10 | Bitácora | `docs\bitacora-agentes.md` | Cierre de cada tarea | **Incompleta** |
| D11 | Datos | GeoPackage (8 edificios y 10 oficinas), GeoJSON de SIG_appweb (9 y 12), proyecto QGIS `vicerrectorado_capa5.qgz` | Fuentes de la capa 5 | **Hay dos versiones** |

El enunciado del proyecto (`PROYECTO_DE_SIG_2026.pdf`) no estaba disponible en esta sesión. Lo que se dice aquí de los ítems 21 y 22 sale de D3, que se escribió leyéndolo.

## 2. Resumen

1. **Hay dos visiones del sistema y solo una se está construyendo.**
   - D3 y D4 describen un «ArcMap 2.0» genérico: capas creadas por el usuario, campos dinámicos, editor, layout en PDF.
   - El plan (D9) y el código implementan el **modelo común fijo de D1**: tablas `edificio`, `ambiente`, `unidad`… con un portal y un panel.
   - Es la decisión correcta para integrarse con los 22 grupos, pero D3 y D4 no se actualizaron, y **cerca de la mitad de los requerimientos MVP de D3 no tienen etapa asignada**.
2. **La integración con los otros grupos tiene un riesgo concreto.** D1 exige los mismos nombres de tabla (`ambiente`, `edificio`…), pero Django los crea como `geodatos_ambiente`, `geodatos_edificio`… Hoy se corrige fácil, porque todavía no se migró a Supabase. Después cuesta más.
3. **D1 resuelve la duda de los códigos.** La convención común es `M145` y `CAMPUS-RTT` para edificios, y `CAMPUS-RTT-TIT` para ambientes. Los datos nuevos de QGIS (`MDV-007`, `VCR-008`) **no la cumplen** y hay que recodificarlos.
4. **El control de avance no es confiable.**
   - El código muestra todas las tareas hechas, incluida la Q2.1, pero la bitácora solo cierra 2 de 13 y el tablero tiene todo en `[ ]`.
   - **Nada se probó todavía:** GDAL no está instalado y `verificar.py` falló.
   - Hay 59 archivos sin commit en `main`.

## 3. Hallazgos en detalle

### 3.1 Modelo común (D1 y D2) contra el código

| # | Tema | D1 dice | El código tiene | Impacto | Recomendación |
|---|---|---|---|---|---|
| 1 | **Nombres de tabla** | `grupo`, `sede`, `edificio`, `unidad`, `tipo_ambiente`, `ambiente` | `geodatos_grupo`, `geodatos_sede`… (prefijo de Django) | **Alto:** rompe la promesa de «mismas tablas» | `Meta.db_table = 'ambiente'` (y las demás) **antes** del primer `migrate` en Supabase |
| 2 | Piso | `0` planta baja, `1` primer piso, **`−1` sótano** | `clean()` rechaza piso < 0 | Medio | Aceptar valores desde −1. La regla del plan (RN7) dice «0 a pisos−1» y se corrige igual |
| 3 | Sede del edificio | Obligatoria | `sede` puede quedar vacía | Bajo | Hacerla obligatoria en el formulario y el importador; en la base puede quedar opcional mientras se carga |
| 4 | Auditoría | `creado_en` y `actualizado_en` en **todas** las tablas | Solo en Edificio y Ambiente | Bajo | Agregarlos a Grupo, Sede, Unidad, TipoAmbiente y PerfilUsuario |
| 5 | Autoría en sede | `sede.grupo_id` (D2) | Sede sin grupo | Bajo | Agregar `grupo` opcional a Sede |
| 6 | Tipos de clave | `smallint` en grupo, sede y catálogos | `bigint` (`id` de Django), salvo Grupo | Bajo: solo importa si se comparte el SQL | Documentarlo; no cambiar |
| 7 | Precisión de área | `numeric(12,1)` | `Decimal(12,2)` | Ninguno | Dejar |
| 8 | Vistas y funciones | `v_leyenda`, `v_ambiente`, `buscar(texto)`, `ruta()`, `v_ambiente_fuera_de_edificio`… en SQL | Equivalentes en Django (selectors y API), no en SQL | Medio para integrar | Documentar el equivalente (tabla en 3.5). Si otro grupo necesita las vistas SQL, crearlas en una migración |
| 9 | Seguridad | «Cualquiera lee» por la API de Supabase; RLS solo para escribir | RLS cierra todo (`proteger_tablas`); se lee por **nuestra** API | Medio: otro grupo no puede leer nuestra base con supabase-js | Es válido. Declararlo: la lectura pública es `/api/mapa/…` |
| 10 | Tolerancia GPS | Hasta 10 m fuera se acepta y aparece en un control | Hasta 10 m se acepta; no hay listado de control | Bajo | Agregar el indicador «fuera del polígono» al panel (etapa 2) |
| 11 | Tecnología recomendada | React + Vite + supabase-js + Cloudflare | Django + Leaflet + Supabase | Ninguno | D1 dice que **solo la base es imprescindible**. Avisar al grupo Rectorado (2) |
| 12 | Plantilla ArcMap | Campos de 10 letras (`DESCRIP`, `VERIFICADO`, `GRUPO`), listas con `;`, booleanos `S`/`N`, unidad en CSV | El importador lee los nombres del GeoPackage (`descripcion`, `verificado_en`, `grupo_id`) y `unidades.json` | Medio: un shapefile de otro grupo no entraría | Que el importador acepte los dos nombres, `S`/`N` y la unidad en CSV con la plantilla |

Coinciden y están bien: códigos con `^[A-Z0-9-]+$`, `grupo_id` igual al número del tema, WGS84, MultiPolygon, catálogo `tipo_ambiente` con los 18 tipos y colores, área calculada con `geography`, sede automática desde el edificio, regla de 10 m con la distancia en el mensaje, `pisos ≥ 1`, `alias` y `servicios` como listas, y `verificado_en`.

### 3.2 Requerimientos (D3) contra lo que se construye

**Contradicción de fondo.** D3 propone un motor genérico (RF-01 crear capa vacía, RF-05 agregar campos, RF-23 capa desde selección, RNF-13 «capas nuevas sin programar»). D4 lo dibuja con tablas `capas · campos_capa · entidades`. El modelo común (D1) fija las tablas, y es lo que exige el docente para integrar.

Cómo cumplir lo que pide el docente con el modelo fijo:

- **Una capa** es una tabla del modelo con un filtro: por grupo, por tipo o por categoría. El panel de capas la prende y la apaga.
- **Crear capas** es cargar datos en las tablas del modelo (`importar`) o digitalizar.
- **«Crear capa desde selección»** es guardar una consulta con nombre, o exportarla a GeoJSON o shapefile.

Hay que reescribir D3 con este enfoque.

**Cobertura de los 25 RF MVP de D3:**

| Estado | RF |
|---|---|
| Hecho en la etapa 1 | RF-10 área automática · RF-17 búsqueda · RF-21 identificar · RF-27 celular · RF-28 QR · RF-30 inicio de sesión con roles · RF-31 usuarios por el admin |
| Parcial | RF-02 importar (solo GeoPackage, por consola) · RF-03 panel de capas (leyenda fija; la maqueta del visor lo resuelve) · RF-04 simbología por categoría (sin etiquetas configurables) · RF-08 tabla (en el panel; para el público solo en la maqueta) · RF-09 editar celdas (formularios del panel y del admin) · RF-11 a RF-13 edición (el admin con mapa permite mover puntos y vértices) · RF-22 buffer y más cercana (solo «cerca de mí»; la maqueta del visor lo completa) · RF-32 API GeoJSON (sin documentación OpenAPI) |
| **Sin etapa** | RF-01 crear capa · RF-06 eliminar capa · RF-18 Select by Attributes · RF-19 métodos de selección · RF-20 Select by Location · RF-23 capa desde selección · RF-25 y RF-26 layout y PDF |

Las consultas tipo ArcMap (RF-18 a RF-20 y RF-23) y el layout (RF-25 y RF-26) son **lo que más pesa en la defensa de una materia de SIG** y no tienen etapa. Van en la etapa 3 y la etapa 4 del tablero, que todavía no tienen plan.

**Otros puntos de D3 que ya no son ciertos:**

| D3 dice | Hoy |
|---|---|
| «La fuente oficial es el GeoPackage, porque los GeoJSON perdieron el horario» | Los GeoJSON de SIG_appweb son **los más nuevos** (12 oficinas, 9 edificios) y tienen bien el horario. La fuente oficial debe pasar a ser un GeoPackage nuevo hecho con esos datos |
| Edificios 8, oficinas 10 | 9 y 12 (se agregan DICIT y DEIS, y el edificio de DICIT) |
| Unidad «por crear» | Existe `unidades.json` con 10; faltan VICE-DICIT y VICE-DEIS |
| Esri como mapa base principal, OSM alternativo | El plan usa OSM por defecto y Esri como «Satélite». Unificar el criterio |
| RNF-11 Docker · RNF-12 OpenAPI · RNF-09 historial · RNF-14 respaldo diario | Ninguno tiene tarea. Pasarlos a etapas o marcarlos como deseables |
| Stack «Leaflet con Geoman y Turf» y API con Django REST Framework (D4) | El plan usa vistas Django con JSON propio, sin DRF ni Geoman. Está bien así, pero hay que corregirlo en el texto |

### 3.3 Pizarra de arquitectura (D4)

- Dibuja el motor genérico (`capas · campos_capa · entidades`), DRF, Geoman y el layout. Hay que redibujarla con el modelo común y las piezas reales:

  ```
  QGIS → importar_gpkg → PostGIS (tablas del modelo común)
                                   ├─ /api/mapa/… → portal Leaflet
                                   └─ panel y admin
  Mapas base externos (.env) → portal Leaflet
  ```

- Las preguntas abiertas siguen sin responder en la pizarra, aunque dos ya tienen respuesta:
  - **«¿Backend propio o Supabase?»:** Django con PostGIS en Supabase.
  - **«¿Se pueden publicar nombres y teléfonos?»:** sigue abierta. D3 (RNF-15) y D1 coinciden en que se publica el **cargo** y los datos personales solo con autorización.
- Los datos dicen «8 edificios, 10 oficinas»; hoy son 9 y 12.

### 3.4 Datos (D11)

| Problema | Detalle | Qué hacer |
|---|---|---|
| Dos versiones | El GeoPackage (8 y 10) lo usan el plan y las pruebas; los GeoJSON (9 y 12) son los nuevos; el proyecto QGIS abre las dos | Pasar los 9 y 12 al GeoPackage y quitar del proyecto QGIS las capas duplicadas |
| Códigos fuera de la convención de D1 | `MDV-001…009` y `VCR-001…012` | Recodificar: edificios `CAMPUS-VICE`, `CU-DUBS`, `M152`, `M145`, `M144`, `CAMPUS-OV`, `CAMPUS-RTT`, `MUSEO-HIST` y uno para DICIT (por ejemplo `CAMPUS-DICIT`); ambientes `<EDIFICIO>-<SIGLA>` |
| Edificio de DICIT con 0 pisos | D1 exige `pisos ≥ 1` | Poner 1 (o el valor real) |
| Errores de texto | «resgistros», «Kempf» (es Kempff), tildes faltantes, espacios al final, `uso` con mayúsculas | Corregir en QGIS; el importador ya pasa `uso` a minúsculas |
| `grupo_id` como texto en edificios | `"5"` en vez de `5` | Corregir el tipo del campo en QGIS |
| Separador de listas | `servicios` con coma; D1 pide `;` | El importador acepta los dos; mejor usar `;` |
| Datos personales | `encargado` con nombres de personas; teléfonos móviles | Decisión pendiente (pregunta de D3 y D4) |
| Pruebas | `test_importar` espera 8, 10 y 10 | Cuando cambie el GeoPackage, actualizar la prueba a 9, 12 y 12 |

### 3.5 Equivalencias para explicar la integración

| D1 (SQL en Supabase) | UbicaUAGRM |
|---|---|
| `v_ambiente` | `GET /api/mapa/ambientes/` (GeoJSON) |
| Polígonos de `edificio` | `GET /api/mapa/edificios/` |
| `buscar(texto)` | `GET /api/buscar/?q=` (sin importar tildes) |
| `v_leyenda` | Catálogo `TipoAmbiente`, con color y orden, en el portal |
| Carga con ogr2ogr o QGIS a una tabla de paso | `manage.py importar_gpkg` |
| Autenticación de Supabase por invitación | Cuentas de Django creadas por el administrador; sin registro público |
| Bucket `fotos` | No implementado (etapa 2) |
| `ruta()` con pgRouting | No implementado (ítem 22, opcional) |

### 3.6 Documentos del repositorio (D5 a D10)

| Documento | Hallazgo | Corrección |
|---|---|---|
| README (D5) | Dice que existe `.env.example`, pero se eliminó | Q2.2 lo vuelve a crear; no borrarlo, porque no tiene secretos |
| README (D5) | En «requirements/base» no menciona `segno`; falta cómo correr las pruebas y el flujo de git | Agregar `manage.py test apps` y «una rama por agente» |
| README (D5) | Falta la sección «Fuentes externas» | La agrega Q2.2 |
| Tablero (D7) | Todo en `[ ]`, aunque el código tiene hechas casi todas las tareas | Marcar solo lo que pase `verificar.py`; hoy no pasa nada, porque falta GDAL |
| Bitácora (D10) | Solo W0.1 y W0.3, ambas con **FALLA** (GDAL y git) | Pedir a cada agente su cierre. Instalar OSGeo4W y volver a verificar todo |
| PLAN (D9) | El diagnóstico «el repo no está en git» ya no es exacto: hay git, pero 2 commits y 59 archivos sin commit en `main`, sin ramas | Commit ahora; ramas desde la próxima tarea |
| PLAN (D9) | RN7 «piso 0 a pisos−1» contradice D1 (−1 sótano) | Corregir RN7 y el `clean()` (punto 3.1.2) |
| ENMAQUETADO y maquetas (D9) | La maqueta de la etapa 1 usa `CAMPUS-RTT-TIT` y 10 oficinas; la del visor usa `VCR-008` y 12 | Después de recodificar, rehacer la del visor con los códigos de D1 |
| CLAUDE.md (D6) y PostGIS (D8) | Sin problemas | — |

## 4. Qué hacer, en orden

1. **Hoy (control):**
   - Commit de lo que hay.
   - Instalar OSGeo4W, correr `manage.py verificar` y `manage.py test apps`.
   - Pedir los cierres faltantes en la bitácora y marcar el tablero según los resultados reales.
2. **Antes del primer `migrate` en Supabase:**
   - Nombres de tabla del modelo común (`db_table`).
   - Piso desde −1.
   - `creado_en` y `actualizado_en` en todas las tablas.
   - `grupo` en Sede.

   Es una tarea chica (agregar Q2.3 al plan) que evita un problema de integración caro de arreglar después.
3. **Datos:**
   - Recodificar según D1.
   - Corregir el edificio de 0 pisos y los textos.
   - Unir todo en un GeoPackage nuevo con 9 edificios y 12 oficinas.
   - Agregar 2 unidades a `unidades.json`.
   - Ajustar `test_importar`.
4. **Documentos:**
   - Reescribir D3 con el enfoque del modelo común y la tabla de cobertura del punto 3.2.
   - Redibujar D4.
   - Responder en ambos las preguntas abiertas.
5. **Plan siguiente:**
   - **Etapa 2:** visor SIG (la maqueta `visor-sig.html`), con el análisis hecho en PostGIS.
   - **Etapa 3:** consultas tipo ArcMap (RF-18 a RF-20 y RF-23).
   - **Etapa 4:** layout y PDF (RF-25 y RF-26), e importador compatible con la plantilla de D1.
6. **Coordinación:**
   - Avisar al grupo Rectorado (2) que usamos su modelo con Django.
   - Preguntarles si necesitan las vistas SQL o si les basta nuestra API.
   - Coordinar con el grupo 16 (Vicerrectorado 1) qué oficinas mapea cada grupo.
