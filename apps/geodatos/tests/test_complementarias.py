from django.contrib.gis.geos import LineString, MultiPolygon, Point, Polygon
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from apps.geodatos.models import (
    Ambiente,
    Area,
    Edificio,
    Foto,
    Grupo,
    PuntoInteres,
    Sede,
    TipoArea,
    TipoPunto,
    TipoVia,
    Via,
)
from apps.geodatos.tests.datos import crear_datos_prueba


class CapasComplementariasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.datos = crear_datos_prueba()

    def test_catalogos_complementarios_cargados(self):
        self.assertGreaterEqual(TipoPunto.objects.count(), 9)
        self.assertGreaterEqual(TipoArea.objects.count(), 8)
        self.assertGreaterEqual(TipoVia.objects.count(), 5)

    def test_area_y_via_calculan_geometria_al_guardar(self):
        grupo5 = Grupo.objects.get(pk=5)
        sede = Sede.objects.get(codigo='CAMPUS')
        jardin = Area.objects.create(
            codigo='CAMPUS-JARD01',
            tipo_area=TipoArea.objects.get(codigo='JARDIN'),
            nombre='Jardín prueba',
            sede=sede,
            geom=MultiPolygon(
                Polygon((
                    (-63.1906, -17.7774),
                    (-63.1906, -17.7775),
                    (-63.1905, -17.7775),
                    (-63.1905, -17.7774),
                    (-63.1906, -17.7774),
                ), srid=4326),
                srid=4326,
            ),
            grupo=grupo5,
        )
        self.assertIsNotNone(jardin.area_m2)
        self.assertGreater(float(jardin.area_m2), 50)

        sendero = Via.objects.create(
            codigo='CAMPUS-V901',
            tipo_via=TipoVia.objects.get(codigo='SENDERO'),
            nombre='Sendero prueba',
            sede=sede,
            geom=LineString((-63.1906, -17.7774), (-63.1901, -17.7774), srid=4326),
            grupo=grupo5,
        )
        self.assertIsNotNone(sendero.longitud_m)
        self.assertGreater(float(sendero.longitud_m), 30)

    def test_punto_interes_valida_distancia_y_foto_un_dueno(self):
        grupo5 = Grupo.objects.get(pk=5)
        rtt = self.datos['edificios']['CAMPUS-RTT']
        punto = PuntoInteres(
            codigo='CAMPUS-RTT-EXT99',
            tipo_punto=TipoPunto.objects.get(codigo='EXTINTOR'),
            edificio=rtt,
            piso=0,
            geom=Point(-63.1900133, -17.7776694, srid=4326),
            grupo=grupo5,
        )
        with self.assertRaises(ValidationError):
            punto.full_clean()

        foto = Foto(ruta='VICE2/CAMPUS-RTT-TIT/sin-dueno.jpg', grupo=grupo5)
        with self.assertRaises(ValidationError):
            foto.full_clean()

    def test_cargar_datos_vicerrectorado_limpia_typos_y_crea_complementarias(self):
        call_command('cargar_datos_vicerrectorado')
        self.assertEqual(PuntoInteres.objects.filter(grupo_id=5).count(), 0)
        self.assertEqual(Area.objects.filter(grupo_id=5).count(), 0)
        self.assertEqual(Via.objects.filter(grupo_id=5).count(), 0)

        call_command('cargar_datos_vicerrectorado', '--con-muestra')
        rtt = Edificio.objects.get(codigo='CAMPUS-RTT')
        museo = Edificio.objects.get(codigo='MUSEO-HIST')
        self.assertIn('registros', rtt.nombre.lower())
        self.assertNotIn('resgistros', rtt.nombre.lower())
        self.assertIn('Kempff', museo.nombre)
        self.assertGreaterEqual(Ambiente.objects.filter(grupo_id=5, publicado=True).count(), 10)
        self.assertGreaterEqual(PuntoInteres.objects.filter(grupo_id=5).count(), 2)
        self.assertGreaterEqual(Area.objects.filter(grupo_id=5).count(), 2)
        self.assertGreaterEqual(Via.objects.filter(grupo_id=5).count(), 1)
