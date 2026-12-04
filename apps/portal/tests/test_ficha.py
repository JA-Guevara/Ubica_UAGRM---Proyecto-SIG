from django.test import TestCase
from django.urls import reverse

from apps.geodatos.tests.datos import crear_datos_prueba


class FichaPublicaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_datos_prueba()

    def test_ficha_publicada(self):
        response = self.client.get(
            reverse('ambiente_detalle', args=['CAMPUS-RTT-TIT'])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Dpto. de Títulos')
        self.assertContains(response, 'Planta baja')
        self.assertContains(response, '08:30 a 18:30')
        self.assertContains(response, 'Apostilla')

    def test_sin_telefono(self):
        response = self.client.get(
            reverse('ambiente_detalle', args=['CAMPUS-RTT-TIT'])
        )

        self.assertContains(response, 'Sin teléfono registrado')

    def test_borrador_responde_404(self):
        response = self.client.get(
            reverse('ambiente_detalle', args=['CAMPUS-RTT-REG'])
        )

        self.assertEqual(response.status_code, 404)
        self.assertContains(
            response,
            'No encontramos esa oficina',
            status_code=404,
        )

    def test_inexistente_responde_404(self):
        response = self.client.get(
            reverse('ambiente_detalle', args=['NO-EXISTE'])
        )

        self.assertEqual(response.status_code, 404)

    def test_qr_svg(self):
        response = self.client.get(
            reverse('ambiente_qr', args=['CAMPUS-RTT-TIT'])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/svg+xml')
        self.assertTrue(response.content.lstrip().startswith(b'<svg'))

    def test_qr_descargable(self):
        response = self.client.get(
            reverse('ambiente_qr', args=['CAMPUS-RTT-TIT']),
            {'descargar': '1'},
        )

        disposition = response['Content-Disposition']
        self.assertIn('attachment', disposition)
        self.assertIn(
            'filename="QR-CAMPUS-RTT-TIT.svg"',
            disposition,
        )
