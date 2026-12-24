from django.db import models


class PharmaceuticalItem(models.Model):
    # Stable unique identifier (assigned on import; preserved across updates)
    item_code = models.CharField(max_length=30, unique=True)
    description = models.CharField(max_length=500)
    unit = models.CharField(max_length=100, blank=True)
    product_type = models.CharField(max_length=100, blank=True)
    annual_quantity = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    quarter_quantity = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    amc = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    source_row = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['description']
        indexes = [
            models.Index(fields=['description']),
            models.Index(fields=['product_type']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return f"{self.item_code} - {self.description}"
