# PostgreSQL + PostGIS en la nube · componentes que usa UbicaUAGRM

Referencia para el equipo. Explica qué pieza hace qué cuando decimos «PostgreSQL con PostGIS en la nube (Supabase)» y cómo viajan los datos vectoriales desde QGIS hasta el mapa web.

## 1. La idea en una frase

**Supabase** nos presta un servidor **PostgreSQL** en la nube. **PostGIS** no es otra base de datos: es una **extensión** que se activa dentro de esa misma base y le enseña a guardar y calcular geometrías (puntos, líneas y polígonos). Para PostGIS, una capa vectorial es simplemente **una tabla con una columna de geometría**.

| En ArcMap / QGIS | En PostGIS |
|---|---|
| Shapefile o feature class | Tabla con columna `geom` |
| Feature (registro) | Fila |
| Atributos | Columnas normales (`codigo`, `nombre`, `piso`…) |
| Tipo de entidad (punto, línea, polígono) | `geometry(Point, 4326)`, `geometry(LineString, 4326)`, `geometry(MultiPolygon, 4326)` |
| Sistema de coordenadas (WGS84) | SRID `4326` (tabla `spatial_ref_sys`) |
| Índice espacial | Índice **GiST** sobre `geom` |
| Select by Attributes | `WHERE` normal |
| Select by Location (intersecta / dentro de) | `ST_Intersects`, `ST_Within`, `ST_Contains` |
| Within a distance / Buffer | `ST_DWithin(geom::geography, …, metros)`, `ST_Buffer(geom::geography, metros)` |
| Calculate Geometry (área, longitud) | `ST_Area(geom::geography)`, `ST_Length(geom::geography)` (en m² y m) |
| Project | `ST_Transform(geom, srid)` |

## 2. Componentes, de abajo hacia arriba

| # | Componente | Dónde vive | Para qué lo usamos | Cómo se activa |
|---|---|---|---|---|
| 1 | **PostgreSQL** | Supabase (nube) | Guarda todas las tablas: catálogos, edificios, ambientes, usuarios de Django | Ya viene en Supabase |
| 2 | **Extensión `postgis`** | Dentro de la base | Tipos `geometry`/`geography`, funciones `ST_*`, tabla `spatial_ref_sys`, índices GiST | Migración `apps/geodatos/migrations/0001_activar_postgis.py` (`CREATE EXTENSION postgis`) |
| 3 | **Extensión `unaccent`** | Dentro de la base | Buscar «titulos» y encontrar «Títulos» | Migración `0002_extensiones.py` (etapa 1) |
| 4 | **Índices GiST** | Dentro de la base | Que «qué oficina está dentro de este edificio» o «la más cercana» no recorra toda la tabla | GeoDjango los crea solo en cada campo geométrico |
| 5 | **psycopg 3** | Tu PC / servidor | Conductor que conecta Django con PostgreSQL | `requirements/base.txt` |
| 6 | **GeoDjango** (`django.contrib.gis`) | Código Django | Traduce los modelos (`PointField`, `MultiPolygonField`) a columnas PostGIS y las consultas espaciales a SQL `ST_*` | `INSTALLED_APPS` + motor `postgis` en `config/env.py` |
| 7 | **GDAL / GEOS / PROJ** | Tu PC (OSGeo4W en Windows) | GDAL lee el GeoPackage de QGIS; GEOS opera geometrías en Python; PROJ maneja sistemas de coordenadas | `config/env.py` los detecta en `C:\OSGeo4W` |
| 8 | **GeoJSON** | API del portal | Formato en que la base entrega las capas al navegador | Vistas `api_ambientes`, `api_edificios` |
| 9 | **Leaflet** | Navegador | Dibuja el mapa base y las capas vectoriales | `<script>` en las plantillas |

> GDAL y GEOS **no** se instalan en Supabase: allá ya están dentro de PostGIS. Los necesitamos en el PC porque Django también trabaja con geometrías (leer el GeoPackage, armar puntos, validar).

