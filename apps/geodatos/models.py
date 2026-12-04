from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.contrib.gis.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import connection


CODIGO_VALIDATOR = RegexValidator(
    regex=r'^[A-Z0-9-]+$',
    message='Solo admite letras mayúsculas, números y guiones.',
)


class Grupo(models.Model):
    id = models.SmallIntegerField(primary_key=True)
    codigo = models.CharField('código', max_length=20, unique=True, validators=[CODIGO_VALIDATOR])
    tema = models.CharField('tema', max_length=160)
    contacto = models.CharField('contacto', max_length=180, blank=True)

    class Meta:
        verbose_name = 'grupo de trabajo'
        verbose_name_plural = 'grupos de trabajo'
        ordering = ['id']

    def __str__(self):
        return f'{self.codigo} · {self.tema}'


class Sede(models.Model):
    TIPO_CHOICES = [
        ('campus', 'Campus'),
        ('sede_provincial', 'Sede provincial'),
        ('instalacion_externa', 'Instalación externa'),
    ]

    codigo = models.CharField('código', max_length=40, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=180)
    tipo = models.CharField('tipo', max_length=30, choices=TIPO_CHOICES)
    municipio = models.CharField('municipio', max_length=120, default='Santa Cruz de la Sierra')
    direccion = models.CharField('dirección', max_length=240, blank=True)
    geom = models.MultiPolygonField('geometría', srid=4326, null=True, blank=True)
    area_m2 = models.DecimalField('área m²', max_digits=12, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = 'sede'
        verbose_name_plural = 'sedes'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class Edificio(models.Model):
    USO_CHOICES = [
        ('academico', 'Académico'),
        ('administrativo', 'Administrativo'),
        ('servicios', 'Servicios'),
        ('deportivo', 'Deportivo'),
        ('mixto', 'Mixto'),
    ]

    codigo = models.CharField('código', max_length=40, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=180)
    alias = ArrayField(models.CharField(max_length=120), verbose_name='alias', default=list, blank=True)
    sede = models.ForeignKey(Sede, verbose_name='sede', null=True, blank=True, on_delete=models.SET_NULL)
    uso = models.CharField('uso', max_length=20, choices=USO_CHOICES)
    pisos = models.PositiveSmallIntegerField('pisos', default=1, validators=[MinValueValidator(1)])
    ascensor = models.BooleanField('ascensor', default=False)
    descripcion = models.TextField('descripción', blank=True)
    geom = models.MultiPolygonField('geometría', srid=4326, null=True, blank=True)
    centro = models.PointField('centro', srid=4326, null=True, blank=True)
    area_m2 = models.DecimalField('área m²', max_digits=12, decimal_places=2, null=True, blank=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)
    verificado_en = models.DateField('verificado', null=True, blank=True)
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    class Meta:
        verbose_name = 'edificio'
        verbose_name_plural = 'edificios'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class Unidad(models.Model):
    TIPO_CHOICES = [
        ('autoridad', 'Autoridad'),
        ('direccion', 'Dirección'),
        ('departamento', 'Departamento'),
        ('organo_especial', 'Órgano especial'),
        ('gremio', 'Gremio'),
        ('postgrado', 'Postgrado'),
        ('facultad', 'Facultad'),
        ('carrera', 'Carrera'),
        ('instituto', 'Instituto'),
        ('centro', 'Centro'),
    ]

    codigo = models.CharField('código', max_length=60, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=180)
    sigla = models.CharField('sigla', max_length=40, blank=True)
    alias = ArrayField(models.CharField(max_length=120), verbose_name='alias', default=list, blank=True)
    tipo = models.CharField('tipo', max_length=30, choices=TIPO_CHOICES)
    padre = models.ForeignKey('self', verbose_name='unidad padre', null=True, blank=True, on_delete=models.SET_NULL)
    responsable = models.CharField('responsable', max_length=180, blank=True)
    cargo_responsable = models.CharField('cargo del responsable', max_length=180, blank=True)
    descripcion = models.TextField('descripción', blank=True)
    servicios = ArrayField(models.CharField(max_length=120), verbose_name='servicios', default=list, blank=True)
    correo = models.EmailField('correo', blank=True)
    web = models.URLField('sitio web', blank=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)

    class Meta:
        verbose_name = 'unidad'
        verbose_name_plural = 'unidades'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class TipoAmbiente(models.Model):
    codigo = models.CharField('código', max_length=40, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=120)
    categoria = models.CharField('categoría', max_length=40)
    color = models.CharField('color', max_length=7)
    icono = models.CharField('icono', max_length=40, blank=True)
    orden = models.PositiveSmallIntegerField('orden', default=0)
    descripcion = models.TextField('descripción', blank=True)

    class Meta:
        verbose_name = 'tipo de ambiente'
        verbose_name_plural = 'tipos de ambiente'
        ordering = ['orden', 'codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class AmbienteQuerySet(models.QuerySet):
    def editables_por(self, usuario):
        if not getattr(usuario, 'is_authenticated', False):
            return self.none()
        if getattr(usuario, 'is_superuser', False):
            return self.all()
        perfil = getattr(usuario, 'perfilusuario', None)
        if perfil is None:
            return self.none()
        return self.filter(grupo=perfil.grupo)


class Ambiente(models.Model):
    codigo = models.CharField('código', max_length=60, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=180)
    alias = ArrayField(models.CharField(max_length=120), verbose_name='alias', default=list, blank=True)
    tipo_ambiente = models.ForeignKey(TipoAmbiente, verbose_name='tipo de ambiente', on_delete=models.PROTECT)
    unidad = models.ForeignKey(Unidad, verbose_name='unidad', null=True, blank=True, on_delete=models.SET_NULL)
    edificio = models.ForeignKey(Edificio, verbose_name='edificio', null=True, blank=True, on_delete=models.SET_NULL)
    sede = models.ForeignKey(Sede, verbose_name='sede', null=True, blank=True, on_delete=models.SET_NULL)
    piso = models.SmallIntegerField('piso', default=0)
    referencia = models.CharField('referencia', max_length=240, blank=True)
    encargado = models.CharField('encargado', max_length=180, blank=True)
    telefono = models.CharField('teléfono', max_length=40, blank=True)
    horario = models.CharField('horario', max_length=180, blank=True)
    servicios = ArrayField(models.CharField(max_length=120), verbose_name='servicios', default=list, blank=True)
    descripcion = models.TextField('descripción', blank=True)
    verificado_en = models.DateField('verificado', null=True, blank=True)
    publicado = models.BooleanField('publicado', default=False)
    geom = models.PointField('geometría', srid=4326)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    objects = AmbienteQuerySet.as_manager()

    class Meta:
        verbose_name = 'ambiente'
        verbose_name_plural = 'ambientes'
        ordering = ['codigo']
        permissions = [('publicar_ambiente', 'Puede publicar ambientes en el portal')]

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'

    def clean(self):
        super().clean()
        if self.edificio_id:
            edificio = self.edificio
            if self.geom is not None and edificio.geom is not None:
                with connection.cursor() as cursor:
                    cursor.execute(
                        'SELECT ST_Distance(ST_GeomFromText(%s, 4326)::geography, '
                        'ST_GeomFromText(%s, 4326)::geography)',
                        [
                            self.geom.wkt,
                            edificio.geom.wkt,
                        ],
                    )
                    distancia = round(cursor.fetchone()[0])
                if distancia > 10:
                    raise ValidationError(
                        f'La ubicación está a {distancia} m del edificio {edificio.codigo}; '
                        'el máximo es 10 m. Mueve el punto dentro o junto al edificio.'
                    )
            if self.piso is not None and (self.piso < 0 or self.piso >= self.edificio.pisos):
                raise ValidationError({
                    'piso': (
                        f'El edificio {self.edificio.codigo} tiene {self.edificio.pisos} piso(s): '
                        f'usa un valor entre 0 y {self.edificio.pisos - 1}.'
                    )
                })

    def puede_editar(self, usuario):
        if not getattr(usuario, 'is_authenticated', False):
            return False
        if getattr(usuario, 'is_superuser', False):
            return True
        perfil = getattr(usuario, 'perfilusuario', None)
        return perfil is not None and perfil.grupo_id == self.grupo_id

    def piso_texto(self):
        return 'Planta baja' if self.piso == 0 else f'Piso {self.piso}'


class PerfilUsuario(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name='usuario',
        on_delete=models.CASCADE,
        related_name='perfilusuario',
    )
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)

    class Meta:
        verbose_name = 'perfil de usuario'
        verbose_name_plural = 'perfiles de usuario'

    def __str__(self):
        return f'{self.usuario} · {self.grupo.codigo}'
