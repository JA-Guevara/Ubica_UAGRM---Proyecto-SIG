from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.geodatos.models import Ambiente
from apps.geodatos.tests.datos import crear_datos_prueba


class PortalPublicoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        crear_datos_prueba()

    def test_inicio_publico_y_recursos(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '¿Qué oficina buscas?')
        self.assertContains(response, 'tokens.css')
        self.assertContains(response, 'base.css')
        self.assertContains(response, 'portal.css')
        self.assertContains(response, 'theme.js')

    def test_contenedor_mapa_y_tema(self):
        response = self.client.get(reverse('home'))
        content = response.content.decode()

        self.assertIn('data-url-ambientes="/api/mapa/ambientes/"', content)
        self.assertIn('data-url-edificios="/api/mapa/edificios/"', content)
        self.assertIn('data-url-buscar="/api/buscar/"', content)
        self.assertIn('data-accion="tema"', content)
        self.assertIn('aria-label="Cambiar a tema oscuro"', content)
        self.assertIn(f'href="{reverse("visor")}"', content)
        self.assertIn(f'href="{reverse("api_docs")}"', content)

    def test_filtros_por_sede(self):
        response = self.client.get(reverse('home'))

        self.assertContains(response, 'Campus · 3')

    def test_seleccion_por_codigo(self):
        response = self.client.get(
            reverse('home'),
            {'ambiente': 'CAMPUS-RTT-TIT'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'data-seleccion="CAMPUS-RTT-TIT"',
        )

    def test_acceso_personal_y_panel(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Acceso del personal')

        usuario = get_user_model().objects.get(username='editor_vice')
        self.client.force_login(usuario)
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Ir al panel')

    def test_sin_ambientes_publicados(self):
        Ambiente.objects.update(publicado=False)

        response = self.client.get(reverse('home'))

        self.assertContains(
            response,
            'Todavía no hay oficinas publicadas. Vuelve pronto.',
        )
