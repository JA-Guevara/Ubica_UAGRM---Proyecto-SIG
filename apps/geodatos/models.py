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

    def save(self, *args, **kwargs):
        from .services import area_m2

        self.area_m2 = area_m2(self.geom)
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'area_m2'}
        super().save(*args, **kwargs)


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

    def save(self, *args, **kwargs):
        from .services import area_m2, centro

        self.area_m2 = area_m2(self.geom)
        self.centro = centro(self.geom)
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'area_m2', 'centro'}
        super().save(*args, **kwargs)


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


def _puede_editar_objeto(obj, usuario):
    if not getattr(usuario, 'is_authenticated', False):
        return False
    if getattr(usuario, 'is_superuser', False):
        return True
    perfil = getattr(usuario, 'perfilusuario', None)
    return perfil is not None and perfil.grupo_id == obj.grupo_id


class GrupoEditableQuerySet(models.QuerySet):
    def editables_por(self, usuario):
        if not getattr(usuario, 'is_authenticated', False):
            return self.none()
        if getattr(usuario, 'is_superuser', False):
            return self.all()
        perfil = getattr(usuario, 'perfilusuario', None)
        if perfil is None:
            return self.none()
        return self.filter(grupo=perfil.grupo)


class AmbienteQuerySet(GrupoEditableQuerySet):
    pass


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
        from .services import validar_punto_edificio

        if self.edificio_id:
            validar_punto_edificio(self.geom, self.edificio, self.piso)

    def puede_editar(self, usuario):
        return _puede_editar_objeto(self, usuario)

    def piso_texto(self):
        return 'Planta baja' if self.piso == 0 else f'Piso {self.piso}'

    def save(self, *args, **kwargs):
        if self.edificio_id and not self.sede_id:
            self.sede = self.edificio.sede
            if kwargs.get('update_fields') is not None:
                kwargs['update_fields'] = set(kwargs['update_fields']) | {'sede'}
        super().save(*args, **kwargs)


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


