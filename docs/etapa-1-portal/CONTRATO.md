# Contrato · Etapa 1 · CU-01 · Portal público, acceso del personal y administración

Este documento fija los nombres que cruzan de un repo a otro. Nadie los cambia sin acuerdo.

## Endpoints

| ID | Método | Ruta | Permiso | Entrada | Salida | Errores |
|---|---|---|---|---|---|---|
| E1 | GET | `/ (name=home)` | público | ?ambiente=<codigo> opcional (selecciona y centra) | HTML portal/home.html con el contexto de inicio_contexto | — |
| E2 | GET | `/api/mapa/ambientes/ (name=api_ambientes)` | público | ?sede=<codigo> opcional | GeoJSON FeatureCollection de ambientes publicados + total | — |
| E3 | GET | `/api/mapa/edificios/ (name=api_edificios)` | público | — | GeoJSON FeatureCollection de edificios con al menos un ambiente publicado + total | — |
| E4 | GET | `/api/buscar/ (name=api_buscar)` | público | ?q=<texto> (mínimo 2 caracteres, sin importar tildes ni mayúsculas) | JSON {q, total, resultados[]} con hasta 20 ambientes publicados | consulta_corta |
| E5 | GET | `/oficina/<codigo>/ (name=ambiente_detalle)` | público | codigo en la URL | HTML portal/ficha.html con el contexto de ficha_contexto | ambiente_no_encontrado |
| E6 | GET | `/oficina/<codigo>/qr.svg (name=ambiente_qr)` | público | codigo en la URL; ?descargar=1 opcional | image/svg+xml con el QR de la URL absoluta de la ficha; con descargar=1 agrega Content-Disposition attachment | ambiente_no_encontrado |
| E7 | GET/POST | `/acceso/ (name=login)` | público | POST username, password, next | HTML portal/login.html; al ingresar redirige a next o a /panel/ | credenciales_invalidas, cuenta_sin_permiso |
| E8 | POST | `/salir/ (name=logout)` | sesión iniciada | csrf | 302 a / con mensaje | — |
| E9 | GET | `/panel/ (name=panel)` | staff (RN5); filtra por grupo (RN6) | ?estado=todas\|publicadas\|borradores, ?q=<texto> | HTML portal/dashboard.html con el contexto de panel_contexto | requiere_staff |
| E10 | POST | `/panel/ambientes/<codigo>/publicacion/ (name=panel_publicacion)` | staff + geodatos.publicar_ambiente + mismo grupo | csrf | 302 a /panel/ con mensaje; alterna publicado | requiere_staff, ambiente_ajeno, ambiente_no_encontrado |
| E11 | GET/POST | `/panel/ambientes/<codigo>/editar/ (name=panel_editar)` | staff + geodatos.change_ambiente + mismo grupo | POST con los campos de editar_peticion | HTML portal/ambiente_form.html; si es válido, 302 a /panel/ con mensaje | requiere_staff, ambiente_ajeno, ambiente_no_encontrado, formulario_invalido, ubicacion_fuera_de_edificio, piso_invalido |
| E12 | GET | `/admin/ (Django admin)` | staff; editores limitados a su grupo en Ambiente | — | Admin con marca UbicaUAGRM, mapa en edificios y ambientes, acciones Publicar y Retirar | requiere_staff |
| E13 | CLI | `manage.py importar_gpkg <ruta.gpkg> --grupo 5 --unidades <unidades.json> [--publicar]` | consola del servidor | GeoPackage con capas edificio y ambiente | Resumen de creados y actualizados; idempotente por codigo | archivo_invalido |

## Errores

| Código | HTTP | Cuándo |
|---|---|---|
| `consulta_corta` | 400 | q tiene menos de 2 caracteres sin espacios |
| `ambiente_no_encontrado` | 404 | codigo inexistente o, en el portal público, ambiente no publicado |
| `credenciales_invalidas` | 200 | usuario o contraseña no coinciden (error del formulario de acceso) |
| `cuenta_sin_permiso` | 200 | la cuenta existe y la contraseña es correcta, pero está inactiva o no es staff |
| `requiere_staff` | 302 | sin sesión staff: redirige a /acceso/?next=<ruta> |
| `ambiente_ajeno` | 403 | un editor actúa sobre un ambiente de otro grupo |
| `formulario_invalido` | 200 | campos obligatorios vacíos o con formato incorrecto; se vuelve a mostrar el formulario con errores |
| `ubicacion_fuera_de_edificio` | 200 | el punto queda a más de 10 m del edificio (RN4) |
| `piso_invalido` | 200 | piso fuera de 0..pisos−1 (RN7) |
| `archivo_invalido` | CLI 1 | el GeoPackage no existe o no tiene las capas edificio y ambiente |

## Datos y permisos

