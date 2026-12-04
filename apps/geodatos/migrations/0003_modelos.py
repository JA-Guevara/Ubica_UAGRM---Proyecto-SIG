# Generated migration for O0.1; generated manually because GDAL/GEOS are unavailable.
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.contrib.postgres.fields import ArrayField
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('geodatos', '0002_extensiones'),
    ]

    operations = [
        migrations.CreateModel(
            name='Grupo',
            fields=[
                ('id', models.SmallIntegerField(primary_key=True, serialize=False)),
                ('codigo', models.CharField(max_length=20, unique=True, validators=[django.core.validators.RegexValidator(regex='^[A-Z0-9-]+$', message='Solo admite letras mayúsculas, números y guiones.')], verbose_name='código')),
                ('tema', models.CharField(max_length=160, verbose_name='tema')),
                ('contacto', models.CharField(blank=True, max_length=180, verbose_name='contacto')),
            ],
            options={'verbose_name': 'grupo de trabajo', 'verbose_name_plural': 'grupos de trabajo', 'ordering': ['id']},
        ),
        migrations.CreateModel(
            name='Sede',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(max_length=40, unique=True, validators=[django.core.validators.RegexValidator(regex='^[A-Z0-9-]+$', message='Solo admite letras mayúsculas, números y guiones.')], verbose_name='código')),
                ('nombre', models.CharField(max_length=180, verbose_name='nombre')),
                ('tipo', models.CharField(choices=[('campus', 'Campus'), ('sede_provincial', 'Sede provincial'), ('instalacion_externa', 'Instalación externa')], max_length=30, verbose_name='tipo')),
                ('municipio', models.CharField(default='Santa Cruz de la Sierra', max_length=120, verbose_name='municipio')),
                ('direccion', models.CharField(blank=True, max_length=240, verbose_name='dirección')),
                ('geom', gis_models.MultiPolygonField(blank=True, null=True, srid=4326, verbose_name='geometría')),
                ('area_m2', models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True, verbose_name='área m²')),
            ],
            options={'verbose_name': 'sede', 'verbose_name_plural': 'sedes', 'ordering': ['codigo']},
        ),
        migrations.CreateModel(
            name='TipoAmbiente',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(max_length=40, unique=True, validators=[django.core.validators.RegexValidator(regex='^[A-Z0-9-]+$', message='Solo admite letras mayúsculas, números y guiones.')], verbose_name='código')),
                ('nombre', models.CharField(max_length=120, verbose_name='nombre')),
                ('categoria', models.CharField(max_length=40, verbose_name='categoría')),
                ('color', models.CharField(max_length=7, verbose_name='color')),
                ('icono', models.CharField(blank=True, max_length=40, verbose_name='icono')),
                ('orden', models.PositiveSmallIntegerField(default=0, verbose_name='orden')),
                ('descripcion', models.TextField(blank=True, verbose_name='descripción')),
            ],
            options={'verbose_name': 'tipo de ambiente', 'verbose_name_plural': 'tipos de ambiente', 'ordering': ['orden', 'codigo']},
        ),
        migrations.CreateModel(
            name='Unidad',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(max_length=60, unique=True, validators=[django.core.validators.RegexValidator(regex='^[A-Z0-9-]+$', message='Solo admite letras mayúsculas, números y guiones.')], verbose_name='código')),
                ('nombre', models.CharField(max_length=180, verbose_name='nombre')),
                ('sigla', models.CharField(blank=True, max_length=40, verbose_name='sigla')),
                ('alias', ArrayField(base_field=models.CharField(max_length=120), blank=True, default=list, size=None, verbose_name='alias')),
                ('tipo', models.CharField(choices=[('autoridad', 'Autoridad'), ('direccion', 'Dirección'), ('departamento', 'Departamento'), ('organo_especial', 'Órgano especial'), ('gremio', 'Gremio'), ('postgrado', 'Postgrado'), ('facultad', 'Facultad'), ('carrera', 'Carrera'), ('instituto', 'Instituto'), ('centro', 'Centro')], max_length=30, verbose_name='tipo')),
                ('responsable', models.CharField(blank=True, max_length=180, verbose_name='responsable')),
                ('cargo_responsable', models.CharField(blank=True, max_length=180, verbose_name='cargo del responsable')),
                ('descripcion', models.TextField(blank=True, verbose_name='descripción')),
                ('servicios', ArrayField(base_field=models.CharField(max_length=120), blank=True, default=list, size=None, verbose_name='servicios')),
                ('correo', models.EmailField(blank=True, max_length=254, verbose_name='correo')),
                ('web', models.URLField(blank=True, verbose_name='sitio web')),
                ('grupo', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='geodatos.grupo', verbose_name='grupo')),
                ('padre', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='geodatos.unidad', verbose_name='unidad padre')),
            ],
            options={'verbose_name': 'unidad', 'verbose_name_plural': 'unidades', 'ordering': ['codigo']},
        ),
        migrations.CreateModel(
            name='Edificio',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(max_length=40, unique=True, validators=[django.core.validators.RegexValidator(regex='^[A-Z0-9-]+$', message='Solo admite letras mayúsculas, números y guiones.')], verbose_name='código')),
                ('nombre', models.CharField(max_length=180, verbose_name='nombre')),
                ('alias', ArrayField(base_field=models.CharField(max_length=120), blank=True, default=list, size=None, verbose_name='alias')),
                ('uso', models.CharField(choices=[('academico', 'Académico'), ('administrativo', 'Administrativo'), ('servicios', 'Servicios'), ('deportivo', 'Deportivo'), ('mixto', 'Mixto')], max_length=20, verbose_name='uso')),
                ('pisos', models.PositiveSmallIntegerField(default=1, validators=[django.core.validators.MinValueValidator(1)], verbose_name='pisos')),
                ('ascensor', models.BooleanField(default=False, verbose_name='ascensor')),
                ('descripcion', models.TextField(blank=True, verbose_name='descripción')),
                ('geom', gis_models.MultiPolygonField(blank=True, null=True, srid=4326, verbose_name='geometría')),
                ('centro', gis_models.PointField(blank=True, null=True, srid=4326, verbose_name='centro')),
                ('area_m2', models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True, verbose_name='área m²')),
                ('verificado_en', models.DateField(blank=True, null=True, verbose_name='verificado')),
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='creado')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='actualizado')),
                ('grupo', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='geodatos.grupo', verbose_name='grupo')),
                ('sede', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='geodatos.sede', verbose_name='sede')),
            ],
            options={'verbose_name': 'edificio', 'verbose_name_plural': 'edificios', 'ordering': ['codigo']},
        ),
        migrations.CreateModel(
            name='Ambiente',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('codigo', models.CharField(max_length=60, unique=True, validators=[django.core.validators.RegexValidator(regex='^[A-Z0-9-]+$', message='Solo admite letras mayúsculas, números y guiones.')], verbose_name='código')),
                ('nombre', models.CharField(max_length=180, verbose_name='nombre')),
                ('alias', ArrayField(base_field=models.CharField(max_length=120), blank=True, default=list, size=None, verbose_name='alias')),
                ('piso', models.SmallIntegerField(default=0, verbose_name='piso')),
                ('referencia', models.CharField(blank=True, max_length=240, verbose_name='referencia')),
                ('encargado', models.CharField(blank=True, max_length=180, verbose_name='encargado')),
                ('telefono', models.CharField(blank=True, max_length=40, verbose_name='teléfono')),
                ('horario', models.CharField(blank=True, max_length=180, verbose_name='horario')),
                ('servicios', ArrayField(base_field=models.CharField(max_length=120), blank=True, default=list, size=None, verbose_name='servicios')),
                ('descripcion', models.TextField(blank=True, verbose_name='descripción')),
                ('verificado_en', models.DateField(blank=True, null=True, verbose_name='verificado')),
                ('publicado', models.BooleanField(default=False, verbose_name='publicado')),
                ('geom', gis_models.PointField(srid=4326, verbose_name='geometría')),
                ('creado_en', models.DateTimeField(auto_now_add=True, verbose_name='creado')),
                ('actualizado_en', models.DateTimeField(auto_now=True, verbose_name='actualizado')),
                ('edificio', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='geodatos.edificio', verbose_name='edificio')),
                ('grupo', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='geodatos.grupo', verbose_name='grupo')),
                ('sede', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='geodatos.sede', verbose_name='sede')),
                ('tipo_ambiente', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='geodatos.tipoambiente', verbose_name='tipo de ambiente')),
                ('unidad', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to='geodatos.unidad', verbose_name='unidad')),
            ],
            options={'verbose_name': 'ambiente', 'verbose_name_plural': 'ambientes', 'ordering': ['codigo'], 'permissions': [('publicar_ambiente', 'Puede publicar ambientes en el portal')]},
        ),
        migrations.CreateModel(
            name='PerfilUsuario',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('grupo', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='geodatos.grupo', verbose_name='grupo')),
                ('usuario', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='perfilusuario', to=settings.AUTH_USER_MODEL, verbose_name='usuario')),
            ],
            options={'verbose_name': 'perfil de usuario', 'verbose_name_plural': 'perfiles de usuario'},
        ),
    ]