class TipoPunto(models.Model):
    codigo = models.CharField('código', max_length=40, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=120)
    categoria = models.CharField('categoría', max_length=40)
    color = models.CharField('color', max_length=7)
    icono = models.CharField('icono', max_length=40, blank=True)
    orden = models.PositiveSmallIntegerField('orden', default=0)
    descripcion = models.TextField('descripción', blank=True)

    class Meta:
        verbose_name = 'tipo de punto'
        verbose_name_plural = 'tipos de punto'
        ordering = ['orden', 'codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class TipoArea(models.Model):
    codigo = models.CharField('código', max_length=40, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=120)
    categoria = models.CharField('categoría', max_length=40)
    color = models.CharField('color', max_length=7)
    icono = models.CharField('icono', max_length=40, blank=True)
    orden = models.PositiveSmallIntegerField('orden', default=0)
    descripcion = models.TextField('descripción', blank=True)

    class Meta:
        verbose_name = 'tipo de área'
        verbose_name_plural = 'tipos de área'
        ordering = ['orden', 'codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class TipoVia(models.Model):
    codigo = models.CharField('código', max_length=40, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=120)
    categoria = models.CharField('categoría', max_length=40)
    color = models.CharField('color', max_length=7)
    icono = models.CharField('icono', max_length=40, blank=True)
    orden = models.PositiveSmallIntegerField('orden', default=0)
    descripcion = models.TextField('descripción', blank=True)

    class Meta:
        verbose_name = 'tipo de vía'
        verbose_name_plural = 'tipos de vía'
        ordering = ['orden', 'codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'


class PuntoInteres(models.Model):
    AGENTE_CHOICES = [
        ('PQS', 'Polvo químico seco (PQS)'),
        ('CO2', 'Dióxido de carbono (CO2)'),
        ('AGUA', 'Agua'),
        ('ESPUMA', 'Espuma'),
        ('K', 'Clase K'),
    ]

    codigo = models.CharField('código', max_length=60, unique=True, validators=[CODIGO_VALIDATOR])
    tipo_punto = models.ForeignKey(TipoPunto, verbose_name='tipo de punto', on_delete=models.PROTECT)
    nombre = models.CharField('nombre', max_length=180, blank=True)
    edificio = models.ForeignKey(Edificio, verbose_name='edificio', null=True, blank=True, on_delete=models.SET_NULL)
    sede = models.ForeignKey(Sede, verbose_name='sede', null=True, blank=True, on_delete=models.SET_NULL)
    piso = models.SmallIntegerField('piso', default=0)
    accesible = models.BooleanField('accesible', default=False)
    nota = models.TextField('nota', blank=True)
    extintor_agente = models.CharField('agente extintor', max_length=20, choices=AGENTE_CHOICES, blank=True)
    extintor_kg = models.DecimalField('capacidad (kg)', max_digits=5, decimal_places=2, null=True, blank=True)
    extintor_vence = models.DateField('vencimiento extintor', null=True, blank=True)
    verificado_en = models.DateField('verificado', null=True, blank=True)
    publicado = models.BooleanField('publicado', default=True)
    geom = models.PointField('geometría', srid=4326)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    objects = GrupoEditableQuerySet.as_manager()

    class Meta:
        verbose_name = 'punto de interés'
        verbose_name_plural = 'puntos de interés'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre or self.tipo_punto.nombre}'

    def clean(self):
        super().clean()
        from .services import validar_punto_edificio

        if self.edificio_id:
            validar_punto_edificio(self.geom, self.edificio, self.piso)

    def puede_editar(self, usuario):
        return _puede_editar_objeto(self, usuario)

    def save(self, *args, **kwargs):
        from .services import sede_por_ubicacion

        if self.edificio_id and not self.sede_id:
            self.sede = self.edificio.sede
        elif not self.sede_id and self.geom is not None:
            self.sede = sede_por_ubicacion(self.geom)
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'sede'}
        super().save(*args, **kwargs)


class Area(models.Model):
    MATERIAL_CHOICES = [
        ('cesped_natural', 'Césped natural'),
        ('cesped_sintetico', 'Césped sintético'),
        ('cemento', 'Cemento'),
        ('tierra', 'Tierra'),
        ('pavimento', 'Pavimento'),
        ('ripio', 'Ripio'),
    ]
    ACCESO_CHOICES = [
        ('publico', 'Público'),
        ('restringido', 'Restringido'),
    ]

    codigo = models.CharField('código', max_length=60, unique=True, validators=[CODIGO_VALIDATOR])
    tipo_area = models.ForeignKey(TipoArea, verbose_name='tipo de área', on_delete=models.PROTECT)
    nombre = models.CharField('nombre', max_length=180, blank=True)
    sede = models.ForeignKey(Sede, verbose_name='sede', null=True, blank=True, on_delete=models.SET_NULL)
    unidad = models.ForeignKey(Unidad, verbose_name='unidad', null=True, blank=True, on_delete=models.SET_NULL)
    material = models.CharField('material', max_length=30, choices=MATERIAL_CHOICES, blank=True)
    capacidad = models.PositiveSmallIntegerField('capacidad', null=True, blank=True)
    acceso = models.CharField('acceso', max_length=20, choices=ACCESO_CHOICES, default='publico')
    nota = models.TextField('nota', blank=True)
    verificado_en = models.DateField('verificado', null=True, blank=True)
    publicado = models.BooleanField('publicado', default=True)
    geom = models.MultiPolygonField('geometría', srid=4326)
    area_m2 = models.DecimalField('área m²', max_digits=12, decimal_places=2, null=True, blank=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    objects = GrupoEditableQuerySet.as_manager()

    class Meta:
        verbose_name = 'área'
        verbose_name_plural = 'áreas'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre or self.tipo_area.nombre}'

    def clean(self):
        super().clean()
        if self.geom is not None and not self.geom.valid:
            raise ValidationError({'geom': 'El polígono del área no es válido geométricamente.'})

    def puede_editar(self, usuario):
        return _puede_editar_objeto(self, usuario)

    def save(self, *args, **kwargs):
        from .services import area_m2, sede_por_ubicacion

        self.area_m2 = area_m2(self.geom)
        if not self.sede_id and self.geom is not None:
            self.sede = sede_por_ubicacion(self.geom)
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'area_m2', 'sede'}
        super().save(*args, **kwargs)