| Elemento | Detalle |
|---|---|
| `Componentes PostGIS que usa el proyecto` | Extensión postgis (migración 0001): tipos geometry(Point\|MultiPolygon, 4326), tabla spatial_ref_sys y funciones ST_*. GeoDjango crea un índice espacial GiST por cada campo geométrico (spatial_index=True, no se desactiva). Distancias y áreas en metros con cast a geography (ST_Distance, ST_Area). Extensión unaccent (migración 0002) para buscar sin tildes. La importación del GeoPackage usa GDAL (OSGeo4W) en el equipo, no en la base. Detalle en docs/00-fundamentos/postgis-componentes.md. |
| `geodatos.Grupo` | id SmallInteger PK (1–22 = número del tema) · codigo único (VICE2) · tema · contacto (opcional). Catálogo cargado por migración. |
| `geodatos.Sede` | codigo único (CAMPUS, CU, VALLECITO, MUSEO) · nombre · tipo (campus \| sede_provincial \| instalacion_externa) · municipio (Santa Cruz de la Sierra) · direccion · geom MultiPolygon 4326 null · area_m2 (calculada). |
| `geodatos.Edificio` | codigo único · nombre · alias ArrayField(text) · sede FK null · uso (academico \| administrativo \| servicios \| deportivo \| mixto) · pisos ≥ 1 · ascensor · descripcion · geom MultiPolygon 4326 null · centro Point (calculado, punto sobre la superficie) · area_m2 (calculada) · grupo FK · verificado_en · creado_en · actualizado_en. |
| `geodatos.Unidad` | codigo único (padre-sigla: VICE-DICAA-TIT) · nombre · sigla · alias[] · tipo (autoridad \| direccion \| departamento \| organo_especial \| gremio \| postgrado \| facultad \| carrera \| instituto \| centro) · padre FK self null · responsable · cargo_responsable · descripcion · servicios[] · correo · web · grupo FK. |
| `geodatos.TipoAmbiente` | codigo único · nombre · categoria · color #RRGGBB · icono · orden · descripcion. Catálogo cargado por migración. |
| `geodatos.Ambiente` | codigo único · nombre · alias[] · tipo_ambiente FK obligatorio · unidad FK null · edificio FK null · sede FK (si falta, la del edificio) · piso SmallInteger default 0 · referencia · encargado · telefono · horario · servicios[] · descripcion · verificado_en · publicado bool default False · geom Point 4326 obligatorio · grupo FK · creado_en · actualizado_en. Meta.permissions = [('publicar_ambiente', 'Puede publicar ambientes en el portal')]. |
| `Ambiente: reglas del modelo (O0.1)` | clean(): RN4 con ST_Distance geography (mensaje «La ubicación está a {n} m del edificio {codigo}; el máximo es 10 m. Mueve el punto dentro o junto al edificio.») y RN7 (mensaje «El edificio {codigo} tiene {pisos} piso(s): usa un valor entre 0 y {pisos-1}.»). puede_editar(usuario) y AmbienteQuerySet.editables_por(usuario) (RN6). piso_texto: 0 → «Planta baja», n → «Piso n». |
| `Cálculos al guardar (O1.1)` | Edificio y Sede: area_m2 = ST_Area(geom::geography) redondeado a 2 decimales; Edificio.centro = punto sobre la superficie. Ambiente: sede = sede del edificio si viene vacía. Nadie escribe estos campos a mano. |
| `geodatos.PerfilUsuario` | usuario OneToOne(AUTH_USER_MODEL) · grupo FK Grupo. Un editor sin perfil no ve ningún ambiente. |
| `Roles` | Grupo de Django «Editores» con geodatos.view_*, geodatos.change_ambiente y geodatos.publicar_ambiente (comando crear_roles, O1.2). Administrador = is_superuser. |
| `Catálogo de grupos (migración 0004)` | 1 RECT1 · 2 RECT2 · 3 RECT3 · 4 VICE1 · 5 VICE2 · 6 ORGESP · 7 FUP · 8 POSG · 9 FAC · 10 CARR · 11 ACRED · 12 EXTINV · 13 DTIC · 14 LAB · 15 BIBLIO · 16 CENTROS · 17 KIOSCOS · 18 DEPORTE · 19 COMIDA · 20 PARQUEO · 21 MOVIL · 22 RUTAS. tema = texto del punto en el enunciado (5 = «Oficinas administrativas del Vicerrectorado (2)»). |
| `Catálogo de sedes (migración 0004)` | CAMPUS · Campus Universitario (campus) · CU · Ciudad Universitaria (campus) · VALLECITO · El Vallecito (campus) · MUSEO · Museo de Historia Natural Noel Kempff Mercado (instalacion_externa). |
| `Catálogo de tipos de ambiente (migración 0004)` | administrativo #1F6FEB: OFICINA, SECRETARIA, CAJA · academico #8250DF: AULA, LABORATORIO, BIBLIOTECA, AUDITORIO · investigacion_extension #CF222E: INVESTIGACION, EXTENSION, CENTRO_INTERNO · tecnologia #2DA44E: CPD, SALA_COMPUTO · servicios #BC4C00: KIOSCO, FOTOCOPIADORA, COMEDOR, GUARDERIA · salud_seguridad #DB2777: CONSULTORIO, ENFERMERIA (18 tipos). |
| `data/vicerrectorado/unidades.json` | 10 unidades del grupo 5: VICE-RECTORADO Vicerrectorado (autoridad) · VICE-DICAA Dirección de Calidad Académica y Acreditación (direccion, padre VICE-RECTORADO) · VICE-DICAA-ESC Escalafón Docente · VICE-DICAA-AE Admisión Estudiantil · VICE-DICAA-REG Registro y Trámites · VICE-DICAA-TIT Títulos (departamento, padre VICE-DICAA) · VICE-DEDTE Educación a Distancia y Tecnología Educativa · VICE-DUBS Dirección Universitaria de Bienestar Social · VICE-DGP Dirección General de Posgrado · VICE-OV Orientación Vocacional (direccion, padre VICE-RECTORADO). |
| `Mapeo GeoPackage → modelos` | edificio: codigo, nombre, alias (texto → [alias]), sede (codigo), pisos, ascensor, descripcion, uso (en minúsculas), grupo_id. ambiente: codigo, nombre, alias, tipo (codigo de TipoAmbiente), unidad (codigo), edificio (codigo), piso, referencia, encargado, telefono, horario, servicios (texto separado por coma o punto y coma → lista), descripcion, verificado_en, grupo_id. Se actualiza por codigo (idempotente). |
| `Datos de prueba (apps/geodatos/tests/datos.py)` | crear_datos_prueba() crea: edificios M145 (MULTIPOLYGON (((-63.1906570 -17.7786697, -63.1906861 -17.7788142, -63.1903498 -17.7788697, -63.1903231 -17.7787287, -63.1906570 -17.7786697)))) y CAMPUS-RTT (MULTIPOLYGON (((-63.1904669 -17.7773348, -63.1906418 -17.7774181, -63.1905495 -17.7775973, -63.1904584 -17.7775516, -63.1904724 -17.7775279, -63.1902502 -17.7774262, -63.1903218 -17.7772863, -63.1904609 -17.7773464, -63.1904669 -17.7773348)))), ambos sede CAMPUS, grupo 5, pisos=1 y area_m2 fijada (579.9 y 706.4) porque el cálculo al guardar llega en O1.1; unidades VICE-RECTORADO, VICE-DICAA, VICE-DICAA-AE, VICE-DICAA-TIT, VICE-DICAA-REG; ambientes CAMPUS-RTT-TIT (publicado, POINT (-63.190317 -17.777439), servicios Requisitos/Apostilla/Seguimiento de títulos, horario 08:30 a 18:30), M145-AE-OF (publicado, POINT (-63.190423 -17.778731)), CAMPUS-RTT-REG (borrador, POINT (-63.190442 -17.777495)) del grupo 5 y M145-OTRO-OF (publicado, grupo 4, POINT (-63.190500 -17.778780)); todos los ambientes tipo OFICINA, sede CAMPUS y piso 0; CAMPUS-RTT-TIT y CAMPUS-RTT-REG en el edificio CAMPUS-RTT, M145-AE-OF y M145-OTRO-OF en M145; usuarios admin (superusuario), editor_vice (staff, perfil grupo 5) y editor_otro (staff, perfil grupo 4), ambos con los permisos geodatos.view_*, geodatos.change_ambiente y geodatos.publicar_ambiente asignados directamente (el grupo «Editores» lo crea crear_roles en O1.2), visitante (sin staff), inactivo (staff, is_active=False). La contraseña de prueba es la constante CLAVE_PRUEBA del módulo. Puntos de control: a 5 m de CAMPUS-RTT POINT (-63.1902273 -17.777464); a 37 m POINT (-63.1900133 -17.7776694). |
| `Fuentes externas (mapas base)` | Contexto global mapas_base (context processor apps.portal.context_processors.mapas_base) = settings.MAPAS_BASE. No llevan clave ni van en la base de datos; son configuración no secreta. manage.py verificar muestra cada fuente con su dominio y si responde (descarga la tesela 0/0/0 con 5 s de espera). |

