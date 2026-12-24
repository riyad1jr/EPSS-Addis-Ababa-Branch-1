from django.contrib import admin
from .models import PharmaceuticalItem


@admin.register(PharmaceuticalItem)
class PharmaceuticalItemAdmin(admin.ModelAdmin):
    list_display = ('item_code', 'description', 'product_type', 'annual_quantity', 'quarter_quantity', 'amc', 'is_active')
    search_fields = ('item_code', 'description')
    list_filter = ('product_type', 'is_active')
