from django.contrib import admin
from .models import RefillTransaction, ReviewRecord


@admin.register(RefillTransaction)
class RefillTransactionAdmin(admin.ModelAdmin):
    list_display = (
        'transaction_id', 'pharmaceutical_item', 'refill_date', 'refill_quantity',
        'expiry_date', 'soh', 'status', 'submitted_by', 'reviewed_by'
    )
    list_filter = ('status', 'refill_date', 'recommendation')
    search_fields = ('transaction_id', 'pharmaceutical_item__description', 'decision_remark')
    readonly_fields = ('transaction_id', 'submitted_at', 'created_at', 'updated_at')


@admin.register(ReviewRecord)
class ReviewRecordAdmin(admin.ModelAdmin):
    list_display = ('transaction', 'decision', 'reviewed_by', 'reviewed_at')
    list_filter = ('decision', 'reviewed_at')