class Via(models.Model):
    SUPERFICIE_CHOICES = [
        ('asfalto', 'Asfalto'),
        ('cemento', 'Cemento'),
        ('adoquin', 'Adoquín'),
        ('tierra', 'Tierra'),
        ('ripio', 'Ripio'),
    ]

    codigo = models.CharField('código', max_length=60, unique=True, validators=[CODIGO_VALIDATOR])
    tipo_via = models.ForeignKey(TipoVia, verbose_name='tipo de vía', on_delete=models.PROTECT)
    nombre = models.CharField('nombre', max_length=180, blank=True)
    sede = models.ForeignKey(Sede, verbose_name='sede', null=True, blank=True, on_delete=models.SET_NULL)
    superficie = models.CharField('superficie', max_length=30, choices=SUPERFICIE_CHOICES, blank=True)
    techado = models.BooleanField('techado', default=False)
    accesible = models.BooleanField('accesible', default=True)
    verificado_en = models.DateField('verificado', null=True, blank=True)
    publicado = models.BooleanField('publicado', default=True)
    geom = models.LineStringField('geometría', srid=4326)
    longitud_m = models.DecimalField('longitud m', max_digits=12, decimal_places=2, null=True, blank=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    objects = GrupoEditableQuerySet.as_manager()

    class Meta:
        verbose_name = 'vía'
        verbose_name_plural = 'vías'
        ordering = ['codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre or self.tipo_via.nombre}'

    def clean(self):
        super().clean()
        if self.geom is not None and not self.geom.valid:
            raise ValidationError({'geom': 'La geometría de la vía no es válida.'})

    def puede_editar(self, usuario):
        return _puede_editar_objeto(self, usuario)

    def save(self, *args, **kwargs):
        from .services import longitud_m, sede_por_ubicacion

        self.longitud_m = longitud_m(self.geom)
        if not self.sede_id and self.geom is not None:
            self.sede = sede_por_ubicacion(self.geom)
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = set(kwargs['update_fields']) | {'longitud_m', 'sede'}
        super().save(*args, **kwargs)


class Foto(models.Model):
    TIPO_CHOICES = [
        ('fachada', 'Fachada'),
        ('puerta', 'Puerta'),
        ('interior', 'Interior'),
        ('referencia', 'Referencia'),
    ]

    edificio = models.ForeignKey(Edificio, verbose_name='edificio', null=True, blank=True, on_delete=models.CASCADE)
    ambiente = models.ForeignKey(Ambiente, verbose_name='ambiente', null=True, blank=True, on_delete=models.CASCADE)
    punto_interes = models.ForeignKey(PuntoInteres, verbose_name='punto de interés', null=True, blank=True, on_delete=models.CASCADE)
    area = models.ForeignKey(Area, verbose_name='área', null=True, blank=True, on_delete=models.CASCADE)
    ruta = models.CharField('ruta', max_length=240, unique=True)
    tipo = models.CharField('tipo', max_length=20, choices=TIPO_CHOICES, default='fachada')
    principal = models.BooleanField('principal', default=False)
    descripcion = models.TextField('descripción', blank=True)
    tomada_en = models.DateField('tomada el', null=True, blank=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', on_delete=models.PROTECT)
    creado_en = models.DateTimeField('creado', auto_now_add=True)

    class Meta:
        verbose_name = 'foto'
        verbose_name_plural = 'fotos'
        ordering = ['-principal', 'id']

    def clean(self):
        super().clean()
        duenos = [bool(self.edificio_id), bool(self.ambiente_id), bool(self.punto_interes_id), bool(self.area_id)]
        if sum(duenos) != 1:
            raise ValidationError('Una foto debe pertenecer exactamente a un edificio, ambiente, punto o área.')

    def __str__(self):
        return self.ruta
