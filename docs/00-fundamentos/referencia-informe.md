# Referencia para el informe y el proyecto · SIG INF442-SA 2-2026

Resumen de los documentos de referencia que hay en `OneDrive\...\Sistemas de Informacion Geografica`:

- `Proyecto\informe.pdf`: Grupo 4, LaTeX, 50 páginas.
- `Proyecto\Proyecto de SIG.pdf`: otro grupo, Google Docs, 55 páginas.
- El enunciado `PROYECTO DE SIG 2026.pdf`.
- La transcripción de la clase `Proyecto\Voz 008.txt`.

Sirve para replicar la estructura del informe de UbicaUAGRM (Grupo 5 · Vicerrectorado (2)).

## 1. Lo que pide el docente

- **Título del proyecto:** Mapa de infraestructura de la UAGRM (Santa Cruz de la Sierra).
- **Problema:** docentes, estudiantes y visitantes necesitan localizar ambientes y servicios.
- **Solución:** elaborar un **plano geográfico** y desarrollar una **aplicación web** con base de datos.
- **22 temas**: el 4 es Vicerrectorado (1) y el 5 es Vicerrectorado (2), el nuestro.
  - **Ítem 21:** ver la información alfanumérica «apuntando el celular» (QR o ubicación).
  - **Ítem 22:** ruta del visitante entre dos puntos mostrando extintores y centros médicos, o guía para no videntes con alarma al salirse de la línea. Es opcional y lo elige un grupo.
- **Datos vectoriales:**
  - Puntos: entradas, extintores, servicios.
  - Líneas: senderos y vías internas.
  - Polígonos: edificios, canchas, jardines. Un edificio puede ser punto; canchas y jardines deben ser polígonos.
- **Operaciones:** digitalización, edición de atributos, cálculo de superficies, clasificación de ambientes.
- **Producto final:** plano digital universitario con **leyenda** (por ejemplo, puntos azules facultades, rojos investigación) y **tabla de infraestructura** (las tablas de la base).
- **Lo que dijo en clase** (`Voz 008.txt`):
  - Todo en **WGS 84**. «No es un simple dibujo».
  - Un error de alrededor de 1 m es aceptable; lo importante es que cada objeto caiga en su área real.
  - Consultas espaciales y alfanuméricas: la respuesta es el texto **y** el punto en el mapa. Ejemplos: «oficinas en el Vallecito», «kioscos dentro del polígono de la Facultad de Computación».
  - Que los grupos coordinen una misma tecnología para integrar.
  - Entrega a fin de semestre (semana de finales).
  - Si sale bien, podría publicarse en la página de la UAGRM con los autores.

## 2. Estructura del informe (igual en los dos documentos: es el formato esperado)

**Portada.**
- «UNIVERSIDAD AUTÓNOMA GABRIEL RENÉ MORENO»
- FICCT
- GRUPO N
- Título entre comillas
- MATERIA: Sistemas de Información Geográfica - INF442-SA
- DOCENTE: Ing. Franklin Calderón Flores
- Tabla de estudiantes (nombre completo, registro)
- SANTA CRUZ – BOLIVIA

**Índice.**

**Introducción:** contexto, problema, aporte del SIG y recorrido del documento.

**Capítulo 1 · Definición del problema**

- 1.1 Antecedentes
- 1.2 Descripción del problema
- 1.3 Situación problemática: viñetas «Tema: descripción», por ejemplo Localización, Información, Fuentes dispersas, Herramientas SIG.
- 1.4 Situación deseada
- 1.5 Objetivos: un general y 4 específicos. La conclusión se cierra objetivo por objetivo.
- 1.6 Recursos:
  - 1.6.1 Software (stack, con versiones)
  - 1.6.2 Hardware
  - 1.6.3 Humanos (tabla integrante y rol)
  - 1.6.4 Económicos
- 1.7 Metodología: Fase 1 datos · Fase 2 diseño BD · Fase 3 desarrollo · Fase 4 análisis espacial y pruebas.

**Capítulo 2 · Captura de requisitos**

