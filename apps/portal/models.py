from django.db import models


class ConfiguracionPortal(models.Model):
    """Configuración administrable del Portal Público (qué mostrar en /)."""

    clave = models.CharField(max_length=32, unique=True, default='principal')
    titulo_portal = models.CharField('título del portal', max_length=120, default='¿Qué oficina buscas?')
    subtitulo_portal = models.CharField(
        'subtítulo del portal',
        max_length=240,
        default='Oficinas del Vicerrectorado en los predios de la UAGRM.',
    )
    mapa_base_inicial = models.CharField(
        'mapa base inicial',
        max_length=16,
        choices=[('calles', 'Mapa (Calles)'), ('satelite', 'Satélite')],
        default='calles',
    )
    mostrar_campus_uagrm = models.BooleanField('mostrar perímetro Campus UAGRM', default=True)
    mostrar_edificios = models.BooleanField('mostrar capa Edificios', default=True)
    mostrar_filtros_sede = models.BooleanField('mostrar filtros por sede', default=True)
    mostrar_filtros_selects = models.BooleanField('mostrar filtros por unidad y edificio', default=True)
    mostrar_coordenadas = models.BooleanField('mostrar coordenadas del cursor (WGS84)', default=True)
    mostrar_leyenda = models.BooleanField('mostrar leyenda en el mapa', default=True)
    actualizado_en = models.DateTimeField('actualizado', auto_now=True)

    class Meta:
        verbose_name = 'configuración del portal'
        verbose_name_plural = 'configuración del portal'

    def __str__(self):
        return f'Portal ({self.titulo_portal})'

    @classmethod
    def obtener(cls):
        """Obtiene o inicializa la configuración principal sin fallar si la tabla aún no existe."""
        try:
            obj, _ = cls.objects.get_or_create(clave='principal')
            return obj
        except Exception:
            return cls(clave='principal')
