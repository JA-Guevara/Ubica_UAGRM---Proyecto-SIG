from django.test import TestCase
from django.core.management import call_command
from django.contrib.auth.models import Group, Permission
from django.urls import reverse

from apps.geodatos.tests.datos import crear_datos_prueba


class AdminGeodatosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.datos = crear_datos_prueba()

    def test_admin_requiere_staff(self):
        visitante = self.datos['usuarios']['visitante']
        self.client.force_login(visitante)
        respuesta = self.client.get('/admin/')
        self.assertEqual(respuesta.status_code, 302)

    def test_admin_admin_muestra_marca(self):
        self.client.force_login(self.datos['usuarios']['admin'])
        respuesta = self.client.get('/admin/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'UbicaUAGRM')

    def test_changelist_editor_filtra_grupo(self):
        self.client.force_login(self.datos['usuarios']['editor_vice'])
        respuesta = self.client.get(reverse('admin:geodatos_ambiente_changelist'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'CAMPUS-RTT-TIT')
        self.assertNotContains(respuesta, 'M145-OTRO-OF')

    def test_formulario_ambiente_tiene_mapa_gis(self):
        ambiente = self.datos['ambientes']['CAMPUS-RTT-TIT']
        self.client.force_login(self.datos['usuarios']['admin'])
        respuesta = self.client.get(
            reverse('admin:geodatos_ambiente_change', args=[ambiente.pk])
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'gis')

    def test_accion_publicar_ambiente(self):
        ambiente = self.datos['ambientes']['CAMPUS-RTT-REG']
        self.client.force_login(self.datos['usuarios']['admin'])
        respuesta = self.client.post(
            reverse('admin:geodatos_ambiente_changelist'),
            {'action': 'publicar', '_selected_action': [str(ambiente.pk)]},
        )
        self.assertEqual(respuesta.status_code, 302)
        ambiente.refresh_from_db()
        self.assertTrue(ambiente.publicado)

    def test_crear_roles_es_idempotente(self):
        call_command('crear_roles')
        call_command('crear_roles')
        grupo = Group.objects.get(name='Editores')
        codenames = set(grupo.permissions.values_list('codename', flat=True))
        self.assertIn('change_ambiente', codenames)
        self.assertIn('publicar_ambiente', codenames)
