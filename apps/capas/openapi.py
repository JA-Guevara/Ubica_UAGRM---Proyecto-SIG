"""Especificación OpenAPI 3.0.3 para UbicaUAGRM (Portal público y Motor SIG REST/GeoJSON)."""


def generar_esquema_openapi(base_url=''):
    return {
        'openapi': '3.0.3',
        'info': {
            'title': 'UbicaUAGRM · API SIG y Portal Universitario',
            'version': '2.0.0',
            'description': (
                'API REST y GeoJSON (RFC 7946) sobre PostgreSQL + PostGIS en WGS84 (EPSG:4326). '
                'Integra el portal público del Vicerrectorado (Capa 5) y el motor genérico de capas, '
                'consultas alfanuméricas, análisis espacial (geography) y exportación.'
            ),
        },
        'servers': [{'url': base_url or '/'}],
        'paths': {
            '/api/mapa/ambientes/': {
                'get': {
                    'tags': ['Portal público'],
                    'summary': 'GeoJSON de oficinas y ambientes publicados (opcional ?sede=)',
                    'parameters': [{'name': 'sede', 'in': 'query', 'schema': {'type': 'string'}}],
                    'responses': {'200': {'description': 'FeatureCollection GeoJSON en EPSG:4326'}},
                }
            },
            '/api/mapa/edificios/': {
                'get': {
                    'tags': ['Portal público'],
                    'summary': 'GeoJSON de edificios con conteo de ambientes publicados',
                    'responses': {'200': {'description': 'FeatureCollection GeoJSON'}},
                }
            },
            '/api/buscar/': {
                'get': {
                    'tags': ['Portal público'],
                    'summary': 'Búsqueda alfanumérica sin tildes en oficinas publicadas',
                    'parameters': [{'name': 'q', 'in': 'query', 'required': True, 'schema': {'type': 'string', 'minLength': 2}}],
                    'responses': {'200': {'description': 'Resultados de oficinas'}, '400': {'description': 'consulta_corta'}},
                }
            },
            '/api/sig/capas/': {
                'get': {
                    'tags': ['Motor de capas'],
                    'summary': 'Lista capas activas (sistema y dinámicas) y plantillas comunes (RF-01, RF-03, RF-33)',
                    'responses': {'200': {'description': 'Catálogo de capas con esquemas y simbología'}},
                }
            },
            '/api/sig/campus/geojson/': {
                'get': {
                    'tags': ['Motor de capas'],
                    'summary': 'Perímetro predial oficial del Campus UAGRM (45.52 ha) y sedes en WGS84 (EPSG:4326)',
                    'responses': {'200': {'description': 'FeatureCollection GeoJSON del campus universitario'}},
                }
            },
            '/api/sig/capas/crear/': {
                'post': {
                    'tags': ['Motor de capas'],
                    'summary': 'Crea una capa vacía en WGS84 o desde plantilla común (solo Administrador, RF-01/RF-33)',
                    'responses': {'201': {'description': 'Capa creada'}, '400': {'description': 'Error de validación'}, '403': {'description': 'Solo administrador'}},
                }
            },
            '/api/sig/capas/importar/': {
                'post': {
                    'tags': ['Motor de capas'],
                    'summary': 'Importa GPKG, GeoJSON, Shapefile (.zip), KML/KMZ o CSV como capa nueva o adicionada a una existente (?capa_destino) (RF-02, RNF-02)',
                    'responses': {'200': {'description': 'Entidades adicionadas a capa existente'}, '201': {'description': 'Nueva capa importada'}, '400': {'description': 'Formato inválido, geometría incompatible o ráster rechazado'}},
                }
            },
            '/api/sig/capas/{capa_key}/geojson/': {
                'get': {
                    'tags': ['Motor de capas'],
                    'summary': 'Obtiene FeatureCollection GeoJSON de cualquier capa (?ids= opcional)',
                    'parameters': [
                        {'name': 'capa_key', 'in': 'path', 'required': True, 'schema': {'type': 'string'}},
                        {'name': 'ids', 'in': 'query', 'schema': {'type': 'string'}},
                    ],
                    'responses': {'200': {'description': 'FeatureCollection GeoJSON'}},
                }
            },
            '/api/sig/capas/{capa_key}/valores/': {
                'get': {
                    'tags': ['Consultas'],
                    'summary': 'Valores únicos de un campo para Select by Attributes (RF-18)',
                    'parameters': [
                        {'name': 'capa_key', 'in': 'path', 'required': True, 'schema': {'type': 'string'}},
                        {'name': 'campo', 'in': 'query', 'required': True, 'schema': {'type': 'string'}},
                    ],
                    'responses': {'200': {'description': 'Lista ordenada de valores únicos'}},
                }
            },
            '/api/sig/capas/{capa_key}/exportar/{formato}/': {
                'get': {
                    'tags': ['Intercambio'],
                    'summary': 'Exporta la capa o selección a GeoJSON, CSV o Shapefile .zip (RF-07)',
                    'parameters': [
                        {'name': 'capa_key', 'in': 'path', 'required': True, 'schema': {'type': 'string'}},
                        {'name': 'formato', 'in': 'path', 'required': True, 'schema': {'type': 'string', 'enum': ['geojson', 'csv', 'shp']}},
                        {'name': 'ids', 'in': 'query', 'schema': {'type': 'string'}},
                    ],
                    'responses': {'200': {'description': 'Archivo descargable'}},
                }
            },
            '/api/sig/buscar/': {
                'get': {
                    'tags': ['Consultas'],
                    'summary': 'Búsqueda textual en todas las capas vectoriales (RF-17)',
                    'parameters': [{'name': 'q', 'in': 'query', 'required': True, 'schema': {'type': 'string'}}],
                    'responses': {'200': {'description': 'Entidades coincidentes con coordenadas'}},
                }
            },
            '/api/sig/consultar/atributos/': {
                'post': {
                    'tags': ['Consultas'],
                    'summary': 'Select by Attributes (=, <>, >, <, LIKE, AND/OR) y métodos de selección (RF-18, RF-19)',
                    'responses': {'200': {'description': 'IDs seleccionados'}},
                }
            },
            '/api/sig/consultar/ubicacion/': {
                'post': {
                    'tags': ['Consultas'],
                    'summary': 'Select by Location PostGIS (intersecta, dentro_de, contiene, a_distancia en m) (RF-20)',
                    'responses': {'200': {'description': 'IDs seleccionados'}},
                }
            },
            '/api/sig/consultar/buffer/': {
                'post': {
                    'tags': ['Consultas'],
                    'summary': 'Buffer geodésico (ST_Buffer) y entidad más cercana (geography) (RF-22)',
                    'responses': {'200': {'description': 'Polígono buffer, entidades dentro del radio y entidad más cercana'}},
                }
            },
            '/api/sig/capas/desde-seleccion/': {
                'post': {
                    'tags': ['Motor de capas'],
                    'summary': 'Crea una nueva capa persistente en PostGIS a partir de la selección (RF-23)',
                    'responses': {'201': {'description': 'Nueva capa creada'}},
                }
            },
            '/api/sig/infraestructura/': {
                'get': {
                    'tags': ['Layout e infraestructura'],
                    'summary': 'Resumen estadístico de infraestructura por capa (cantidades, longitudes y áreas) (RF-26)',
                    'responses': {'200': {'description': 'Totales por capa'}},
                }
            },
            '/api/sig/capas/{capa_key}/estadisticas/': {
                'get': {
                    'tags': ['Estadísticas espaciales'],
                    'summary': 'Estadísticas descriptivas, BBOX WGS84 y desglose por categorías de la capa',
                    'parameters': [{'name': 'capa_key', 'in': 'path', 'required': True, 'schema': {'type': 'string'}}],
                    'responses': {'200': {'description': 'Métricas geométricas y resumen por categoría'}},
                }
            },
            '/api/sig/geoprocesos/buffer/': {
                'post': {
                    'tags': ['Geoprocesamiento PostGIS'],
                    'summary': 'Buffer vectorial en metros geodésicos (ST_Buffer) con disolución opcional y guardado como capa',
                    'responses': {'200': {'description': 'Vista previa GeoJSON'}, '201': {'description': 'Capa persistida en PostGIS'}},
                }
            },
            '/api/sig/geoprocesos/union-espacial/': {
                'post': {
                    'tags': ['Geoprocesamiento PostGIS'],
                    'summary': 'Unión espacial / Estadística Zonal (ST_Intersects): conteo y densidad por polígono',
                    'responses': {'200': {'description': 'Tabla zonal y FeatureCollection'}, '201': {'description': 'Capa persistida'}},
                }
            },
            '/api/sig/geoprocesos/interseccion/': {
                'post': {
                    'tags': ['Geoprocesamiento PostGIS'],
                    'summary': 'Intersección (ST_Intersection), Recorte (Clip) o Diferencia (ST_Difference)',
                    'responses': {'200': {'description': 'Geometrías resultantes'}, '201': {'description': 'Capa persistida'}},
                }
            },
            '/api/sig/geoprocesos/centroides/': {
                'post': {
                    'tags': ['Geoprocesamiento PostGIS'],
                    'summary': 'Extrae puntos interiores garantizados (ST_PointOnSurface) de polígonos o líneas',
                    'responses': {'200': {'description': 'Capa de puntos'}, '201': {'description': 'Capa persistida'}},
                }
            },
            '/api/sig/coordenadas/transformar/': {
                'get': {
                    'tags': ['Coordenadas EPSG:32720'],
                    'summary': 'Convierte coordenadas entre WGS84 (EPSG:4326) y UTM Zona 20S (EPSG:32720) en PostGIS',
                    'parameters': [
                        {'name': 'x', 'in': 'query', 'required': True, 'schema': {'type': 'number'}},
                        {'name': 'y', 'in': 'query', 'required': True, 'schema': {'type': 'number'}},
                        {'name': 'srid', 'in': 'query', 'schema': {'type': 'integer', 'enum': [4326, 32720]}},
                    ],
                    'responses': {'200': {'description': 'Coordenadas duales WGS84 y UTM 20S'}},
                }
            },
            '/api/sig/topologia/auditar/': {
                'get': {
                    'tags': ['Topología y Calidad'],
                    'summary': 'Audita validez geométrica (ST_IsValid), solapamientos, duplicados y oficinas desfasadas',
                    'responses': {'200': {'description': 'Reporte topológico PostGIS'}, '403': {'description': 'Solo personal autorizado'}},
                }
            },
            '/api/sig/topologia/reparar/': {
                'post': {
                    'tags': ['Topología y Calidad'],
                    'summary': 'Repara geometrías inválidas (ST_MakeValid) o vincula oficinas dentro de edificios (solo Admin)',
                    'responses': {'200': {'description': 'Conteo de correcciones realizadas'}, '403': {'description': 'Solo administrador'}},
                }
            },
            '/api/sig/ruta/': {
                'get': {
                    'tags': ['Redes y Ruteo'],
                    'summary': 'Calcula la ruta peatonal óptima (Dijkstra sobre sys:vias o geodésica directa)',
                    'parameters': [
                        {'name': 'origen_lat', 'in': 'query', 'required': True, 'schema': {'type': 'number'}},
                        {'name': 'origen_lon', 'in': 'query', 'required': True, 'schema': {'type': 'number'}},
                        {'name': 'destino_lat', 'in': 'query', 'required': True, 'schema': {'type': 'number'}},
                        {'name': 'destino_lon', 'in': 'query', 'required': True, 'schema': {'type': 'number'}},
                    ],
                    'responses': {'200': {'description': 'Ruta GeoJSON con distancia en m y tiempo estimado a pie'}},
                }
            },
        },
    }