## Fixtures

Datos de ejemplo: la UI los usa como simulación y las pruebas del backend comprueban que sus respuestas tienen esta forma.

| Nombre | Archivo | Endpoint | Tipo |
|---|---|---|---|
| inicio_contexto | `contrato/fixtures/inicio_contexto.json` | E1 | respuesta |
| api_ambientes | `contrato/fixtures/api_ambientes.json` | E2 | respuesta |
| api_edificios | `contrato/fixtures/api_edificios.json` | E3 | respuesta |
| api_buscar | `contrato/fixtures/api_buscar.json` | E4 | respuesta |
| api_buscar_vacio | `contrato/fixtures/api_buscar_vacio.json` | E4 | respuesta |
| error_consulta_corta | `contrato/fixtures/error_consulta_corta.json` | E4 | error |
| ficha_contexto | `contrato/fixtures/ficha_contexto.json` | E5 | respuesta |
| error_ambiente_no_encontrado | `contrato/fixtures/error_ambiente_no_encontrado.json` | E5 | error |
| qr_respuesta | `contrato/fixtures/qr_respuesta.json` | E6 | respuesta |
| acceso_contexto | `contrato/fixtures/acceso_contexto.json` | E7 | respuesta |
| error_credenciales_invalidas | `contrato/fixtures/error_credenciales_invalidas.json` | E7 | error |
| error_cuenta_sin_permiso | `contrato/fixtures/error_cuenta_sin_permiso.json` | E7 | error |
| salir_respuesta | `contrato/fixtures/salir_respuesta.json` | E8 | respuesta |
| panel_contexto | `contrato/fixtures/panel_contexto.json` | E9 | respuesta |
| publicacion_respuesta | `contrato/fixtures/publicacion_respuesta.json` | E10 | respuesta |
| error_ambiente_ajeno | `contrato/fixtures/error_ambiente_ajeno.json` | E10 | error |
| editar_contexto | `contrato/fixtures/editar_contexto.json` | E11 | respuesta |
| editar_peticion | `contrato/fixtures/editar_peticion.json` | E11 | peticion |
| error_ubicacion_fuera_de_edificio | `contrato/fixtures/error_ubicacion_fuera_de_edificio.json` | E11 | error |
| error_piso_invalido | `contrato/fixtures/error_piso_invalido.json` | E11 | error |
| admin_respuesta | `contrato/fixtures/admin_respuesta.json` | E12 | respuesta |
| importar_respuesta | `contrato/fixtures/importar_respuesta.json` | E13 | respuesta |
| error_archivo_invalido | `contrato/fixtures/error_archivo_invalido.json` | E13 | error |

