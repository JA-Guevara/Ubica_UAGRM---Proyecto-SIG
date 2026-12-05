from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.geodatos.models import (
    Ambiente,
    Edificio,
    Grupo,
    PerfilUsuario,
    Sede,
    TipoAmbiente,
    Unidad,
)


CLAVE_PRUEBA = 'clave-prueba-2026'


def crear_datos_prueba():
    sede = Sede.objects.get(codigo='CAMPUS')
    grupo5 = Grupo.objects.get(id=5)
    grupo4 = Grupo.objects.get(id=4)
    oficina = TipoAmbiente.objects.get(codigo='OFICINA')

    m145_geom = MultiPolygon(Polygon((
        (-63.1906570, -17.7786697),
        (-63.1906861, -17.7788142),
        (-63.1903498, -17.7788697),
        (-63.1903231, -17.7787287),
        (-63.1906570, -17.7786697),
    ), srid=4326), srid=4326)
    m145 = Edificio.objects.create(
        codigo='M145', nombre='Modulo 145', alias=['Pabellón 145'], sede=sede, uso='academico',
        pisos=1, ascensor=False, geom=m145_geom, area_m2='579.9', grupo=grupo5,
    )

    rtt_geom = MultiPolygon(Polygon((
        (-63.1904669, -17.7773348),
        (-63.1906418, -17.7774181),
        (-63.1905495, -17.7775973),
        (-63.1904584, -17.7775516),
        (-63.1904724, -17.7775279),
        (-63.1902502, -17.7774262),
        (-63.1903218, -17.7772863),
        (-63.1904609, -17.7773464),
        (-63.1904669, -17.7773348),
    ), srid=4326), srid=4326)
    rtt = Edificio.objects.create(
        codigo='CAMPUS-RTT', nombre='Edificio Campus RTT', alias=['Registros y trámites'], sede=sede,
        uso='administrativo', pisos=1, ascensor=False, geom=rtt_geom,
        area_m2='706.4', grupo=grupo5,
    )

    unidades = {}
    unidad_padre = Unidad.objects.create(
        codigo='VICE-RECTORADO', nombre='Vicerrectorado', sigla='VICE',
        alias=[], tipo='autoridad', grupo=grupo5,
    )
    unidades['VICE-RECTORADO'] = unidad_padre
    unidad_calidad = Unidad.objects.create(
        codigo='VICE-DICAA', nombre='Dirección de Calidad Académica y Acreditación',
        sigla='DICAA', alias=[], tipo='direccion', padre=unidad_padre, grupo=grupo5,
    )
    unidades['VICE-DICAA'] = unidad_calidad
    unidades['VICE-DICAA-AE'] = Unidad.objects.create(
        codigo='VICE-DICAA-AE', nombre='Admisión Estudiantil', sigla='AE',
        alias=[], tipo='departamento', padre=unidad_calidad, grupo=grupo5,
    )
    unidades['VICE-DICAA-TIT'] = Unidad.objects.create(
        codigo='VICE-DICAA-TIT', nombre='Títulos', sigla='TIT',
        alias=[], tipo='departamento', padre=unidad_calidad, grupo=grupo5,
    )
    unidades['VICE-DICAA-REG'] = Unidad.objects.create(
        codigo='VICE-DICAA-REG', nombre='Registro y Trámites', sigla='REG',
        alias=[], tipo='departamento', padre=unidad_calidad, grupo=grupo5,
    )

    ambientes = {}
    ambientes['CAMPUS-RTT-TIT'] = Ambiente.objects.create(
        codigo='CAMPUS-RTT-TIT', nombre='Dpto. de Títulos', alias=['Títulos'], tipo_ambiente=oficina,
        unidad=unidades['VICE-DICAA-TIT'], edificio=rtt, sede=sede, piso=0,
        publicado=True, geom=Point(-63.190317, -17.777439, srid=4326),
        servicios=['Requisitos', 'Apostilla', 'Seguimiento de títulos'],
        horario='08:30 a 18:30', grupo=grupo5,
    )
    ambientes['M145-AE-OF'] = Ambiente.objects.create(
        codigo='M145-AE-OF', nombre='Admisión Estudiantil', alias=['Admisión estudiantil'], tipo_ambiente=oficina,
        unidad=unidades['VICE-DICAA-AE'], edificio=m145, sede=sede, piso=0,
        servicios=['Inscripción PSA/CUP'],
        publicado=True, geom=Point(-63.190423, -17.778731, srid=4326), grupo=grupo5,
    )
    ambientes['CAMPUS-RTT-REG'] = Ambiente.objects.create(
        codigo='CAMPUS-RTT-REG', nombre='Registro y Trámites', tipo_ambiente=oficina,
        unidad=unidades['VICE-DICAA-REG'], edificio=rtt, sede=sede, piso=0,
        publicado=False, geom=Point(-63.190442, -17.777495, srid=4326), grupo=grupo5,
    )
    ambientes['M145-OTRO-OF'] = Ambiente.objects.create(
        codigo='M145-OTRO-OF', nombre='Otro ambiente', tipo_ambiente=oficina,
        unidad=None, edificio=m145, sede=sede, piso=0, publicado=True,
        geom=Point(-63.190500, -17.778780, srid=4326), grupo=grupo4,
    )

    User = get_user_model()
    usuarios = {}
    usuarios['admin'] = User.objects.create_superuser(
        username='admin', password=CLAVE_PRUEBA,
        email='admin@example.com',
    )
    usuarios['editor_vice'] = User.objects.create_user(
        username='editor_vice', password=CLAVE_PRUEBA, is_staff=True,
    )
    usuarios['editor_otro'] = User.objects.create_user(
        username='editor_otro', password=CLAVE_PRUEBA, is_staff=True,
    )
    usuarios['visitante'] = User.objects.create_user(
        username='visitante', password=CLAVE_PRUEBA,
    )
    usuarios['inactivo'] = User.objects.create_user(
        username='inactivo', password=CLAVE_PRUEBA, is_staff=True, is_active=False,
    )
    PerfilUsuario.objects.create(usuario=usuarios['editor_vice'], grupo=grupo5)
    PerfilUsuario.objects.create(usuario=usuarios['editor_otro'], grupo=grupo4)

    permisos_vista = Permission.objects.filter(
        content_type__app_label='geodatos',
        codename__startswith='view_',
    )
    permisos_edicion = Permission.objects.filter(
        content_type__app_label='geodatos',
        codename__in=['change_ambiente', 'publicar_ambiente'],
    )
    permisos = permisos_vista | permisos_edicion
    usuarios['editor_vice'].user_permissions.add(*permisos)
    usuarios['editor_otro'].user_permissions.add(*permisos)

    return {
        'edificios': {'M145': m145, 'CAMPUS-RTT': rtt},
        'ambientes': ambientes,
        'usuarios': usuarios,
        'unidades': unidades,
    }
