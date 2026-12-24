from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.masterdata.models import PharmaceuticalItem


class RefillTransaction(models.Model):
    class Recommendation(models.TextChoices):
        ACCEPT = 'ACCEPT', 'Accept'
        ACCEPT_PARTIALLY = 'ACCEPT_PARTIALLY', 'Accept partially'
        DO_NOT_ACCEPT = 'DO_NOT_ACCEPT', 'Do not accept'
        REDISTRIBUTE_REVIEW_EXPIRY = 'REDISTRIBUTE_REVIEW_EXPIRY', 'Redistribute / review expiry'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        ACCEPTED = 'ACCEPTED', 'Accepted'
        REJECTED = 'REJECTED', 'Rejected'

    transaction_id = models.CharField(max_length=40, unique=True, editable=False)
    pharmaceutical_item = models.ForeignKey(
        PharmaceuticalItem, on_delete=models.PROTECT, related_name='refill_transactions'
    )

    # Manual entry fields (only these 5 are entered by Demand Officer)
    soh = models.DecimalField(max_digits=18, decimal_places=4, verbose_name='Stock on hand (SOH)')
    expiry_date = models.DateField()
    refill_quantity = models.DecimalField(max_digits=18, decimal_places=4)
    refill_date = models.DateField()
    recommendation = models.CharField(max_length=40, choices=Recommendation.choices)
    recommendation_note = models.TextField(blank=True)

    # Workflow
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='submitted_refills'
    )
    submitted_at = models.DateTimeField(default=timezone.now)

    # Denormalized review summary (source of truth is ReviewRecord)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.PROTECT, related_name='reviewed_refills'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    decision_remark = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-refill_date', '-created_at']
        indexes = [
            models.Index(fields=['transaction_id']),
            models.Index(fields=['refill_date']),
            models.Index(fields=['expiry_date']),
            models.Index(fields=['status']),
            models.Index(fields=['pharmaceutical_item', 'refill_date']),
        ]
        # IMPORTANT: No unique constraint on (pharmaceutical_item, refill_date) or expiry_date.
        # Multiple refill transactions for the same item in the same month/day are allowed.

    def __str__(self):
        return f"{self.transaction_id} - {self.pharmaceutical_item.description}"

    @staticmethod
    def generate_transaction_id(refill_date):
        # Format: AA01-RF-YYYYMM-#### (unique, sequential per month)
        prefix = f"AA01-RF-{refill_date.strftime('%Y%m')}-"
        last = (
            RefillTransaction.objects
            .filter(transaction_id__startswith=prefix)
            .order_by('-transaction_id')
            .values_list('transaction_id', flat=True)
            .first()
        )
        if last:
            try:
                n = int(last.split('-')[-1]) + 1
            except ValueError:
                n = 1
        else:
            n = 1
        # ensure uniqueness in racey cases
        while True:
            candidate = f"{prefix}{n:04d}"
            if not RefillTransaction.objects.filter(transaction_id=candidate).exists():
                return candidate
            n += 1

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            self.transaction_id = self.generate_transaction_id(self.refill_date)
        super().save(*args, **kwargs)


class ReviewRecord(models.Model):
    class Decision(models.TextChoices):
        ACCEPTED = 'ACCEPTED', 'Accepted'
        REJECTED = 'REJECTED', 'Rejected'

    transaction = models.ForeignKey(
        RefillTransaction, on_delete=models.CASCADE, related_name='review_records'
    )
    decision = models.CharField(max_length=20, choices=Decision.choices)
    remark = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='review_decisions'
    )
    reviewed_at = models.DateTimeField(default=timezone.now)
    previous_status = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ['-reviewed_at']

    def __str__(self):
        return f"{self.transaction.transaction_id} - {self.decision}"
