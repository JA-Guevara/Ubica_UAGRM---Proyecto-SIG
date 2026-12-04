from django.contrib import admin

from .models import Office


@admin.register(Office)
class OfficeAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'is_published', 'updated_at')
    list_filter = ('is_published', 'category')
    list_editable = ('is_published',)
    search_fields = ('name', 'category', 'address')
    ordering = ('name',)
