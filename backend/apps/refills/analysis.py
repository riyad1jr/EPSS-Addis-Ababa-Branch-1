"""Monthly refill analysis computations (pure Django ORM, no side effects)."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum, Count

from .models import RefillTransaction


def d(v):
    return Decimal(str(v or 0))


def expiry_category(expiry, reference_date):
    if not expiry:
        return 'Unknown'
    days = (expiry - reference_date).days
    if days < 0:
        return 'Expired'
    if days <= 90:
        return 'Within 3 months'
    if days <= 180:
        return 'Within 6 months'
    return 'More than 6 months'


def build_monthly_analysis(month_str, reference_date=None):
    """
    month_str: 'YYYY-MM'
    reference_date: actual reporting date for expiry categories (defaults to today).
    """
    from .views import parse_month, month_range
    parsed = parse_month(month_str)
    if not parsed:
        raise ValueError('Invalid month; expected YYYY-MM')
    start, end = month_range(*parsed)
    ref_date = reference_date or date.today()

    qs = (
        RefillTransaction.objects
        .filter(refill_date__gte=start, refill_date__lt=end)
        .select_related('pharmaceutical_item', 'submitted_by', 'reviewed_by')
        .order_by('pharmaceutical_item__description', 'refill_date', 'created_at')
    )
    transactions = list(qs)

    # A. Overall
    overall = {
        'month': month_str,
        'reporting_date': str(ref_date),
        'total_refill_transactions': len(transactions),
        'total_quantity_refilled': sum((d(t.refill_quantity) for t in transactions), Decimal(0)),
        'distinct_pharmaceutical_items': len({t.pharmaceutical_item_id for t in transactions}),
        'repeated_pharmaceutical_items': 0,  # filled below
        'accepted_transactions': sum(1 for t in transactions if t.status == 'ACCEPTED'),
        'rejected_transactions': sum(1 for t in transactions if t.status == 'REJECTED'),
        'pending_transactions': sum(1 for t in transactions if t.status == 'PENDING'),
    }

    # B. Item-level analysis
    by_item = defaultdict(list)
    for t in transactions:
        by_item[t.pharmaceutical_item_id].append(t)

    item_level = []
    repeated = []
    for item_id, txs in by_item.items():
        item = txs[0].pharmaceutical_item
        by_expiry = defaultdict(lambda: {'quantity': Decimal(0), 'transactions': 0, 'dates': []})
        for t in txs:
            key = str(t.expiry_date)
            by_expiry[key]['quantity'] += d(t.refill_quantity)
            by_expiry[key]['transactions'] += 1
            by_expiry[key]['dates'].append(str(t.refill_date))

        tx_list = [
            {
                'transaction_id': t.transaction_id,
                'refill_date': str(t.refill_date),
                'expiry_date': str(t.expiry_date),
                'refill_quantity': d(t.refill_quantity),
                'soh': d(t.soh),
                'recommendation': t.recommendation,
                'recommendation_display': t.get_recommendation_display(),
                'status': t.status,
                'status_display': t.get_status_display(),
                'submitted_by': t.submitted_by.username,
                'reviewed_by': t.reviewed_by.username if t.reviewed_by else None,
                'decision_remark': t.decision_remark,
            }
            for t in txs
        ]
        entry = {
            'item_code': item.item_code,
            'pharmaceutical_description': item.description,
            'unit': item.unit,
            'product_type': item.product_type,
            'annual_quantity': item.annual_quantity,
            'quarter_quantity': item.quarter_quantity,
            'amc': item.amc,
            'total_transactions': len(txs),
            'total_refill_quantity': sum((d(t.refill_quantity) for t in txs), Decimal(0)),
            'individual_refill_dates': [str(t.refill_date) for t in txs],
            'individual_expiry_dates': [str(t.expiry_date) for t in txs],
            'quantity_by_expiry_date': [
                {'expiry_date': k, 'quantity': v['quantity'], 'transactions': v['transactions']}
                for k, v in sorted(by_expiry.items())
            ],
            'statuses': [t.status for t in txs],
            'transactions': tx_list,
        }
        item_level.append(entry)

        if len(txs) > 1:
            repeated.append({
                'item_code': item.item_code,
                'pharmaceutical_description': item.description,
                'number_of_transactions': len(txs),
                'total_refill_quantity': entry['total_refill_quantity'],
                'number_of_expiry_dates': len(by_expiry),
                'identical_expiry_dates': len(by_expiry) < len(txs),
                'different_expiry_dates': len(by_expiry) > 1,
                'transactions': tx_list,
            })

    item_level.sort(key=lambda x: x['pharmaceutical_description'])
    repeated.sort(key=lambda x: -x['number_of_transactions'])
    overall['repeated_pharmaceutical_items'] = len(repeated)

    # D. Expiry-date analysis (based on actual reporting date)
    expiry_map = defaultdict(lambda: {
        'quantity': Decimal(0),
        'transactions': 0,
        'items': set(),
        'item_quantities': defaultdict(lambda: Decimal(0)),
    })
    category_map = defaultdict(lambda: {'quantity': Decimal(0), 'transactions': 0, 'items': set()})
    item_expiry_variety = {}

    for t in transactions:
        e = str(t.expiry_date)
        q = d(t.refill_quantity)
        rec = expiry_map[e]
        rec['quantity'] += q
        rec['transactions'] += 1
        rec['items'].add(t.pharmaceutical_item.description)
        rec['item_quantities'][t.pharmaceutical_item.description] += q

        cat = expiry_category(t.expiry_date, ref_date)
        c = category_map[cat]
        c['quantity'] += q
        c['transactions'] += 1
        c['items'].add(t.pharmaceutical_item.description)

        exp_set = item_expiry_variety.setdefault(t.pharmaceutical_item_id, set())
        exp_set.add(e)

    expiry_by_date = [
        {
            'expiry_date': k,
            'quantity': v['quantity'],
            'transactions': v['transactions'],
            'distinct_items': len(v['items']),
            'category': expiry_category(date.fromisoformat(k), ref_date),
        }
        for k, v in sorted(expiry_map.items())
    ]
    categories = []
    for cat in ['Expired', 'Within 3 months', 'Within 6 months', 'More than 6 months', 'Unknown']:
        if cat in category_map:
            c = category_map[cat]
            categories.append({
                'category': cat,
                'quantity': c['quantity'],
                'transactions': c['transactions'],
                'distinct_items': len(c['items']),
            })

    identical_expiry_items = []
    different_expiry_items = []
    for item_id, exp_set in item_expiry_variety.items():
        desc = next(t.pharmaceutical_item.description for t in transactions if t.pharmaceutical_item_id == item_id)
        rec = {
            'item_code': next(t.pharmaceutical_item.item_code for t in transactions if t.pharmaceutical_item_id == item_id),
            'pharmaceutical_description': desc,
            'number_of_expiry_dates': len(exp_set),
            'expiry_dates': sorted(exp_set),
        }
        tx_count = sum(1 for t in transactions if t.pharmaceutical_item_id == item_id)
        if tx_count > 1 and len(exp_set) == 1:
            identical_expiry_items.append(rec)
        elif len(exp_set) > 1:
            different_expiry_items.append(rec)

    approval_summary = [
        {'status': s, 'transactions': overall[f'{s.lower()}_transactions']}
        for s in ['PENDING', 'ACCEPTED', 'REJECTED']
    ]

    return {
        'overall': overall,
        'item_level_analysis': item_level,
        'repeated_refill_analysis': repeated,
        'expiry_date_analysis': {
            'reference_date': str(ref_date),
            'by_expiry_date': expiry_by_date,
            'by_category': categories,
            'items_with_identical_expiry_across_multiple_transactions': identical_expiry_items,
            'items_with_different_expiry_dates': different_expiry_items,
        },
        'approval_status_summary': approval_summary,
        'individual_transactions': [
            {
                'transaction_id': t.transaction_id,
                'item_code': t.pharmaceutical_item.item_code,
                'pharmaceutical_description': t.pharmaceutical_item.description,
                'annual_quantity': t.pharmaceutical_item.annual_quantity,
                'quarter_quantity': t.pharmaceutical_item.quarter_quantity,
                'amc': t.pharmaceutical_item.amc,
                'soh': d(t.soh),
                'refill_quantity': d(t.refill_quantity),
                'refill_date': str(t.refill_date),
                'expiry_date': str(t.expiry_date),
                'recommendation': t.get_recommendation_display(),
                'recommendation_note': t.recommendation_note,
                'status': t.get_status_display(),
                'submitted_by': t.submitted_by.username,
                'submitted_at': t.submitted_at.strftime('%Y-%m-%d %H:%M:%S') if t.submitted_at else '',
                'reviewed_by': t.reviewed_by.username if t.reviewed_by else '',
                'reviewed_at': t.reviewed_at.strftime('%Y-%m-%d %H:%M:%S') if t.reviewed_at else '',
                'decision_remark': t.decision_remark,
            }
            for t in transactions
        ],
    }
