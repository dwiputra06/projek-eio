from django.contrib import admin

from .models import Material


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):

    list_display = (
        'title',
        'file_type',
        'created_at',
    )