import json
from pathlib import Path

from django.conf import settings
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from apps.geodatos.models import Ambiente
from apps.geodatos.tests.datos import crear_datos_prueba


class PanelTests(TestCase):
    def setUp(self):
        self.datos = crear_datos_prueba()
        fixture_path = (
            Path(settings.BASE_DIR)
            / "docs"
            / "etapa-1-portal"
            / "contrato"
            / "fixtures"
            / "editar_peticion.json"
        )
        with fixture_path.open(encoding="utf-8") as fixture_file:
            self.editar_peticion = json.load(fixture_file)

    def _dato(self, *claves):
        for clave in claves:
            if clave in self.datos:
                return self.datos[clave]
            for grupo_datos in self.datos.values():
                if isinstance(grupo_datos, dict) and clave in grupo_datos:
                    return grupo_datos[clave]
        self.fail(f"crear_datos_prueba() no devolvió ninguna de estas claves: {claves}")

    def _iniciar_como(self, usuario):
        self.client.force_login(usuario)

    def _ambiente(self, codigo):
        return Ambiente.objects.get(codigo=codigo)

    def test_sin_sesion_panel_redirige_a_acceso(self):
        response = self.client.get(reverse("panel"))

        self.assertRedirects(
            response,
            "/acceso/?next=/panel/",
            fetch_redirect_response=False,
        )

    def test_editor_ve_solo_ambientes_de_su_grupo_y_resumen(self):
        self._iniciar_como(self._dato("editor_vice"))

        response = self.client.get(reverse("panel"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CAMPUS-RTT-TIT")
        self.assertContains(response, "M145-AE-OF")
        self.assertContains(response, "CAMPUS-RTT-REG")
        self.assertNotContains(response, "M145-OTRO-OF")
        self.assertEqual(response.context["resumen"]["publicadas"], 2)
        self.assertEqual(response.context["resumen"]["borradores"], 1)

    def test_panel_filtra_por_estado_y_busqueda(self):
        self._iniciar_como(self._dato("editor_vice"))

        borradores = self.client.get(reverse("panel"), {"estado": "borradores"})
        self.assertContains(borradores, "CAMPUS-RTT-REG")
        self.assertNotContains(borradores, "CAMPUS-RTT-TIT")

        por_nombre = self.client.get(reverse("panel"), {"q": "titulos"})
        self.assertContains(por_nombre, "CAMPUS-RTT-TIT")
        self.assertNotContains(por_nombre, "CAMPUS-RTT-REG")

    def test_editor_publica_ambiente_de_su_grupo(self):
        self._iniciar_como(self._dato("editor_vice"))
        url = reverse("panel_publicacion", kwargs={"codigo": "CAMPUS-RTT-REG"})

        response = self.client.post(url)

        self.assertRedirects(response, reverse("panel"), fetch_redirect_response=False)
        self.assertTrue(self._ambiente("CAMPUS-RTT-REG").publicado)
        mensajes = [str(mensaje) for mensaje in get_messages(response.wsgi_request)]
        self.assertTrue(
            any("ahora está publicada en el mapa" in mensaje for mensaje in mensajes)
        )

    def test_editor_no_puede_publicar_ambiente_de_otro_grupo(self):
        self._iniciar_como(self._dato("editor_vice"))
        url = reverse("panel_publicacion", kwargs={"codigo": "M145-OTRO-OF"})

        response = self.client.post(url)

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Esta oficina pertenece a otro grupo", status_code=403)

    def test_editor_guarda_edicion_desde_fixture(self):
        self._iniciar_como(self._dato("editor_vice"))
        url = reverse("panel_editar", kwargs={"codigo": "CAMPUS-RTT-TIT"})

        response = self.client.post(url, self.editar_peticion)

        self.assertRedirects(response, reverse("panel"), fetch_redirect_response=False)
        self.assertEqual(
            self._ambiente("CAMPUS-RTT-TIT").nombre,
            self.editar_peticion["nombre"],
        )
        mensajes = [str(mensaje) for mensaje in get_messages(response.wsgi_request)]
        self.assertTrue(any("se guardaron" in mensaje for mensaje in mensajes))

    def test_edicion_fuera_del_edificio_no_guarda_cambios(self):
        self._iniciar_como(self._dato("editor_vice"))
        ambiente = self._ambiente("CAMPUS-RTT-TIT")
        estado_original = (ambiente.nombre, ambiente.piso, ambiente.publicado)
        peticion = self.editar_peticion.copy()
        peticion["lat"] = "-17.7776694"
        peticion["lon"] = "-63.1900133"
        url = reverse("panel_editar", kwargs={"codigo": "CAMPUS-RTT-TIT"})

        response = self.client.post(url, peticion)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "37 m del edificio CAMPUS-RTT")
        ambiente.refresh_from_db()
        self.assertEqual(
            (ambiente.nombre, ambiente.piso, ambiente.publicado),
            estado_original,
        )

    def test_edicion_con_piso_fuera_de_rango_muestra_error(self):
        self._iniciar_como(self._dato("editor_vice"))
        peticion = self.editar_peticion.copy()
        peticion["piso"] = "1"
        url = reverse("panel_editar", kwargs={"codigo": "CAMPUS-RTT-TIT"})

        response = self.client.post(url, peticion)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "usa un valor entre 0 y 0")

    def test_administrador_ve_todos_los_ambientes(self):
        administrador = self._dato("administrador", "admin", "superusuario")
        self._iniciar_como(administrador)

        response = self.client.get(reverse("panel"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Todos los grupos")
        self.assertEqual(len(response.context["ambientes"]), 4)
        for codigo in (
            "CAMPUS-RTT-TIT",
            "M145-AE-OF",
            "CAMPUS-RTT-REG",
            "M145-OTRO-OF",
        ):
            self.assertContains(response, codigo)

    def test_administrador_publica_capa_hacia_portal_global(self):
        from apps.capas.models import Capa

        capa = Capa.objects.create(
            codigo="PRUEBA-GLOBAL",
            nombre="Rutas de emergencia",
            tipo_geometria="LineString",
            publicada=False,
            visible=False,
        )
        r_anon_antes = self.client.get(reverse("api_sig_capas"))
        self.assertFalse(any(c["codigo"] == "PRUEBA-GLOBAL" for c in r_anon_antes.json()["capas"]))

        administrador = self._dato("administrador", "admin", "superusuario")
        self._iniciar_como(administrador)
        resp = self.client.post(reverse("panel_capa_publicacion", kwargs={"codigo": capa.codigo}))
        self.assertEqual(resp.status_code, 302)
        capa.refresh_from_db()
        self.assertTrue(capa.publicada)

        self.client.logout()
        r_anon_despues = self.client.get(reverse("api_sig_capas"))
        self.assertTrue(any(c["codigo"] == "PRUEBA-GLOBAL" for c in r_anon_despues.json()["capas"]))

    def test_editor_no_puede_gestionar_capas_ni_sincronizar(self):
        from apps.capas.models import Capa

        capa = Capa.objects.create(codigo="CAPA-SOLO-ADMIN", nombre="Solo Admin", tipo_geometria="Point")
        self._iniciar_como(self._dato("editor_vice"))

        r_pub = self.client.post(reverse("panel_capa_publicacion", kwargs={"codigo": capa.codigo}))
        self.assertEqual(r_pub.status_code, 403)

        r_sync = self.client.post(reverse("panel_sincronizar_vicerrectorado"))
        self.assertEqual(r_sync.status_code, 403)

    def test_administrador_ve_modulos_sig_en_panel(self):
        administrador = self._dato("administrador", "admin", "superusuario")
        self._iniciar_como(administrador)

        resp = self.client.get(reverse("panel"))
        self.assertContains(resp, "Gestor de Capas")
        self.assertContains(resp, "Cargar / Adicionar Mapas")
        self.assertContains(resp, "Visualizar Mapa Global")
        self.assertContains(resp, "Configurar Portal")
        self.assertContains(resp, "Bitácora")
        self.assertContains(resp, "Usuarios y Roles")
        self.assertNotContains(resp, "/admin/")

    def test_modulos_nativos_portal_bitacora_usuarios_y_nueva_oficina(self):
        from django.contrib.auth import get_user_model
        from apps.portal.models import ConfiguracionPortal

        # Editor bloqueado en módulos exclusivos de administrador
        self._iniciar_como(self._dato("editor_vice"))
        self.assertEqual(self.client.get(reverse("panel_portal_config")).status_code, 403)
        self.assertEqual(self.client.get(reverse("panel_bitacora")).status_code, 403)
        self.assertEqual(self.client.get(reverse("panel_usuarios")).status_code, 403)

        # Administrador configura Portal Público y verifica efecto inmediato en /
        administrador = self._dato("administrador", "admin", "superusuario")
        self._iniciar_como(administrador)
        r_cfg = self.client.post(reverse("panel_portal_config"), {
            "titulo_portal": "Mapa Institucional UAGRM",
            "subtitulo_portal": "Unidades y dependencias",
            "mapa_base_inicial": "satelite",
            "mostrar_edificios": "on",
            "mostrar_leyenda": "on",
        })
        self.assertEqual(r_cfg.status_code, 302)
        self.assertEqual(ConfiguracionPortal.obtener().mapa_base_inicial, "satelite")

        r_home = self.client.get(reverse("home"))
        self.assertContains(r_home, "Mapa Institucional UAGRM")

        # Crear usuario nativamente (sin /admin/)
        grupo_vice = self._dato("editor_vice").perfilusuario.grupo
        r_usr = self.client.post(reverse("panel_usuarios"), {
            "accion": "crear",
            "username": "editor_rectorado",
            "email": "rectorado@uagrm.edu.bo",
            "password": "ClaveSegura2026!",
            "rol": "editor",
            "grupo_id": str(grupo_vice.id),
        })
        self.assertEqual(r_usr.status_code, 302)
        nuevo_u = get_user_model().objects.get(username="editor_rectorado")
        self.assertTrue(nuevo_u.is_staff)
        self.assertFalse(nuevo_u.is_superuser)
        self.assertEqual(nuevo_u.perfilusuario.grupo_id, grupo_vice.id)

        # Nueva oficina nativa (/panel/ambientes/nuevo/)
        r_new = self.client.post(reverse("panel_crear"), {
            "codigo": "REC-OF-TEST",
            "nombre": "Secretaría General de Rectorado",
            "tipo_ambiente": "OFICINA",
            "piso": "0",
            "lat": "-17.7763",
            "lon": "-63.1945",
            "publicado": "on",
        })
        self.assertEqual(r_new.status_code, 302)
        self.assertTrue(Ambiente.objects.filter(codigo="REC-OF-TEST", publicado=True).exists())

        # Bitácora muestra eventos recientes y exporta CSV
        r_bit = self.client.get(reverse("panel_bitacora"))
        self.assertContains(r_bit, "REC-OF-TEST")
        self.assertContains(r_bit, "editor_rectorado")
        r_csv = self.client.get(reverse("panel_bitacora"), {"formato": "csv"})
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("text/csv", r_csv["Content-Type"])