## Otros acuerdos

- Tokens (tokens.css): --color-fondo, --color-superficie, --color-superficie-2, --color-borde, --color-texto, --color-texto-suave, --color-marca, --color-marca-fuerte, --color-marca-suave, --color-acento, --color-acento-suave, --color-oro, --color-exito(-suave), --color-alerta(-suave), --color-error(-suave), --color-foco, --mapa-edificio, --mapa-edificio-borde, --radio, --radio-sm, --sombra, --fuente, --fuente-marca. Valores claro y oscuro: copiar de la maqueta (bloques :root y [data-theme=dark]).
- Clases compartidas (base.css): .encabezado, .marca, .nav, .btn, .btn--primario, .btn--icono, .btn--sm, .campo, .tarjeta, .pill, .pill--publicado, .pill--borrador, .pill--neutro, .alerta, .alerta--error, .icono. Cada pantalla agrega su propio CSS (portal.css, ficha.css, acceso.css, panel.css).
- Tema: atributo data-theme en <html> con valores light o dark; clave localStorage «ubica-tema»; botón con data-accion="tema" y aria-label «Cambiar a tema oscuro» o «Cambiar a tema claro»; un script mínimo en el <head> aplica el tema antes de pintar.
- Mapas base: servicios EXTERNOS configurados en .env (no se guardan en nuestra base). Variables y valores por defecto: MAPA_BASE_CALLES_URL=https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png · MAPA_BASE_CALLES_ATRIBUCION=© OpenStreetMap · MAPA_BASE_SATELITE_URL=https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x} · MAPA_BASE_SATELITE_ATRIBUCION=Imágenes © Esri · MAPA_BASE_ZOOM_MAX=19. settings.MAPAS_BASE = {'calles': {nombre:'Mapa', url, atribucion, zoom_max}, 'satelite': {nombre:'Satélite', url, atribucion, zoom_max}}. base.html lo publica con json_script id="mapas-base" y todo JavaScript lo lee de ahí. Ninguna URL de teselas escrita en el código. En la Ola 1 se aceptan URLs fijas (OpenStreetMap y Esri World Imagery, Leaflet 1.9.4 desde unpkg); Q2.2 las mueve a .env.
- La URL /?ambiente=<codigo> selecciona la oficina, abre su ventana y centra el mapa.
- Fechas en la interfaz dd/mm/aaaa; en JSON, ISO (aaaa-mm-dd). Horario como texto libre.
- La URL del QR es absoluta (request.build_absolute_uri) y apunta a la ficha.
