from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Office(models.Model):
    name = models.CharField('nombre de la oficina', max_length=140)
    category = models.CharField('área o unidad', max_length=100, blank=True)
    description = models.TextField('descripción', blank=True)
    address = models.CharField('dirección o referencia', max_length=240, blank=True)
    latitude = models.DecimalField(
        'latitud',
        max_digits=9,
        decimal_places=6,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        'longitud',
        max_digits=9,
        decimal_places=6,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    is_published = models.BooleanField('publicada en el mapa', default=False)
    created_at = models.DateTimeField('creada', auto_now_add=True)
    updated_at = models.DateTimeField('actualizada', auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'oficina'
        verbose_name_plural = 'oficinas'

    def __str__(self):
        return self.name
