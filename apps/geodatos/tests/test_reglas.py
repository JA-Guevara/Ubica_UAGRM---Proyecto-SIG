from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.contrib.gis.geos import Point

from apps.geodatos.models import Ambiente, Grupo, Sede, TipoAmbiente
from apps.geodatos.tests.datos import crear_datos_prueba


class ReglasDatosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.datos = crear_datos_prueba()

    def test_extensiones_catalogos_e_indices_gist(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT extname FROM pg_extension WHERE extname IN ('postgis', 'unaccent')")
            extensiones = {fila[0] for fila in cursor.fetchall()}
            cursor.execute("""
                SELECT indexdef FROM pg_indexes
                WHERE tablename IN ('geodatos_ambiente', 'geodatos_edificio')
            """)
            indices = {fila[0].lower() for fila in cursor.fetchall()}
        self.assertIn('postgis', extensiones)
        self.assertIn('unaccent', extensiones)
        self.assertTrue(any('using gist' in indice and 'geom' in indice for indice in indices))
        self.assertEqual(Grupo.objects.count(), 22)
        self.assertEqual(Sede.objects.count(), 4)
        self.assertEqual(TipoAmbiente.objects.count(), 18)
        self.assertEqual(Grupo.objects.get(id=5).codigo, 'VICE2')

    def test_codigo_invalido(self):
        ambiente = self.datos['ambientes']['CAMPUS-RTT-TIT']
        ambiente.codigo = 'Oficina 1'
        with self.assertRaises(ValidationError) as contexto:
            ambiente.full_clean()
        self.assertIn('codigo', contexto.exception.message_dict)

    def test_distancia_edificio(self):
        rtt = self.datos['edificios']['CAMPUS-RTT']
        ambiente = Ambiente(
            codigo='FUERA', nombre='Fuera', tipo_ambiente=TipoAmbiente.objects.get(codigo='OFICINA'),
            edificio=rtt, sede=rtt.sede, piso=0, geom=Point(-63.1900133, -17.7776694, srid=4326),
            grupo=rtt.grupo,
        )
        with self.assertRaises(ValidationError) as contexto:
            ambiente.full_clean()
        self.assertIn('37 m del edificio CAMPUS-RTT', str(contexto.exception))

    def test_punto_cerca_pasa(self):
        rtt = self.datos['edificios']['CAMPUS-RTT']
        ambiente = Ambiente(
            codigo='CERCA', nombre='Cerca', tipo_ambiente=TipoAmbiente.objects.get(codigo='OFICINA'),
            edificio=rtt, sede=rtt.sede, piso=0, geom=Point(-63.1902273, -17.777464, srid=4326),
            grupo=rtt.grupo,
        )
        ambiente.full_clean()

    def test_piso_invalido(self):
        rtt = self.datos['edificios']['CAMPUS-RTT']
        ambiente = Ambiente(
            codigo='PISO1', nombre='Piso 1', tipo_ambiente=TipoAmbiente.objects.get(codigo='OFICINA'),
            edificio=rtt, sede=rtt.sede, piso=1, geom=Point(-63.190317, -17.777439, srid=4326),
            grupo=rtt.grupo,
        )
        with self.assertRaises(ValidationError) as contexto:
            ambiente.full_clean()
        self.assertIn('usa un valor entre 0 y 0', str(contexto.exception))

    def test_permisos_por_grupo(self):
        vice = self.datos['usuarios']['editor_vice']
        admin = self.datos['usuarios']['admin']
        propio = self.datos['ambientes']['CAMPUS-RTT-TIT']
        ajeno = self.datos['ambientes']['M145-OTRO-OF']
        sin_perfil = self.datos['usuarios']['visitante']
        self.assertTrue(propio.puede_editar(vice))
        self.assertFalse(ajeno.puede_editar(vice))
        self.assertTrue(propio.puede_editar(admin))
        self.assertTrue(ajeno.puede_editar(admin))
        self.assertEqual(Ambiente.objects.editables_por(vice).count(), 3)
        self.assertEqual(Ambiente.objects.editables_por(admin).count(), 4)
        self.assertEqual(Ambiente.objects.editables_por(sin_perfil).count(), 0)

    def test_piso_texto(self):
        ambiente = self.datos['ambientes']['CAMPUS-RTT-TIT']
        ambiente.piso = 0
        self.assertEqual(ambiente.piso_texto(), 'Planta baja')
        ambiente.piso = 3
        self.assertEqual(ambiente.piso_texto(), 'Piso 3')