## 3. Recorrido de los datos (capa 5 · Vicerrectorado)

```text
QGIS (levantamiento en campo)
  └─ edificio_vicerrectorado.gpkg  ── capas «edificio» (MultiPolygon) y «ambiente» (Point), WGS84
        │  manage.py importar_gpkg   (GDAL lee el archivo en el PC)
        ▼
Supabase · PostgreSQL + PostGIS
  ├─ geodatos_edificio   geom geometry(MultiPolygon,4326) + índice GiST · area_m2 = ST_Area(geom::geography)
  ├─ geodatos_ambiente   geom geometry(Point,4326)        + índice GiST · regla: ST_Distance(punto, edificio) ≤ 10 m
  └─ catálogos (grupo, sede, unidad, tipo_ambiente) y tablas de Django (usuarios, sesiones)
        │  GeoDjango → consulta → GeoJSON  (/api/mapa/ambientes/, /api/mapa/edificios/)
        ▼
Navegador · Leaflet  ── portal público, ficha con QR, panel del personal
```

Las ediciones del panel y del admin hacen el camino inverso: el formulario arma un `Point(lon, lat, srid=4326)`, el modelo valida las reglas con PostGIS y se guarda la fila.

## 4. Por qué `geometry` + `::geography`

- Guardamos en **`geometry` con SRID 4326** (grados, como el GPS y QGIS): es el tipo con más funciones e índices.
- Para **medir** convertimos a **`geography`**, que calcula sobre el elipsoide y devuelve **metros reales**.
- ArcMap, con datos en grados sin proyectar, mide en grados; por eso sus distancias se ven distintas. En la web siempre reportamos metros.

```sql
-- Área en m² de cada edificio
SELECT codigo, round(ST_Area(geom::geography)::numeric, 1) AS area_m2 FROM geodatos_edificio;

-- Oficinas a 50 m o menos de un punto (Cerca de mí)
SELECT codigo, nombre
FROM geodatos_ambiente
WHERE publicado AND ST_DWithin(geom::geography, ST_SetSRID(ST_MakePoint(-63.1903, -17.7775), 4326)::geography, 50)
ORDER BY geom <-> ST_SetSRID(ST_MakePoint(-63.1903, -17.7775), 4326);

-- Regla RN4: distancia del punto de una oficina a su edificio
SELECT a.codigo, round(ST_Distance(a.geom::geography, e.geom::geography)) AS metros
FROM geodatos_ambiente a JOIN geodatos_edificio e ON e.id = a.edificio_id;
```

En Django la misma consulta se escribe sin SQL, por ejemplo `Ambiente.objects.filter(geom__dwithin=(punto, D(m=50)))`.

## 5. Datos vectoriales que maneja el proyecto

| Capa | Geometría | Etapa |
|---|---|---|
| Sede (predio) | MultiPolygon | 1 (sin geometría obligatoria) |
| Edificio | MultiPolygon | 1 |
| Ambiente (oficina) | Point | 1 |
| Punto de interés (entradas, extintores) | Point | siguiente |
| Área (canchas, jardines, parqueos) | MultiPolygon | siguiente |
| Vía (senderos, rutas) | LineString | siguiente |

No usamos rásters: la imagen satelital del portal es un mapa base externo (Esri World Imagery), no se guarda en la base.

## 6. Notas de Supabase

- La extensión PostGIS se activa con nuestra migración; no hace falta tocar el panel de Supabase.
- Conexión: la directa usa IPv6; si tu red no lo tiene, usa el **Session pooler** (puerto 5432). El *Transaction pooler* (6543) no sirve para Django. Ver comentarios en `.env.example`.
- `manage.py proteger_tablas` activa RLS en las tablas para que la API pública de Supabase no las exponga; Django sigue entrando con su usuario.
- El plan gratuito pausa el proyecto tras 7 días sin uso: se reactiva desde el panel de Supabase.
- Las credenciales viven solo en `.env` (nunca en el código ni en estos documentos).
