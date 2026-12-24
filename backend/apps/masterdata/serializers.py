from rest_framework import serializers
from .models import PharmaceuticalItem


class PharmaceuticalItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PharmaceuticalItem
        fields = [
            'id', 'item_code', 'description', 'unit', 'product_type',
            'annual_quantity', 'quarter_quantity', 'amc', 'is_active',
            'source_row', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'item_code', 'created_at', 'updated_at']


class PharmaceuticalItemReadSerializer(serializers.ModelSerializer):
    # Explicit names matching the spec terminology
    pharmaceutical_description = serializers.CharField(source='description', read_only=True)
    annual_qty = serializers.DecimalField(source='annual_quantity', max_digits=18, decimal_places=4, read_only=True)
    quarter_qty = serializers.DecimalField(source='quarter_quantity', max_digits=18, decimal_places=4, read_only=True)

    class Meta:
        model = PharmaceuticalItem
        fields = [
            'id', 'item_code', 'pharmaceutical_description', 'description', 'unit', 'product_type',
            'annual_qty', 'quarter_qty', 'annual_quantity', 'quarter_quantity', 'amc', 'is_active'
        ]
