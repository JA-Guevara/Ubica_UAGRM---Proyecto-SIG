from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.geodatos.models import Ambiente, Edificio, Unidad


class ImportarGpkgTests(TestCase):
    ruta_gpkg = 'data/vicerrectorado/edificio_vicerrectorado.gpkg'
    ruta_unidades = 'data/vicerrectorado/unidades.json'

    def test_importacion_e_idempotencia(self):
        salida = call_command(
            'importar_gpkg', self.ruta_gpkg,
            grupo=5, unidades=self.ruta_unidades,
        )
        self.assertIn('8 creados', salida)
        self.assertEqual(Edificio.objects.filter(grupo_id=5).count(), 8)
        self.assertEqual(Ambiente.objects.filter(grupo_id=5).count(), 10)
        self.assertEqual(Unidad.objects.filter(grupo_id=5).count(), 10)
        self.assertFalse(Ambiente.objects.filter(grupo_id=5, publicado=True).exists())

        salida = call_command(
            'importar_gpkg', self.ruta_gpkg,
            grupo=5, unidades=self.ruta_unidades,
        )
        self.assertIn('0 creados', salida)
        self.assertIn('8 actualizados', salida)
        self.assertIn('10 actualizados', salida)

    def test_publicacion_y_mapeo(self):
        call_command(
            'importar_gpkg', self.ruta_gpkg,
            grupo=5, unidades=self.ruta_unidades, publicar=True,
        )
        self.assertEqual(Ambiente.objects.filter(grupo_id=5, publicado=True).count(), 10)
        for ambiente in Ambiente.objects.filter(grupo_id=5):
            ambiente.full_clean()

    def test_archivo_invalido(self):
        with self.assertRaises(CommandError) as contexto:
            call_command(
                'importar_gpkg', 'archivo-inexistente.gpkg',
                grupo=5, unidades=self.ruta_unidades,
            )
        self.assertIn('archivo_invalido', str(contexto.exception))
