from rest_framework import serializers
from django.utils import timezone
from apps.masterdata.serializers import PharmaceuticalItemReadSerializer
from .models import RefillTransaction, ReviewRecord


class ReviewRecordSerializer(serializers.ModelSerializer):
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.full_name', read_only=True)

    class Meta:
        model = ReviewRecord
        fields = [
            'id', 'transaction', 'decision', 'remark',
            'reviewed_by', 'reviewed_by_username', 'reviewed_by_name',
            'reviewed_at', 'previous_status'
        ]
        read_only_fields = ['id', 'reviewed_by', 'reviewed_at', 'previous_status', 'transaction']


class RefillTransactionSerializer(serializers.ModelSerializer):
    item = PharmaceuticalItemReadSerializer(source='pharmaceutical_item', read_only=True)
    pharmaceutical_item_id = serializers.IntegerField(write_only=True)
    submitted_by_username = serializers.CharField(source='submitted_by.username', read_only=True)
    submitted_by_name = serializers.CharField(source='submitted_by.full_name', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True, default=None)
    reviewed_by_name = serializers.CharField(source='reviewed_by.full_name', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    recommendation_display = serializers.CharField(source='get_recommendation_display', read_only=True)
    review_records = ReviewRecordSerializer(many=True, read_only=True)
    confirm_duplicate = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = RefillTransaction
        fields = [
            'id', 'transaction_id', 'pharmaceutical_item_id', 'item',
            'soh', 'expiry_date', 'refill_quantity', 'refill_date',
            'recommendation', 'recommendation_display', 'recommendation_note',
            'status', 'status_display',
            'submitted_by', 'submitted_by_username', 'submitted_by_name', 'submitted_at',
            'reviewed_by', 'reviewed_by_username', 'reviewed_by_name', 'reviewed_at',
            'decision_remark', 'review_records',
            'confirm_duplicate', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'transaction_id', 'status', 'submitted_by', 'submitted_at',
            'reviewed_by', 'reviewed_at', 'decision_remark', 'created_at', 'updated_at'
        ]

    def validate_pharmaceutical_item_id(self, value):
        from apps.masterdata.models import PharmaceuticalItem
        if not PharmaceuticalItem.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError('Select a valid active pharmaceutical item from the master catalogue.')
        return value

    def validate(self, attrs):
        # Prevent future refill date? allow but not necessary; keep permissive.
        if attrs.get('refill_quantity') is not None and attrs['refill_quantity'] <= 0:
            raise serializers.ValidationError({'refill_quantity': 'Refill quantity must be greater than zero.'})
        if attrs.get('soh') is not None and attrs['soh'] < 0:
            raise serializers.ValidationError({'soh': 'SOH cannot be negative.'})
        return attrs

    def create(self, validated_data):
        from apps.masterdata.models import PharmaceuticalItem
        validated_data.pop('confirm_duplicate', None)
        item_id = validated_data.pop('pharmaceutical_item_id')
        validated_data['pharmaceutical_item'] = PharmaceuticalItem.objects.get(id=item_id)
        request = self.context['request']
        validated_data['submitted_by'] = request.user
        validated_data['status'] = RefillTransaction.Status.PENDING
        validated_data['submitted_at'] = timezone.now()
        return super().create(validated_data)


class RefillTransactionListSerializer(serializers.ModelSerializer):
    """Compact serializer for register/list views."""
    item_description = serializers.CharField(source='pharmaceutical_item.description', read_only=True)
    item_code = serializers.CharField(source='pharmaceutical_item.item_code', read_only=True)
    unit = serializers.CharField(source='pharmaceutical_item.unit', read_only=True)
    product_type = serializers.CharField(source='pharmaceutical_item.product_type', read_only=True)
    annual_quantity = serializers.DecimalField(source='pharmaceutical_item.annual_quantity', max_digits=18, decimal_places=4, read_only=True)
    quarter_quantity = serializers.DecimalField(source='pharmaceutical_item.quarter_quantity', max_digits=18, decimal_places=4, read_only=True)
    amc = serializers.DecimalField(source='pharmaceutical_item.amc', max_digits=18, decimal_places=4, read_only=True)
    submitted_by_username = serializers.CharField(source='submitted_by.username', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True, default=None)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    recommendation_display = serializers.CharField(source='get_recommendation_display', read_only=True)

    class Meta:
        model = RefillTransaction
        fields = [
            'id', 'transaction_id',
            'pharmaceutical_item', 'item_code', 'item_description', 'unit', 'product_type',
            'annual_quantity', 'quarter_quantity', 'amc',
            'soh', 'expiry_date', 'refill_quantity', 'refill_date',
            'recommendation', 'recommendation_display', 'recommendation_note',
            'status', 'status_display',
            'submitted_by_username', 'submitted_at',
            'reviewed_by_username', 'reviewed_at', 'decision_remark'
        ]


class ReviewActionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=ReviewRecord.Decision.choices)
    remark = serializers.CharField(required=False, allow_blank=True, default='')

    def validate(self, attrs):
        if not attrs.get('remark', '').strip():
            # remark is required by spec ("A decision remark must be recorded.")
            raise serializers.ValidationError({'remark': 'A decision remark is required.'})
        return attrs
