from datetime import date

from django.conf import settings
from django.contrib.gis.db import models
from django.core.exceptions import ValidationError

from apps.geodatos.models import CODIGO_VALIDATOR, Grupo
from apps.geodatos.services import area_m2, centro, longitud_m


TIPOS_DATO_VALIDOS = {'texto', 'entero', 'decimal', 'booleano', 'fecha'}

FAMILIAS_GEOM = {
    'Point': {'Point', 'MultiPoint'},
    'LineString': {'LineString', 'MultiLineString'},
    'Polygon': {'Polygon', 'MultiPolygon'},
}


def validar_esquema_campos(campos):
    """Valida la estructura de esquema de atributos de una Capa."""
    if not isinstance(campos, list):
        raise ValidationError('Los campos de la capa deben ser una lista.')
    vistos = set()
    normalizados = []
    for item in campos:
        if not isinstance(item, dict):
            raise ValidationError('Cada campo debe ser un objeto con nombre y tipo.')
        nombre = str(item.get('nombre', '')).strip()
        if not nombre or not nombre.replace('_', '').isalnum():
            raise ValidationError(f'Nombre de campo inválido: «{nombre}». Usa letras, números o guion bajo.')
        if nombre in vistos:
            raise ValidationError(f'Campo duplicado: «{nombre}».')
        vistos.add(nombre)
        tipo = str(item.get('tipo', 'texto')).strip().lower()
        if tipo not in TIPOS_DATO_VALIDOS:
            raise ValidationError(f'Tipo de dato inválido en «{nombre}»: {tipo}.')
        dominio = item.get('dominio') or []
        if not isinstance(dominio, list):
            raise ValidationError(f'El dominio de «{nombre}» debe ser una lista.')
        normalizados.append({
            'nombre': nombre,
            'etiqueta': str(item.get('etiqueta') or nombre).strip(),
            'tipo': tipo,
            'obligatorio': bool(item.get('obligatorio', False)),
            'dominio': [str(v).strip() for v in dominio if str(v).strip()],
        })
    return normalizados


def validar_y_convertir_atributos(campos, atributos):
    """Valida y convierte atributos según tipo y dominio definido en la capa (RF-09 / RNF-08)."""
    if atributos is None:
        atributos = {}
    if not isinstance(atributos, dict):
        raise ValidationError({'atributos': 'Los atributos deben enviarse como diccionario.'})

    resultado = dict(atributos)
    errores = {}
    for definicion in campos or []:
        nombre = definicion['nombre']
        tipo = definicion.get('tipo', 'texto')
        obligatorio = definicion.get('obligatorio', False)
        dominio = definicion.get('dominio') or []
        valor = resultado.get(nombre)

        if valor in (None, ''):
            if obligatorio:
                errores[nombre] = f'El campo «{definicion.get("etiqueta", nombre)}» es obligatorio.'
            else:
                resultado[nombre] = None if valor == '' and tipo != 'texto' else valor
            continue

        try:
            if tipo == 'entero':
                valor = int(valor)
            elif tipo == 'decimal':
                valor = float(valor)
            elif tipo == 'booleano':
                if isinstance(valor, bool):
                    pass
                elif str(valor).strip().lower() in ('true', '1', 'si', 'sí', 's'):
                    valor = True
                elif str(valor).strip().lower() in ('false', '0', 'no', 'n'):
                    valor = False
                else:
                    raise ValueError('Booleano inválido')
            elif tipo == 'fecha':
                if isinstance(valor, date):
                    valor = valor.isoformat()
                else:
                    valor = date.fromisoformat(str(valor).strip()[:10]).isoformat()
            else:
                valor = str(valor)
        except (TypeError, ValueError):
            errores[nombre] = f'Valor inválido para «{nombre}» (se esperaba {tipo}).'
            continue

        if dominio and str(valor) not in [str(item) for item in dominio]:
            errores[nombre] = f'El valor «{valor}» no pertenece al dominio permitido ({", ".join(dominio)}).'
            continue

        resultado[nombre] = valor

    if errores:
        raise ValidationError(errores)
    return resultado