- 2.1 Requerimientos funcionales, agrupados por módulo, con código RF-NN.
- 2.2 Requerimientos no funcionales, RNF-NN con métrica (precisión, rendimiento, compatibilidad, disponibilidad, interoperabilidad, usabilidad, seguridad, privacidad).
- 2.3 Actores. Incluyen «Servicios externos»: OpenStreetMap para teselas, Google Maps para la ruta.
- 2.4 Identificar casos de uso: lista de 8 CU.
- 2.5 Priorizar casos de uso: tabla SIGLA · CASO DE USO · PRIORIDAD (Alta/Media).
- 2.6 Detallar casos de uso. Cada CU va en una tabla con las filas Nombre, Propósito, Descripción, Actor, PreCondición, Flujo (pasos numerados que **nombran la consulta PostGIS**: unaccent/ILIKE, `<->` KNN, ST_DWithin, ST_Contains, ST_Area), PostCondición y Excepciones (condición → respuesta del sistema).
- 2.7 Estructurar modelos de caso de uso: diagrama general de CU.

**Capítulo 3 · Análisis**

- 3.1 Análisis de la arquitectura:
  - 3.1.1 Identificación de paquetes: diagrama de paquetes con una nota por paquete. Son 4: Consultas geográficas · Información de oficinas · Gestión de datos espaciales · Reportes y exportación.
  - 3.1.2 Relación de paquetes con CU: un diagrama por paquete.
  - 3.1.3 Vista de paquetes: un diagrama por paquete con actores y CU.

**Capítulo 4 · Diseño**

- 4.1 Arquitectura del sistema:
  - 4.1.1 Diseño físico: diagrama de despliegue UML 2.5.
  - 4.1.2 Diseño lógico:
    - paquetes en 4 capas (presentación, lógica, datos y software del sistema);
    - diagrama de clases de diseño (clase abstracta ElementoGeografico con `geom` y `id`, especializada en Oficina, Edificio, Punto, Zona y Vía, más enumeraciones);
    - **un diagrama de secuencia por CU** (Actor → UI → Controlador → PostgreSQL);
    - máquinas de estados (Oficina: Digitalizada → Confirmada por el grupo → Verificada en campo; Punto);
    - diagrama de componentes con interfaces ofrecidas y requeridas.
- 4.2 Diseño de base de datos: modelo E-R.
- 4.3 Diseño de interfaz: capturas de escritorio, celular (iPhone) y ficha.
- 4.4 Mapeo: una tabla por tabla de la base, con columnas Campo · Tipo · Descripción.
- 4.5 Script: SQL completo (extensiones postgis y unaccent, tablas, CHECK, índices GIST, triggers de área, longitud y asignación de edificio).

**Capítulo 5 · Implementación**

- 5.1 Configuración del entorno:
  - tabla componente y versión;
  - variables `.env` con marcadores, nunca valores reales;
  - Docker Compose;
  - publicación.
- 5.2 Implementación de la base de datos espacial: habilitar la extensión, índices GIST, carga de capas, consulta espacial de punto dentro de polígono (SQL).
- 5.3 Lógica principal (algoritmo): tabla de parámetros (valor por defecto y justificación), flujo numerado y código (endpoint con la consulta PostGIS).

**Cierre.**
- **Conclusión:** un párrafo por objetivo específico, «cumpliendo el N.º objetivo específico», con cifras de los datos cargados.
- **Recomendaciones.**
- **Bibliografía:** documentación oficial con URL (PostGIS, PostgreSQL, framework, Leaflet, OSM, RFC 7946, UAGRM, Enterprise Architect).
- **Anexos:** A. tabla de ubicaciones WGS 84 (código, oficina, dónde, latitud, longitud); B. prueba en Android.

**Diagramas:** todos se hacen en **Enterprise Architect** (EA 17), con el estilo de cajas color crema. Los dos informes los usan.

## 3. Grupo 4 · Vicerrectorado (1) (`informe.pdf`): el tema hermano del nuestro

