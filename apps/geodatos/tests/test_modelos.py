from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.test import TestCase

from apps.geodatos.models import Ambiente
from apps.geodatos.tests.datos import crear_datos_prueba


class CalculosAlGuardarTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.datos = crear_datos_prueba()

    def test_edificio_sin_area_calcula_area(self):
        edificio = self.datos['edificios']['M145']
        edificio.area_m2 = None
        edificio.save()
        edificio.refresh_from_db()
        self.assertGreaterEqual(float(edificio.area_m2), 575)
        self.assertLessEqual(float(edificio.area_m2), 585)

    def test_edificio_centro_queda_en_poligono(self):
        edificio = self.datos['edificios']['M145']
        if edificio.centro is None:
            self.fail('O1.1 debe calcular edificio.centro')
        self.assertTrue(edificio.geom.contains(edificio.centro))

    def test_ambiente_sin_sede_toma_sede_del_edificio(self):
        ambiente = self.datos['ambientes']['CAMPUS-RTT-TIT']
        ambiente.sede = None
        ambiente.save()
        ambiente.refresh_from_db()
        self.assertEqual(ambiente.sede.codigo, 'CAMPUS')

    def test_cambiar_geometria_recalcula_area(self):
        edificio = self.datos['edificios']['M145']
        original = edificio.area_m2
        edificio.geom = MultiPolygon(Polygon((
            (-63.19070, -17.77870),
            (-63.19070, -17.77890),
            (-63.19030, -17.77890),
            (-63.19030, -17.77870),
            (-63.19070, -17.77870),
        ), srid=4326), srid=4326)
        edificio.save()
        edificio.refresh_from_db()
        self.assertNotEqual(edificio.area_m2, original)