class Capa(models.Model):
    GEOMETRIA_CHOICES = [
        ('Point', 'Punto'),
        ('LineString', 'Línea'),
        ('Polygon', 'Polígono'),
    ]

    codigo = models.CharField('código', max_length=60, unique=True, validators=[CODIGO_VALIDATOR])
    nombre = models.CharField('nombre', max_length=180)
    descripcion = models.TextField('descripción', blank=True)
    tipo_geometria = models.CharField('tipo de geometría', max_length=20, choices=GEOMETRIA_CHOICES)
    campos = models.JSONField('esquema de campos', default=list, blank=True)
    simbologia = models.JSONField('simbología', default=dict, blank=True)
    orden = models.PositiveIntegerField('orden', default=100)
    visible = models.BooleanField('visible', default=True)
    publicada = models.BooleanField('publicada', default=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', null=True, blank=True, on_delete=models.SET_NULL)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='creado por',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    class Meta:
        verbose_name = 'capa vectorial'
        verbose_name_plural = 'capas vectoriales'
        ordering = ['orden', 'codigo']

    def __str__(self):
        return f'{self.codigo} · {self.nombre}'

    def clean(self):
        super().clean()
        self.campos = validar_esquema_campos(self.campos or [])
        if not isinstance(self.simbologia, dict):
            self.simbologia = {}
        self.simbologia.setdefault('modo', 'unico')
        self.simbologia.setdefault('color', '#1F6FEB')
        self.simbologia.setdefault('colores', {})
        self.simbologia.setdefault('campo', '')
        self.simbologia.setdefault('campo_etiqueta', '')


class Entidad(models.Model):
    capa = models.ForeignKey(Capa, verbose_name='capa', related_name='entidades', on_delete=models.CASCADE)
    geom = models.GeometryField('geometría', srid=4326)
    atributos = models.JSONField('atributos', default=dict, blank=True)
    area_m2 = models.DecimalField('área m²', max_digits=14, decimal_places=2, null=True, blank=True)
    longitud_m = models.DecimalField('longitud m', max_digits=14, decimal_places=2, null=True, blank=True)
    lat = models.FloatField('latitud', null=True, blank=True)
    lon = models.FloatField('longitud', null=True, blank=True)
    grupo = models.ForeignKey(Grupo, verbose_name='grupo', null=True, blank=True, on_delete=models.SET_NULL)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='creado por',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    creado_en = models.DateTimeField('creado', auto_now_add=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    class Meta:
        verbose_name = 'entidad'
        verbose_name_plural = 'entidades'
        ordering = ['id']

    def __str__(self):
        return f'{self.capa.codigo} #{self.pk}'

    def clean(self):
        super().clean()
        if self.geom is None:
            raise ValidationError({'geom': 'La geometría es obligatoria.'})
        if not self.geom.valid:
            raise ValidationError({'geom': 'La geometría no es válida en WGS84.'})
        esperado = self.capa.tipo_geometria
        if self.geom.geom_type not in FAMILIAS_GEOM.get(esperado, {esperado}):
            raise ValidationError({
                'geom': f'La capa «{self.capa.nombre}» solo admite geometrías de tipo {esperado}.'
            })
        self.atributos = validar_y_convertir_atributos(self.capa.campos, self.atributos)

    def save(self, *args, **kwargs):
        if self.geom is not None:
            gtype = self.geom.geom_type
            if gtype in ('Polygon', 'MultiPolygon'):
                self.area_m2 = area_m2(self.geom)
                self.longitud_m = None
                pt = centro(self.geom)
                self.lon = round(float(pt.x), 6) if pt else None
                self.lat = round(float(pt.y), 6) if pt else None
            elif gtype in ('LineString', 'MultiLineString'):
                self.longitud_m = longitud_m(self.geom)
                self.area_m2 = None
                pt = centro(self.geom)
                self.lon = round(float(pt.x), 6) if pt else None
                self.lat = round(float(pt.y), 6) if pt else None
            else:
                self.area_m2 = None
                self.longitud_m = None
                pt = self.geom if gtype == 'Point' else self.geom.centroid
                self.lon = round(float(pt.x), 6)
                self.lat = round(float(pt.y), 6)
        super().save(*args, **kwargs)


class HistorialCambio(models.Model):
    ACCION_CHOICES = [
        ('crear', 'Crear'),
        ('editar', 'Editar'),
        ('eliminar', 'Eliminar'),
        ('publicar', 'Publicar / retirar'),
        ('importar', 'Importar'),
        ('anexar', 'Adicionar a capa'),
    ]

    capa_codigo = models.CharField('capa', max_length=80, db_index=True)
    entidad_ref = models.CharField('entidad', max_length=80, db_index=True)
    accion = models.CharField('acción', max_length=20, choices=ACCION_CHOICES)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='usuario',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    usuario_nombre = models.CharField('nombre de usuario', max_length=150, blank=True)
    fecha = models.DateTimeField('fecha', auto_now_add=True)
    valores_anteriores = models.JSONField('valores anteriores', default=dict, blank=True)
    valores_nuevos = models.JSONField('valores nuevos', default=dict, blank=True)

    class Meta:
        verbose_name = 'historial de cambio'
        verbose_name_plural = 'historial de cambios'
        ordering = ['-fecha', '-id']

    def __str__(self):
        return f'{self.capa_codigo} · {self.entidad_ref} ({self.accion})'
