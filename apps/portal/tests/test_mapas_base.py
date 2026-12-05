import json
import re
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.geodatos.tests.datos import crear_datos_prueba


class MapasBaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_datos_prueba()

    def _extraer_mapas_base(self, response):
        html = response.content.decode('utf-8')
        match = re.search(
            r'<script id="mapas-base" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        return json.loads(match.group(1))

    def test_inicio_contiene_mapas_base_por_defecto(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        datos = self._extraer_mapas_base(response)
        self.assertIn('tile.openstreetmap.org', datos['calles']['url'])
        self.assertIn('arcgisonline.com', datos['satelite']['url'])

    @override_settings(
        MAPAS_BASE={
            'calles': {
                'nombre': 'Mapa',
                'url': 'https://tiles.ejemplo/{z}/{x}/{y}.png',
                'atribucion': 'Ejemplo',
                'zoom_max': 18,
            },
            'satelite': {
                'nombre': 'Satélite',
                'url': 'https://satelite.ejemplo/{z}/{x}/{y}.png',
                'atribucion': 'Ejemplo satélite',
                'zoom_max': 18,
            },
        }
    )
    def test_override_settings_cambia_mapas_base_en_inicio(self):
        response = self.client.get(reverse('home'))
        contenido = response.content.decode('utf-8')

        self.assertEqual(response.status_code, 200)
        self.assertIn('tiles.ejemplo', contenido)
        self.assertNotIn('openstreetmap', contenido)

    def test_ficha_incluye_mapas_base(self):
        response = self.client.get(
            reverse('ambiente_detalle', args=['CAMPUS-RTT-TIT'])
        )

        self.assertEqual(response.status_code, 200)
        datos = self._extraer_mapas_base(response)
        self.assertIn('calles', datos)
        self.assertIn('url', datos['calles'])

    def test_sin_urls_fijas_de_teselas_en_portal(self):
        portal_dir = Path(settings.BASE_DIR) / 'apps' / 'portal'
        for subcarpeta in ('static', 'templates'):
            for archivo in (portal_dir / subcarpeta).rglob('*'):
                if archivo.is_file() and archivo.suffix in (
                    '.html',
                    '.js',
                    '.css',
                ):
                    texto = archivo.read_text(encoding='utf-8')
                    self.assertNotIn(
                        'tile.openstreetmap.org',
                        texto,
                        f'URL fija encontrada en {archivo}',
                    )
                    self.assertNotIn(
                        'arcgisonline.com',
                        texto,
                        f'URL fija encontrada en {archivo}',
                    )