- **App «¿Dónde queda?»**: portada con buscador por trámite y atajos, mapa oscuro, panel con pestañas Explorar · Cerca de mí · Datos, indicadores de cobertura, ficha con foto, botones «Cómo llegar», «Llamar» y «Compartir».
- **Stack:** PostgreSQL 16 + PostGIS 3.4 (Docker), FastAPI + psycopg 3, Leaflet 1.9 en HTML/JS sin framework, pyshp para Shapefile, OSM con Overpass. La versión pública es estática en GitHub Pages: las consultas se resuelven en el navegador con los mismos resultados que PostGIS. La edición usa un token de equipo.
- **Datos:** 13 oficinas (12 unidades), 74 edificios, 52 zonas, 325 tramos de vías (22,2 km) y 62 puntos de interés, en buena parte extraídos de OSM. Levantamiento de campo en Registro y Trámites.
- **Esquema propio**, que **no es** el modelo común del grupo Rectorado (2): `clasificacion`, `dependencia`, `edificio`, `zona`, `via`, `oficina`, `punto`. Códigos `VR1-001…`. Triggers de área y longitud y `asignar_edificio` (ST_DWithin 5 m).
- **8 CU:**
  - CU01 Buscar oficina por trámite
  - CU02 Consultar ficha
  - CU03 Ruta a pie (Google Maps)
  - CU04 Oficina más cercana (KNN)
  - CU05 Elementos en un radio o edificio
  - CU06 Digitalizar
  - CU07 Editar atributos
  - CU08 Tabla de infraestructura y exportar (CSV, GeoJSON, Shapefile e impresión)
- **17 RF y 8 RNF.**
- **Se superpone con nosotros:** cubre las mismas unidades (DEDTE, DGP, DUBS, DICAA, Admisión, Escalafón, Evaluación y Acreditación, Registro y Trámites, Títulos, DICIT, Orientación Vocacional). Ellos mismos recomiendan coordinar con Vicerrectorado (2) y aclarar con el docente qué unidades corresponden a cada grupo.

## 4. Segundo ejemplo (`Proyecto de SIG.pdf`, monitoreo infantil)

- Mismo índice y formato de CU, lo que confirma que es la plantilla de la materia.
- Agrega:
  - diagrama de despliegue con nodos de color;
  - diseño lógico por capas (presentación, lógica y datos);
  - E-R con muchas tablas;
  - capturas del panel web y de la app móvil.
- El esquema usa UUID, ENUM y geocercas POLYGON 4326.
- El algoritmo principal es punto dentro de polígono, con un contador de lecturas consecutivas.

## 5. Cómo lo replicamos en UbicaUAGRM

- **Misma estructura de capítulos y formato de CU.**
- Los CU salen de nuestros planes por etapa:
  - CU01 Buscar oficina · CU02 Ficha y QR (ítem 21) · CU03 Oficina más cercana o en un radio · CU04 Oficinas dentro de un edificio.
  - CU05 Acceso del personal · CU06 Publicar o retirar oficinas · CU07 Editar oficina y ubicación · CU08 Importar capa (GeoPackage).
  - CU09 Consultas tipo ArcMap y CU10 Tabla de infraestructura y exportar, si llegan.
- **Nuestro diferencial frente al Grupo 4:**
  - modelo común de los 22 grupos (Rectorado 2);
  - base PostGIS real en Supabase;
  - panel con roles por grupo y publicación;
  - admin con mapa;
  - QR por oficina;
  - mapas base configurables como fuente externa.
- **Diagramas en Enterprise Architect.** El E-R sale del modelo común (`Modelo de Dominio - Base de datos SIG UAGRM.png`) recortado a nuestras tablas.
- **Mapeo y script:** de los modelos Django (`apps/geodatos/models.py`) y las migraciones, o de `sqlmigrate`.
- **Implementación:** `.env` con marcadores, Supabase en lugar de Docker, `manage.py verificar`, y consultas con `ST_Distance`/`ST_DWithin`/`ST_Contains` sobre `geography`.
- **Anexo A:** tabla de las 12 oficinas con código, edificio, latitud y longitud.
