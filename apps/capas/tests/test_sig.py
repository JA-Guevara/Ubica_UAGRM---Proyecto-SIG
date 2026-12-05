import io
import json
import zipfile

from django.contrib.gis.geos import LineString, Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.capas.models import Capa, Entidad, HistorialCambio
from apps.geodatos.models import Ambiente, Grupo, Sede, TipoVia, Via
from apps.geodatos.tests.datos import CLAVE_PRUEBA, crear_datos_prueba


class MotorSigTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.datos = crear_datos_prueba()

    def _login(self, usuario_key):
        self.client.login(
            username=self.datos['usuarios'][usuario_key].username,
            password=CLAVE_PRUEBA,
        )

    def test_visor_layout_y_openapi_responden(self):
        for name in ('visor', 'visor_layout', 'api_docs', 'api_schema'):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200)

        schema = self.client.get(reverse('api_schema')).json()
        self.assertEqual(schema['openapi'], '3.0.3')
        self.assertIn('/api/sig/consultar/ubicacion/', schema['paths'])

    def test_crear_editar_y_eliminar_capa_solo_administrador(self):
        self._login('editor_vice')
        r_editor = self.client.post(
            reverse('api_sig_capa_crear'),
            data=json.dumps({'nombre': 'Bloqueo editor', 'tipo_geometria': 'Point'}),
            content_type='application/json',
        )
        self.assertEqual(r_editor.status_code, 403)

        self._login('admin')
        r_crear = self.client.post(
            reverse('api_sig_capa_crear'),
            data=json.dumps({'plantilla': 'punto_servicio', 'nombre': 'Servicios Campus'}),
            content_type='application/json',
        )
        self.assertEqual(r_crear.status_code, 201)
        capa_key = r_crear.json()['capa']['key']

        r_prop = self.client.post(
            reverse('api_sig_capa_propiedades', args=[capa_key]),
            data=json.dumps({'nombre': 'Servicios Renovados', 'orden': 5, 'publicada': False, 'visible': False}),
            content_type='application/json',
        )
        self.assertEqual(r_prop.status_code, 200)
        self.assertEqual(r_prop.json()['capa']['nombre'], 'Servicios Renovados')
        self.assertFalse(r_prop.json()['capa']['publicada'])

        r_del = self.client.post(
            reverse('api_sig_capa_eliminar', args=[capa_key]),
            data='{}',
            content_type='application/json',
        )
        self.assertEqual(r_del.status_code, 200)

    def test_importar_multiformato_y_rechazar_raster(self):
        self._login('admin')

        # Rechazar raster (RNF-02)
        raster = SimpleUploadedFile('orto.tif', b'II*\x00', content_type='image/tiff')
        r_ras = self.client.post(reverse('api_sig_capa_importar'), {'archivo': raster})
        self.assertEqual(r_ras.status_code, 400)
        self.assertIn('ráster', r_ras.json()['error'].lower())

        # Importar GeoJSON
        geojson_bytes = json.dumps({
            'type': 'FeatureCollection',
            'features': [{
                'type': 'Feature',
                'geometry': {'type': 'Point', 'coordinates': [-63.1904, -17.7775]},
                'properties': {'nombre': 'Acceso Norte', 'capacidad': 2},
            }],
        }).encode('utf-8')
        f_geo = SimpleUploadedFile('accesos.geojson', geojson_bytes, content_type='application/json')
        r_geo = self.client.post(reverse('api_sig_capa_importar'), {'archivo': f_geo})
        self.assertEqual(r_geo.status_code, 201)
        self.assertEqual(r_geo.json()['importadas'], 1)

        # Importar CSV en UTM 32720 reproyectado a WGS84
        csv_bytes = b'nombre,x,y\nBanca UTM,479800,8034000\n'
        f_csv = SimpleUploadedFile('bancas.csv', csv_bytes, content_type='text/csv')
        r_csv = self.client.post(reverse('api_sig_capa_importar'), {'archivo': f_csv, 'srid': '32720'})
        self.assertEqual(r_csv.status_code, 201)
        capa_csv = Capa.objects.get(codigo=r_csv.json()['capa']['codigo'])
        ent = capa_csv.entidades.first()
        self.assertAlmostEqual(ent.lon, -63.19058, places=3)
        self.assertAlmostEqual(ent.lat, -17.7813, places=3)

        # Importar KML (con elevación Z removida a 2D WGS84)
        kml_bytes = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark>'
            '<name>Quiosco KML</name><Point><coordinates>-63.1905,-17.7776,12</coordinates></Point>'
            '</Placemark></Document></kml>'
        ).encode('utf-8')
        f_kml = SimpleUploadedFile('quiosco.kml', kml_bytes)
        r_kml = self.client.post(reverse('api_sig_capa_importar'), {'archivo': f_kml})
        self.assertEqual(r_kml.status_code, 201)

        # Importar GeoPackage .gpkg real (primera capa = 8 edificios MultiPolygon)
        with open('data/vicerrectorado/edificio_vicerrectorado.gpkg', 'rb') as fh:
            f_gpkg = SimpleUploadedFile('vice.gpkg', fh.read())
        r_gpkg = self.client.post(reverse('api_sig_capa_importar'), {'archivo': f_gpkg, 'nombre': 'Vice GPKG'})
        self.assertEqual(r_gpkg.status_code, 201)
        self.assertEqual(r_gpkg.json()['importadas'], 8)

        # Roundtrip: exportar Shapefile .zip y reimportarlo (RF-02 + RF-07)
        r_shp = self.client.get(reverse('api_sig_capa_exportar', args=[r_geo.json()['capa']['key'], 'shp']))
        self.assertEqual(r_shp.status_code, 200)
        f_zip = SimpleUploadedFile('accesos_shp.zip', r_shp.content, content_type='application/zip')
        r_zip = self.client.post(reverse('api_sig_capa_importar'), {'archivo': f_zip})
        self.assertEqual(r_zip.status_code, 201)
        self.assertEqual(r_zip.json()['importadas'], 1)

    def test_edicion_atributos_dominios_historial_y_exportacion(self):
        self._login('admin')
        r_crear = self.client.post(
            reverse('api_sig_capa_crear'),
            data=json.dumps({'plantilla': 'sendero', 'nombre': 'Red Peatonal'}),
            content_type='application/json',
        )
        capa_key = r_crear.json()['capa']['key']

        # Cambiar a editor para digitalizar entidad (RF-12)
        self._login('editor_vice')
        r_ent = self.client.post(
            reverse('api_sig_entidad_crear', args=[capa_key]),
            data=json.dumps({
                'geometry': {'type': 'LineString', 'coordinates': [[-63.1905, -17.7774], [-63.1901, -17.7774]]},
                'atributos': {'codigo': 'SEND-01', 'tipo': 'SENDERO', 'nombre': 'Pasillo Central', 'accesible': True},
            }),
            content_type='application/json',
        )
        self.assertEqual(r_ent.status_code, 201)
        ent_id = r_ent.json()['feature']['id']
        self.assertGreater(r_ent.json()['feature']['properties']['longitud_m'], 30)

        # Validación de dominio rechazada (RF-09 / RNF-08)
        r_bad = self.client.post(
            reverse('api_sig_entidad_editar', args=[capa_key, ent_id]),
            data=json.dumps({'atributos': {'tipo': 'AUTOPISTA_INVALIDA'}}),
            content_type='application/json',
        )
        self.assertEqual(r_bad.status_code, 400)

        # Edición válida registra HistorialCambio (RF-16 / RNF-09)
        r_ok = self.client.post(
            reverse('api_sig_entidad_editar', args=[capa_key, ent_id]),
            data=json.dumps({'atributos': {'nombre': 'Pasillo Renovado'}}),
            content_type='application/json',
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertTrue(HistorialCambio.objects.filter(capa_codigo=capa_key, accion='editar').exists())

        # Exportaciones GeoJSON, CSV y Shapefile .zip (RF-07)
        self.assertEqual(self.client.get(reverse('api_sig_capa_exportar', args=[capa_key, 'geojson'])).status_code, 200)
        self.assertEqual(self.client.get(reverse('api_sig_capa_exportar', args=[capa_key, 'csv'])).status_code, 200)
        self.assertEqual(self.client.get(reverse('api_sig_capa_exportar', args=['sys:ambientes', 'shp'])).status_code, 200)
        r_shp = self.client.get(reverse('api_sig_capa_exportar', args=[capa_key, 'shp']))
        self.assertEqual(r_shp.status_code, 200)
        zf = zipfile.ZipFile(io.BytesIO(r_shp.content))
        nombres = zf.namelist()
        self.assertTrue(any(n.endswith('.shp') for n in nombres))
        self.assertTrue(any(n.endswith('.dbf') for n in nombres))
        self.assertTrue(any(n.endswith('.prj') for n in nombres))

        # Visitante anónimo no puede editar (RNF-07)
        self.client.logout()
        r_anon = self.client.post(
            reverse('api_sig_entidad_editar', args=[capa_key, ent_id]),
            data=json.dumps({'atributos': {'nombre': 'Hack'}}),
            content_type='application/json',
        )
        self.assertEqual(r_anon.status_code, 403)

    def test_consultas_atributos_ubicacion_buffer_y_capa_desde_seleccion(self):
        # Select by Attributes + métodos de selección (RF-18 / RF-19)
        r_attr = self.client.post(
            reverse('api_sig_sel_atributos'),
            data=json.dumps({
                'capa': 'sys:ambientes',
                'reglas': [{'campo': 'nombre', 'operador': 'LIKE', 'valor': 'titulos'}],
                'logica': 'AND',
                'modo': 'nueva',
            }),
            content_type='application/json',
        )
        self.assertEqual(r_attr.status_code, 200)
        ids_tit = r_attr.json()['ids']
        self.assertEqual(len(ids_tit), 1)

        # Añadir otra selección (RF-19)
        r_add = self.client.post(
            reverse('api_sig_sel_atributos'),
            data=json.dumps({
                'capa': 'sys:ambientes',
                'reglas': [{'campo': 'nombre', 'operador': 'LIKE', 'valor': 'admision'}],
                'modo': 'anadir',
                'seleccion_actual': ids_tit,
            }),
            content_type='application/json',
        )
        self.assertEqual(len(r_add.json()['ids']), 2)

        # Select by Location PostGIS (RF-20 / RNF-01: sendero a ~49 m)
        grupo5 = Grupo.objects.get(pk=5)
        sede = Sede.objects.get(codigo='CAMPUS')
        tit = Ambiente.objects.get(codigo='CAMPUS-RTT-TIT')
        # ~49 m al este del punto de CAMPUS-RTT-TIT (-63.190317, -17.777439) -> lon + 0.00046 ~ 49m
        Via.objects.create(
            codigo='CAMPUS-V-TEST49',
            tipo_via=TipoVia.objects.get(codigo='SENDERO'),
            nombre='Sendero 49m',
            sede=sede,
            publicado=True,
            geom=LineString((tit.geom.x + 0.00046, tit.geom.y - 0.0002), (tit.geom.x + 0.00046, tit.geom.y + 0.0002), srid=4326),
            grupo=grupo5,
        )
        r_loc = self.client.post(
            reverse('api_sig_sel_ubicacion'),
            data=json.dumps({
                'capa_objetivo': 'sys:ambientes',
                'capa_origen': 'sys:vias',
                'predicado': 'a_distancia',
                'distancia_m': 50,
            }),
            content_type='application/json',
        )
        self.assertEqual(r_loc.status_code, 200)
        self.assertIn(tit.id, r_loc.json()['ids'])

        # Buffer y más cercana (RF-22)
        r_buf = self.client.post(
            reverse('api_sig_buffer'),
            data=json.dumps({'lat': tit.geom.y, 'lon': tit.geom.x, 'radio_m': 100}),
            content_type='application/json',
        )
        self.assertEqual(r_buf.status_code, 200)
        self.assertGreaterEqual(r_buf.json()['total'], 1)
        self.assertEqual(r_buf.json()['buffer_geojson']['geometry']['type'], 'Polygon')

        # Búsqueda global multi-capa (RF-17)
        r_bus = self.client.get(reverse('api_sig_buscar'), {'q': 'Sendero 49m'})
        self.assertEqual(r_bus.status_code, 200)
        self.assertGreaterEqual(r_bus.json()['total'], 1)

        # Crear capa desde selección (RF-23)
        self._login('editor_vice')
        r_sel_capa = self.client.post(
            reverse('api_sig_capa_seleccion'),
            data=json.dumps({
                'nombre': 'Oficinas filtradas',
                'capa_origen': 'sys:ambientes',
                'ids': ids_tit,
            }),
            content_type='application/json',
        )
        self.assertEqual(r_sel_capa.status_code, 201)
        nueva_cod = r_sel_capa.json()['capa']['codigo']
        self.assertEqual(Capa.objects.get(codigo=nueva_cod).entidades.count(), 1)

    def test_separacion_publico_editor_admin_y_layout_universidad(self):
        # Visitante anónimo en /visor/: sin pestaña Edición ni controles admin y sin campos internos
        self.client.logout()
        r_visor_anon = self.client.get(reverse('visor'))
        self.assertEqual(r_visor_anon.status_code, 200)
        self.assertNotContains(r_visor_anon, 'data-tab="edicion"')
        self.assertNotContains(r_visor_anon, 'id="btn-nueva-capa"')
        self.assertNotContains(r_visor_anon, 'id="btn-importar-capa"')
        self.assertContains(r_visor_anon, 'Consulta pública en WGS84')
        self.assertContains(r_visor_anon, 'WGS 84 · EPSG:4326')
        self.assertContains(r_visor_anon, 'id="btn-grilla-wgs84"')
        self.assertContains(r_visor_anon, 'id="spatial-edif-list"')
        self.assertContains(r_visor_anon, 'id="buffer-capa"')

        r_geo_anon = self.client.get(reverse('api_sig_capa_geojson', args=['sys:ambientes']))
        self.assertEqual(r_geo_anon.status_code, 200)
        props_anon = r_geo_anon.json()['features'][0]['properties']
        self.assertNotIn('encargado', props_anon)
        self.assertNotIn('publicado', props_anon)
        self.assertNotIn('grupo_id', props_anon)

        r_hist_anon = self.client.get(reverse('api_sig_historial', args=['sys:ambientes']))
        self.assertEqual(r_hist_anon.status_code, 403)

        # Editor de grupo ve Edición y atributos completos de gestión, sin botones Admin de creación de capas
        self._login('editor_vice')
        r_visor_ed = self.client.get(reverse('visor'))
        self.assertContains(r_visor_ed, 'data-tab="edicion"')
        self.assertNotContains(r_visor_ed, 'id="btn-nueva-capa"')
        r_geo_ed = self.client.get(reverse('api_sig_capa_geojson', args=['sys:ambientes']))
        props_ed = r_geo_ed.json()['features'][0]['properties']
        self.assertIn('encargado', props_ed)
        self.assertIn('publicado', props_ed)

        # Admin ve creación/importación de capas
        self._login('admin')
        r_visor_adm = self.client.get(reverse('visor'))
        self.assertContains(r_visor_adm, 'id="btn-nueva-capa"')
        self.assertContains(r_visor_adm, 'id="btn-importar-capa"')

        # Layout PDF resalta perímetro de Universidad UAGRM y oficinas
        self.client.logout()
        r_layout = self.client.get(reverse('visor_layout'))
        self.assertEqual(r_layout.status_code, 200)
        self.assertContains(r_layout, 'layout-campus-data')
        self.assertContains(r_layout, 'Universidad UAGRM')
        self.assertContains(r_layout, 'Oficinas destacadas')
        self.assertContains(r_layout, 'btn-exportar-png')
        self.assertContains(r_layout, 'chk-grilla')

        r_campus = self.client.get(reverse('api_sig_campus'))
        self.assertEqual(r_campus.status_code, 200)
        fc = r_campus.json()
        self.assertEqual(fc['type'], 'FeatureCollection')
        campus_feats = [f for f in fc['features'] if f.get('properties', {}).get('codigo') == 'CAMPUS']
        self.assertEqual(len(campus_feats), 1)
        self.assertGreater(campus_feats[0]['properties'].get('area_ha', 0), 40.0)

    def test_append_a_capa_existente_y_oficinas_sys_ambientes(self):
        self._login('admin')

        # 1. Crear capa base mediante importación y luego adicionarle nuevas entidades (Append)
        geo_base = json.dumps({
            'type': 'FeatureCollection',
            'features': [{
                'type': 'Feature',
                'geometry': {'type': 'Point', 'coordinates': [-63.1910, -17.7770]},
                'properties': {'nombre': 'Punto Inicial'},
            }],
        }).encode('utf-8')
        r1 = self.client.post(
            reverse('api_sig_capa_importar'),
            {'archivo': SimpleUploadedFile('base_pts.geojson', geo_base, content_type='application/json')},
        )
        self.assertEqual(r1.status_code, 201)
        capa_key = r1.json()['capa']['key']
        cod = r1.json()['capa']['codigo']

        geo_extra = json.dumps({
            'type': 'FeatureCollection',
            'features': [{
                'type': 'Feature',
                'geometry': {'type': 'Point', 'coordinates': [-63.1912, -17.7772]},
                'properties': {'nombre': 'Punto Rectorado Anexado', 'sector': 'Norte'},
            }],
        }).encode('utf-8')
        r_app = self.client.post(
            reverse('api_sig_capa_importar'),
            {
                'archivo': SimpleUploadedFile('extra_pts.geojson', geo_extra, content_type='application/json'),
                'capa_destino': capa_key,
            },
        )
        self.assertEqual(r_app.status_code, 200)
        self.assertTrue(r_app.json()['anexadas'])
        self.assertEqual(Capa.objects.get(codigo=cod).entidades.count(), 2)
        self.assertTrue(HistorialCambio.objects.filter(capa_codigo=capa_key, accion='anexar').exists())

        # 2. Adicionar oficinas externas (ej. Rectorado) directamente a sys:ambientes
        geo_rectorado = json.dumps({
            'type': 'FeatureCollection',
            'features': [{
                'type': 'Feature',
                'geometry': {'type': 'Point', 'coordinates': [-63.1920, -17.7760]},
                'properties': {'codigo': 'REC-001', 'nombre': 'Rectorado Central UAGRM', 'piso': 1},
            }],
        }).encode('utf-8')
        r_rec = self.client.post(
            reverse('api_sig_capa_importar'),
            {
                'archivo': SimpleUploadedFile('rectorado.geojson', geo_rectorado, content_type='application/json'),
                'capa_destino': 'sys:ambientes',
                'publicar': '1',
            },
        )
        self.assertEqual(r_rec.status_code, 200)
        self.assertTrue(Ambiente.objects.filter(codigo='REC-001', publicado=True).exists())

        # 3. Rechazar geometría incompatible al intentar anexar polígono a capa de puntos
        geo_poly = json.dumps({
            'type': 'FeatureCollection',
            'features': [{
                'type': 'Feature',
                'geometry': {
                    'type': 'Polygon',
                    'coordinates': [[[-63.191, -17.777], [-63.191, -17.778], [-63.190, -17.778], [-63.191, -17.777]]],
                },
                'properties': {'nombre': 'Poligono Erroneo'},
            }],
        }).encode('utf-8')
        r_bad = self.client.post(
            reverse('api_sig_capa_importar'),
            {
                'archivo': SimpleUploadedFile('poly.geojson', geo_poly, content_type='application/json'),
                'capa_destino': 'sys:ambientes',
            },
        )
        self.assertEqual(r_bad.status_code, 400)

        # 4. Rechazo didáctico de proyectos QGIS .qgs/.qgz y descarga + carga de capas de prueba
        qgs_buf = io.BytesIO()
        with zipfile.ZipFile(qgs_buf, 'w') as zf:
            zf.writestr('proyecto.qgs', '<qgis></qgis>')
        r_qgs = self.client.post(
            reverse('api_sig_capa_importar'),
            {'archivo': SimpleUploadedFile('vicerrectorado.qgz.zip', qgs_buf.getvalue(), content_type='application/zip')},
        )
        self.assertEqual(r_qgs.status_code, 400)
        self.assertIn('proyecto de qgis', r_qgs.json()['error'].lower())

        r_dl = self.client.get(reverse('api_sig_ejemplo', args=['centros_salud']))
        self.assertEqual(r_dl.status_code, 200)
        r_imp_ej = self.client.post(
            reverse('api_sig_capa_importar'),
            {'archivo': SimpleUploadedFile('centros_salud.geojson', r_dl.content, content_type='application/json')},
        )
        self.assertEqual(r_imp_ej.status_code, 201)
        self.assertEqual(r_imp_ej.json()['importadas'], 4)

    def test_geoprocesos_postgis_y_estadisticas(self):
        self._login('admin')

        # 1. Buffer vectorial + disolución + persistencia en PostGIS
        r_buf = self.client.post(
            reverse('api_sig_geo_buffer'),
            data=json.dumps({
                'capa': 'sys:ambientes',
                'radio_m': 40,
                'disolver': True,
                'guardar_como': 'Area Influencia 40m',
            }),
            content_type='application/json',
        )
        self.assertEqual(r_buf.status_code, 201)
        self.assertEqual(r_buf.json()['total'], 1)
        self.assertIsNotNone(r_buf.json()['capa_guardada'])
        capa_buf_key = r_buf.json()['capa_guardada']['key']

        # 2. Unión espacial (Spatial Join): oficinas contenidas por edificio
        r_join = self.client.post(
            reverse('api_sig_geo_union'),
            data=json.dumps({
                'capa_poligonos': 'sys:edificios',
                'capa_objetivo': 'sys:ambientes',
                'guardar_como': 'Resumen Oficinas Edificio',
            }),
            content_type='application/json',
        )
        self.assertEqual(r_join.status_code, 201)
        self.assertGreaterEqual(r_join.json()['total_coincidencias'], 3)
        tabla_join = {r['codigo']: r for r in r_join.json()['tabla']}
        self.assertGreaterEqual(tabla_join['M145']['conteo'], 2)

        # 3. Intersección / Recorte (Clip) entre buffer y edificios
        r_int = self.client.post(
            reverse('api_sig_geo_interseccion'),
            data=json.dumps({
                'capa_entrada': 'sys:ambientes',
                'capa_mascara': capa_buf_key,
                'modo': 'recortar',
            }),
            content_type='application/json',
        )
        self.assertEqual(r_int.status_code, 200)
        self.assertGreaterEqual(r_int.json()['total'], 3)

        # 4. Centroides (ST_PointOnSurface)
        r_ctr = self.client.post(
            reverse('api_sig_geo_centroides'),
            data=json.dumps({'capa': 'sys:edificios'}),
            content_type='application/json',
        )
        self.assertEqual(r_ctr.status_code, 200)
        self.assertEqual(r_ctr.json()['total'], 2)

        # 5. Estadísticas espaciales de capa
        r_stats = self.client.get(reverse('api_sig_capa_estadisticas', args=['sys:edificios']))
        self.assertEqual(r_stats.status_code, 200)
        stats = r_stats.json()
        self.assertEqual(stats['total'], 2)
        self.assertEqual(len(stats['bbox_wgs84']), 4)
        self.assertGreater(stats['metricas']['area_total_m2'], 1000)

    def test_coordenadas_utm20s_topologia_y_ruteo(self):
        # 1. Transformación WGS84 <-> UTM Zona 20S (EPSG:32720)
        r_tr1 = self.client.get(
            reverse('api_sig_coord_transformar'),
            {'x': '-63.190317', 'y': '-17.777439', 'srid': '4326'},
        )
        self.assertEqual(r_tr1.status_code, 200)
        utm = r_tr1.json()['utm20s']
        self.assertGreater(utm['este_m'], 470000)
        self.assertGreater(utm['norte_m'], 8030000)

        r_tr2 = self.client.post(
            reverse('api_sig_coord_transformar'),
            data=json.dumps({'x': utm['este_m'], 'y': utm['norte_m'], 'srid': 32720}),
            content_type='application/json',
        )
        self.assertEqual(r_tr2.status_code, 200)
        self.assertAlmostEqual(r_tr2.json()['wgs84']['lat'], -17.777439, places=4)
        self.assertAlmostEqual(r_tr2.json()['wgs84']['lon'], -63.190317, places=4)

        # 2. Auditoría y reparación topológica PostGIS (permisos + auto-vinculación)
        self.client.logout()
        self.assertEqual(self.client.get(reverse('api_sig_topologia_auditar')).status_code, 403)

        tit = Ambiente.objects.get(codigo='CAMPUS-RTT-TIT')
        ae = Ambiente.objects.get(codigo='M145-AE-OF')
        huerfana = Ambiente.objects.create(
            codigo='M145-HUERF',
            nombre='Oficina sin vinculo edificio',
            tipo_ambiente=ae.tipo_ambiente,
            edificio=None,
            sede=ae.sede,
            piso=0,
            publicado=True,
            geom=Point(-63.19046, -17.77875, srid=4326),
            grupo=ae.grupo,
        )

        self._login('editor_vice')
        r_aud = self.client.get(reverse('api_sig_topologia_auditar'))
        self.assertEqual(r_aud.status_code, 200)
        huerf_ids = [item['codigo'] for item in r_aud.json()['oficinas_sin_edificio']]
        self.assertIn(huerfana.codigo, huerf_ids)

        # Editor no puede ejecutar reparación global
        r_rep_ed = self.client.post(
            reverse('api_sig_topologia_reparar'),
            data=json.dumps({'accion': 'vincular_oficinas_edificio'}),
            content_type='application/json',
        )
        self.assertEqual(r_rep_ed.status_code, 403)

        self._login('admin')
        r_rep_adm = self.client.post(
            reverse('api_sig_topologia_reparar'),
            data=json.dumps({'accion': 'vincular_oficinas_edificio'}),
            content_type='application/json',
        )
        self.assertEqual(r_rep_adm.status_code, 200)
        self.assertGreaterEqual(r_rep_adm.json()['reparadas'], 1)
        huerfana.refresh_from_db()
        self.assertEqual(huerfana.edificio.codigo, 'M145')

        # 3. Análisis de red peatonal sobre sys:vias y fallback geodésico
        sede = Sede.objects.get(codigo='CAMPUS')
        grupo5 = Grupo.objects.get(pk=5)
        Via.objects.create(
            codigo='VIA-RUTA-M145-RTT',
            tipo_via=TipoVia.objects.get(codigo='SENDERO'),
            nombre='Sendero M145 - Vicerrectorado',
            sede=sede,
            accesible=True,
            publicado=True,
            geom=LineString(
                (ae.geom.x, ae.geom.y),
                (-63.19038, -17.7781),
                (tit.geom.x, tit.geom.y),
                srid=4326,
            ),
            grupo=grupo5,
        )
        self.client.logout()
        r_ruta_red = self.client.get(
            reverse('api_sig_ruta'),
            {
                'origen_lat': str(ae.geom.y),
                'origen_lon': str(ae.geom.x),
                'destino_lat': str(tit.geom.y),
                'destino_lon': str(tit.geom.x),
            },
        )
        self.assertEqual(r_ruta_red.status_code, 200)
        self.assertEqual(r_ruta_red.json()['modo'], 'red_peatonal')
        self.assertIn('Sendero M145 - Vicerrectorado', r_ruta_red.json()['tramos_usados'])
        self.assertGreater(r_ruta_red.json()['distancia_m'], 100)

        r_ruta_dir = self.client.get(
            reverse('api_sig_ruta'),
            {
                'origen_lat': '-17.7950',
                'origen_lon': '-63.2050',
                'destino_lat': str(tit.geom.y),
                'destino_lon': str(tit.geom.x),
            },
        )
        self.assertEqual(r_ruta_dir.status_code, 200)
        self.assertEqual(r_ruta_dir.json()['modo'], 'geodesica_directa')

        # 4. Visor e esquema OpenAPI reflejan los nuevos módulos SIG
        self._login('admin')
        r_visor = self.client.get(reverse('visor'))
        for elem in (
            'data-tab="geoproceso"', 'id="btn-ir-xy"', 'id="btn-geo-buffer"', 'id="btn-topo-auditar"',
            'id="dlg-entidad-form"', 'id="btn-tabla-nueva-ent"', 'id="btn-tabla-eliminar-sel"',
            'id="btn-prop-add-campo"', 'id="btn-nueva-capa-add-campo"',
        ):
            self.assertContains(r_visor, elem)
        schema = self.client.get(reverse('api_schema')).json()
        self.assertIn('/api/sig/geoprocesos/buffer/', schema['paths'])
        self.assertIn('/api/sig/topologia/auditar/', schema['paths'])
        self.assertIn('/api/sig/ruta/', schema['paths'])
