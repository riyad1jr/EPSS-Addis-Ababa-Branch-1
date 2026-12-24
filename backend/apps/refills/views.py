from datetime import date, datetime
from decimal import Decimal

from django.db.models import Sum, Count, Q, F
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsDemandOfficer, IsStoreManagerLeader
from apps.audit.utils import log_audit
from .models import RefillTransaction, ReviewRecord
from .serializers import (
    RefillTransactionSerializer, RefillTransactionListSerializer, ReviewActionSerializer
)


def parse_month(month_str):
    # expects YYYY-MM
    if not month_str:
        return None
    try:
        dt = datetime.strptime(month_str, '%Y-%m')
        return dt.year, dt.month
    except ValueError:
        return None


def month_range(year, month):
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start, end


class RefillTransactionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = RefillTransaction.objects.select_related(
            'pharmaceutical_item', 'submitted_by', 'reviewed_by'
        ).prefetch_related('review_records')

        params = self.request.query_params
        month = parse_month(params.get('month'))
        if month:
            start, end = month_range(*month)
            qs = qs.filter(refill_date__gte=start, refill_date__lt=end)

        status_f = params.get('status')
        if status_f:
            qs = qs.filter(status=status_f)

        item_id = params.get('item_id') or params.get('pharmaceutical_item')
        if item_id:
            qs = qs.filter(pharmaceutical_item_id=item_id)

        q = params.get('q') or params.get('search')
        if q:
            qs = qs.filter(
                Q(transaction_id__icontains=q) |
                Q(pharmaceutical_item__description__icontains=q) |
                Q(pharmaceutical_item__item_code__icontains=q) |
                Q(pharmaceutical_item__product_type__icontains=q)
            )

        # sorting
        ordering = params.get('ordering', '-refill_date')
        allowed = {
            'refill_date', '-refill_date', 'expiry_date', '-expiry_date',
            'created_at', '-created_at', 'refill_quantity', '-refill_quantity'
        }
        if ordering in allowed:
            qs = qs.order_by(ordering, '-created_at')
        else:
            qs = qs.order_by('-refill_date', '-created_at')
        return qs

    def get_serializer_class(self):
        if self.action == 'list':
            return RefillTransactionListSerializer
        return RefillTransactionSerializer

    def create(self, request, *args, **kwargs):
        # Only Demand Officer (or admin) can create refill entries
        user = request.user
        if not (getattr(user, 'role', None) == 'DEMAND_OFFICER' or user.is_superuser or getattr(user, 'role', None) == 'ADMIN'):
            return Response({'detail': 'Only the Demand Officer can submit refill entries.'}, status=403)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Accidental duplicate warning (not a block). Legitimate repeated refills are allowed.
        confirm = request.data.get('confirm_duplicate') is True or str(request.data.get('confirm_duplicate')).lower() == 'true'
        item_id = data.get('pharmaceutical_item_id')
        refill_date = data.get('refill_date')
        expiry_date = data.get('expiry_date')
        refill_qty = data.get('refill_quantity')
        similar = RefillTransaction.objects.filter(
            pharmaceutical_item_id=item_id,
            refill_date=refill_date,
            expiry_date=expiry_date,
            refill_quantity=refill_qty,
        )
        if similar.exists() and not confirm:
            s = similar.select_related('pharmaceutical_item', 'submitted_by').first()
            return Response({
                'duplicate_warning': True,
                'detail': (
                    'A similar refill transaction already exists for this item with the same refill date, '
                    'expiry date, and quantity. This may be an accidental duplicate. '
                    'If this is a legitimate repeated refill transaction, resubmit with confirm_duplicate=true.'
                ),
                'existing_transaction': {
                    'transaction_id': s.transaction_id,
                    'item': s.pharmaceutical_item.description,
                    'refill_date': str(s.refill_date),
                    'expiry_date': str(s.expiry_date),
                    'refill_quantity': str(s.refill_quantity),
                    'submitted_by': s.submitted_by.username,
                    'status': s.status,
                }
            }, status=409)

        # Also surface a non-blocking info when same item already exists in month (legitimate repeat)
        month_start, month_end = month_range(refill_date.year, refill_date.month)
        same_month_count = RefillTransaction.objects.filter(
            pharmaceutical_item_id=item_id,
            refill_date__gte=month_start, refill_date__lt=month_end
        ).count()

        self.perform_create(serializer)
        tx = serializer.instance
        log_audit(request, 'REFILL_SUBMITTED', 'RefillTransaction', tx.id, {
            'transaction_id': tx.transaction_id,
            'item': tx.pharmaceutical_item.description,
            'refill_date': str(tx.refill_date),
            'expiry_date': str(tx.expiry_date),
            'refill_quantity': str(tx.refill_quantity),
            'recommendation': tx.recommendation,
        })

        headers = self.get_success_headers(serializer.data)
        payload = serializer.data
        payload['repeat_info'] = {
            'same_item_transactions_in_month': same_month_count + 1,
            'message': (
                f'This item now has {same_month_count + 1} refill transaction(s) in {refill_date.strftime("%Y-%m")}. '
                'All transactions are preserved individually.'
            )
        }
        return Response(payload, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        tx = self.get_object()
        user = request.user
        # Store Manager Leader must not modify original refill quantities or expiry dates.
        # Demand officer may correct their own PENDING entry before review; after review only admin.
        if getattr(user, 'role', None) == 'STORE_MANAGER_LEADER' and not user.is_superuser:
            return Response({'detail': 'Store Manager Leader cannot modify refill entry fields. Use the review action to accept or reject.'}, status=403)
        if tx.status != RefillTransaction.Status.PENDING and not (user.is_superuser or getattr(user, 'role', None) == 'ADMIN'):
            return Response({'detail': 'Only pending transactions can be edited. Reviewed transactions require an authorized correction process.'}, status=403)
        if getattr(user, 'role', None) == 'DEMAND_OFFICER' and tx.submitted_by_id != user.id and not user.is_superuser:
            return Response({'detail': 'You can only edit your own pending transactions.'}, status=403)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    AUDITED_FIELDS = (
        'pharmaceutical_item_id', 'soh', 'expiry_date', 'refill_quantity',
        'refill_date', 'recommendation', 'recommendation_note',
    )

    def perform_update(self, serializer):
        def snapshot(tx):
            return {f: str(getattr(tx, f)) for f in self.AUDITED_FIELDS}

        # Re-read so both sides have the database's formatting.
        pk = serializer.instance.pk
        before = snapshot(RefillTransaction.objects.get(pk=pk))
        serializer.save()
        tx = RefillTransaction.objects.get(pk=pk)
        after = snapshot(tx)
        changes = {f: {'old': before[f], 'new': after[f]} for f in after if before[f] != after[f]}
        if changes:
            log_audit(self.request, 'REFILL_EDITED', 'RefillTransaction', tx.id, {
                'transaction_id': tx.transaction_id,
                'changes': changes,
            })

    def destroy(self, request, *args, **kwargs):
        # Historical records must never be automatically deleted. Restrict hard delete to admin.
        user = request.user
        if not (user.is_superuser or getattr(user, 'role', None) == 'ADMIN'):
            return Response({'detail': 'Historical refill records cannot be deleted. Contact an administrator for an authorized correction.'}, status=403)
        tx = self.get_object()
        log_audit(request, 'REFILL_DELETED_ADMIN', 'RefillTransaction', tx.id, {'transaction_id': tx.transaction_id})
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='review')
    def review(self, request, pk=None):
        """Store Manager Leader accepts or rejects a pending recommendation."""
        tx = self.get_object()
        user = request.user
        if not (getattr(user, 'role', None) == 'STORE_MANAGER_LEADER' or user.is_superuser or getattr(user, 'role', None) == 'ADMIN'):
            return Response({'detail': 'Only the Store Manager Leader can review recommendations.'}, status=403)
        if tx.submitted_by_id == user.id and not user.is_superuser:
            return Response({'detail': 'You cannot approve or reject your own recommendation.'}, status=403)
        if tx.status != RefillTransaction.Status.PENDING:
            # allow re-review only by admin? spec says review; keep simple: block
            if not (user.is_superuser or getattr(user, 'role', None) == 'ADMIN'):
                return Response({'detail': f'This transaction is already {tx.get_status_display().lower()}.'}, status=400)

        ser = ReviewActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        decision = ser.validated_data['decision']
        remark = ser.validated_data['remark'].strip()

        prev = tx.status
        tx.status = decision  # ACCEPTED or REJECTED
        tx.reviewed_by = user
        tx.reviewed_at = timezone.now()
        tx.decision_remark = remark
        tx.save()

        ReviewRecord.objects.create(
            transaction=tx,
            decision=decision,
            remark=remark,
            reviewed_by=user,
            reviewed_at=tx.reviewed_at,
            previous_status=prev,
        )
        log_audit(request, 'REFILL_REVIEWED', 'RefillTransaction', tx.id, {
            'transaction_id': tx.transaction_id,
            'decision': decision,
            'remark': remark,
            'previous_status': prev,
        })
        fresh = self.get_queryset().get(pk=tx.pk)
        return Response(RefillTransactionSerializer(fresh, context={'request': request}).data)


class DashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        month = parse_month(request.query_params.get('month'))
        qs = RefillTransaction.objects.all()
        if month:
            start, end = month_range(*month)
            qs = qs.filter(refill_date__gte=start, refill_date__lt=end)

        total_transactions = qs.count()
        total_quantity = qs.aggregate(v=Sum('refill_quantity'))['v'] or 0
        distinct_items = qs.values('pharmaceutical_item').distinct().count()
        repeated_item_ids = (
            qs.values('pharmaceutical_item')
            .annotate(c=Count('id'))
            .filter(c__gt=1)
            .count()
        )
        pending = qs.filter(status=RefillTransaction.Status.PENDING).count()
        accepted = qs.filter(status=RefillTransaction.Status.ACCEPTED).count()
        rejected = qs.filter(status=RefillTransaction.Status.REJECTED).count()

        # per product type
        by_type = list(
            qs.values(type_name=F('pharmaceutical_item__product_type'))
            .annotate(total_quantity=Sum('refill_quantity'), transactions=Count('id'))
            .order_by('-total_quantity')
        )
        # by status
        by_status = [
            {'status': 'PENDING', 'label': 'Pending', 'count': pending},
            {'status': 'ACCEPTED', 'label': 'Accepted', 'count': accepted},
            {'status': 'REJECTED', 'label': 'Rejected', 'count': rejected},
        ]

        recent = RefillTransactionSerializer(
            qs.select_related('pharmaceutical_item', 'submitted_by', 'reviewed_by')[:10],
            many=True, context={'request': request}
        ).data

        return Response({
            'month': request.query_params.get('month'),
            'total_refill_transactions': total_transactions,
            'total_quantity_refilled': total_quantity,
            'distinct_pharmaceutical_items_refilled': distinct_items,
            'items_with_repeated_refill_transactions': repeated_item_ids,
            'pending_recommendations': pending,
            'accepted_transactions': accepted,
            'rejected_transactions': rejected,
            'by_product_type': by_type,
            'by_status': by_status,
            'recent_transactions': recent,
        })
