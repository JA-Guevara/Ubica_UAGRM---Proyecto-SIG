from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db.models import Q


class Command(BaseCommand):
    help = 'Crea o actualiza el grupo de permisos Editores.'

    def handle(self, *args, **options):
        grupo, creado = Group.objects.get_or_create(name='Editores')
        permisos_geodatos = Permission.objects.filter(
            content_type__app_label='geodatos',
        ).filter(
            Q(codename__startswith='view_')
            | Q(codename__in=('change_ambiente', 'publicar_ambiente'))
            | Q(
                content_type__model__in=('puntointeres', 'area', 'via', 'foto'),
                codename__regex=r'^(add|change|delete)_',
            )
        )
        permisos_capas = Permission.objects.filter(
            content_type__app_label='capas',
        ).filter(
            Q(codename__in=('view_capa', 'view_entidad', 'view_historialcambio'))
            | Q(
                content_type__model='entidad',
                codename__regex=r'^(add|change|delete)_',
            )
        )
        grupo.permissions.set(permisos_geodatos | permisos_capas)
        estado = 'creado' if creado else 'actualizado'
        mensaje = f'Grupo «Editores» {estado}.'
        self.stdout.write(self.style.SUCCESS(mensaje))
        return mensaje
