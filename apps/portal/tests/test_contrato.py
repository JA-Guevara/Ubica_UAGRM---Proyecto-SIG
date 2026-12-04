import json

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from apps.geodatos.tests.datos import crear_datos_prueba


class ContratoApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_datos_prueba()

    def fixture(self, nombre):
        ruta = (
            settings.BASE_DIR
            / 'docs'
            / 'etapa-1-portal'
            / 'contrato'
            / 'fixtures'
            / f'{nombre}.json'
        )
        with ruta.open(encoding='utf-8') as archivo:
            return json.load(archivo)

    def assert_claves_recursivas(self, esperado, real):
        self.assertIsInstance(real, type(esperado))
        if isinstance(esperado, dict):
            self.assertEqual(set(real.keys()), set(esperado.keys()))
            for clave in esperado:
                if isinstance(esperado[clave], (dict, list)):
                    self.assert_claves_recursivas(
                        esperado[clave],
                        real[clave],
                    )
        elif isinstance(esperado, list):
            self.assertGreaterEqual(len(real), len(esperado))

    def test_claves_api_ambientes(self):
        response = self.client.get(reverse('api_ambientes'))

        self.assertEqual(response.status_code, 200)
        self.assert_claves_recursivas(
            self.fixture('api_ambientes'),
            response.json(),
        )
        fixture_feature = self.fixture('api_ambientes')['features'][0]
        real_feature = response.json()['features'][0]
        self.assert_claves_recursivas(fixture_feature, real_feature)

    def test_claves_api_edificios(self):
        response = self.client.get(reverse('api_edificios'))

        self.assertEqual(response.status_code, 200)
        real = response.json()
        fixture = self.fixture('api_edificios')
        self.assert_claves_recursivas(fixture, real)
        fixture_feature = fixture['features'][0]
        real_feature = next(
            item for item in real['features']
            if item['id'] == fixture_feature['id']
        )
        self.assert_claves_recursivas(fixture_feature, real_feature)

    def test_claves_api_buscar(self):
        response = self.client.get(
            reverse('api_buscar'),
            {'q': 'titulos'},
        )

        self.assertEqual(response.status_code, 200)
        real = response.json()
        fixture = self.fixture('api_buscar')
        self.assert_claves_recursivas(fixture, real)
        real_resultado = next(
            item for item in real['resultados']
            if item['codigo'] == fixture['resultados'][0]['codigo']
        )
        self.assert_claves_recursivas(
            fixture['resultados'][0],
            real_resultado,
        )

    def test_claves_error_consulta_corta(self):
        response = self.client.get(reverse('api_buscar'), {'q': 'a'})

        self.assertEqual(response.status_code, 400)
        self.assert_claves_recursivas(
            self.fixture('error_consulta_corta'),
            response.json(),
        )
