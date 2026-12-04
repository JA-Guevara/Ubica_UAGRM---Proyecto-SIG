from django.test import TestCase
from django.urls import reverse

from apps.geodatos.tests.datos import crear_datos_prueba


class ApiPublicaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_datos_prueba()

    def test_ambientes_publicados_y_coordenadas(self):
        response = self.client.get(reverse('api_ambientes'))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['type'], 'FeatureCollection')
        self.assertEqual(data['total'], 3)
        ids = {feature['id'] for feature in data['features']}
        self.assertNotIn('CAMPUS-RTT-REG', ids)
        titulos = next(
            feature
            for feature in data['features']
            if feature['id'] == 'CAMPUS-RTT-TIT'
        )
        self.assertEqual(
            titulos['geometry']['coordinates'],
            [-63.190317, -17.777439],
        )

    def test_filtro_por_sede(self):
        response = self.client.get(reverse('api_ambientes'), {'sede': 'CAMPUS'})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreaterEqual(data['total'], 1)
        for feature in data['features']:
            self.assertEqual(feature['properties']['sede']['codigo'], 'CAMPUS')

    def test_edificios_publicados(self):
        response = self.client.get(reverse('api_edificios'))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        m145 = next(
            feature for feature in data['features']
            if feature['id'] == 'M145'
        )
        self.assertIn('area_m2', m145['properties'])
        self.assertGreaterEqual(m145['properties']['ambientes_publicados'], 1)

    def test_busqueda_sin_tildes_y_por_servicio(self):
        for query in ('titulos', 'TÍTULOS'):
            response = self.client.get(reverse('api_buscar'), {'q': query})
            self.assertEqual(response.status_code, 200)
            results = response.json()['resultados']
            self.assertIn(
                'CAMPUS-RTT-TIT',
                [item['codigo'] for item in results],
            )

        response = self.client.get(reverse('api_buscar'), {'q': 'apostilla'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'CAMPUS-RTT-TIT',
            [item['codigo'] for item in response.json()['resultados']],
        )

    def test_consulta_corta(self):
        response = self.client.get(reverse('api_buscar'), {'q': 'a'})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['codigo'], 'consulta_corta')

    def test_busqueda_vacia(self):
        response = self.client.get(reverse('api_buscar'), {'q': 'biblioteca'})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['total'], 0)
        self.assertEqual(data['resultados'], [])

    def test_busqueda_nunca_devuelve_borradores(self):
        response = self.client.get(reverse('api_buscar'), {'q': 'registro'})

        self.assertEqual(response.status_code, 200)
        ids = {item['codigo'] for item in response.json()['resultados']}
        self.assertNotIn('CAMPUS-RTT-REG', ids)
