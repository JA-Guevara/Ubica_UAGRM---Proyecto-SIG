from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from apps.geodatos.tests.datos import CLAVE_PRUEBA, crear_datos_prueba


class AccesoTests(TestCase):
    def setUp(self):
        self.datos = crear_datos_prueba()

    def _dato(self, *claves):
        for clave in claves:
            if clave in self.datos:
                return self.datos[clave]
            for grupo_datos in self.datos.values():
                if isinstance(grupo_datos, dict) and clave in grupo_datos:
                    return grupo_datos[clave]
        self.fail(f"crear_datos_prueba() no devolvió ninguna de estas claves: {claves}")

    def _iniciar_sesion(self, usuario, clave=CLAVE_PRUEBA):
        return self.client.post(
            reverse("login"),
            {"username": usuario.get_username(), "password": clave},
        )

    def _assert_sin_sesion(self):
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_get_acceso_muestra_formulario(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Iniciar sesión")
        self.assertContains(response, "Acceso del personal")

    def test_credenciales_incorrectas_muestran_mensaje_generico(self):
        editor = self._dato("editor_vice")

        response = self._iniciar_sesion(editor, "clave-incorrecta")

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Usuario o contraseña incorrectos. Vuelve a intentarlo."
        )
        self._assert_sin_sesion()

    def test_visitante_con_clave_correcta_no_inicia_sesion(self):
        visitante = self._dato("visitante")

        response = self._iniciar_sesion(visitante)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Tu cuenta no tiene acceso al panel. Pide permisos al administrador del sistema.",
        )
        self._assert_sin_sesion()

    def test_cuenta_inactiva_no_inicia_sesion(self):
        inactiva = self._dato("cuenta_inactiva", "usuario_inactivo", "inactivo")

        response = self._iniciar_sesion(inactiva)

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Tu cuenta no tiene acceso al panel. Pide permisos al administrador del sistema.",
        )
        self._assert_sin_sesion()

    def test_editor_puede_iniciar_sesion(self):
        editor = self._dato("editor_vice")

        response = self._iniciar_sesion(editor)

        self.assertRedirects(response, "/panel/", fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)

    def test_next_local_se_acepta_y_next_externo_se_descarta(self):
        editor = self._dato("editor_vice")
        next_local = "/panel/ambientes/CAMPUS-RTT-TIT/editar/"

        response_local = self.client.post(
            reverse("login"),
            {
                "username": editor.get_username(),
                "password": CLAVE_PRUEBA,
                "next": next_local,
            },
        )
        self.assertRedirects(response_local, next_local, fetch_redirect_response=False)

        self.client.logout()
        response_externo = self.client.post(
            reverse("login"),
            {
                "username": editor.get_username(),
                "password": CLAVE_PRUEBA,
                "next": "https://otro.sitio/",
            },
        )
        self.assertRedirects(response_externo, "/panel/", fetch_redirect_response=False)

    def test_staff_con_sesion_activa_es_redirigido_al_panel(self):
        self.client.force_login(self._dato("editor_vice"))

        response = self.client.get(reverse("login"))

        self.assertRedirects(response, "/panel/", fetch_redirect_response=False)

    def test_salir_redirige_y_muestra_mensaje(self):
        self.client.force_login(self._dato("editor_vice"))

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, "/", fetch_redirect_response=False)
        mensajes = [str(mensaje) for mensaje in get_messages(response.wsgi_request)]
        self.assertIn("Cerraste sesión.", mensajes)
        self._assert_sin_sesion()
