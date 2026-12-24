"""Excel (.xlsx) and PDF monthly report generation."""
from django.conf import settings
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

from .analysis import build_monthly_analysis

NAVY = '12304A'
TEAL = '159B91'
LIGHT = 'E8F0F5'


def _num(v):
    if v is None:
        return ''
    try:
        f = float(v)
        return int(f) if f.is_integer() else round(f, 4)
    except (ValueError, TypeError):
        return v


def _sheet(wb, title, headers, rows, widths=None, header_fill=NAVY):
    ws = wb.create_sheet(title=title)
    ws.append(headers)
    header_font = Font(bold=True, color='FFFFFF')
    fill = PatternFill('solid', fgColor=header_fill)
    thin = Side(style='thin', color='DCE4EB')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for c in ws[1]:
        c.font = header_font
        c.fill = fill
        c.alignment = Alignment(vertical='center', wrap_text=True)
        c.border = border
    ws.row_dimensions[1].height = 28
    for row in rows:
        ws.append([_num(v) for v in row])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.border = border
            c.alignment = Alignment(vertical='top', wrap_text=True)
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    for i, w in enumerate(widths or [], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    return ws


def generate_monthly_xlsx(month_str):
    data = build_monthly_analysis(month_str)
    o = data['overall']
    wb = Workbook()
    wb.remove(wb.active)

    # 1. Overall summary
    summary_rows = [
        ['Reporting month', month_str],
        ['Reporting date (expiry basis)', o['reporting_date']],
        ['Total refill transactions', o['total_refill_transactions']],
        ['Total quantity refilled', _num(o['total_quantity_refilled'])],
        ['Distinct pharmaceutical items', o['distinct_pharmaceutical_items']],
        ['Items with repeated refill transactions', o['repeated_pharmaceutical_items']],
        ['Accepted transactions', o['accepted_transactions']],
        ['Rejected transactions', o['rejected_transactions']],
        ['Pending transactions', o['pending_transactions']],
        ['', ''],
        ['Approval status', 'Transactions'],
    ] + [[s['status'], s['transactions']] for s in data['approval_status_summary']] + [
        ['', ''],
        ['Product type', 'Transactions', 'Total quantity'],
    ] + [[t['type_name'] or '(blank)', t['transactions'], _num(t['total_quantity'])]
         for t in _type_totals(month_str)]
    _sheet(wb, '1. Overall Summary', ['Metric', 'Value', 'Extra'], summary_rows, [46, 24, 20])

    # 2. Item-level analysis
    item_rows = []
    for it in data['item_level_analysis']:
        item_rows.append([
            it['item_code'], it['pharmaceutical_description'], it['unit'], it['product_type'],
            _num(it['annual_quantity']), _num(it['quarter_quantity']), _num(it['amc']),
            it['total_transactions'], _num(it['total_refill_quantity']),
            ', '.join(it['individual_refill_dates']),
            ', '.join(it['individual_expiry_dates']),
            '; '.join(f"{x['expiry_date']}: {_num(x['quantity'])}" for x in it['quantity_by_expiry_date']),
            ', '.join(sorted(set(it['statuses']))),
        ])
    _sheet(wb, '2. Item-Level Analysis', [
        'Item code', 'Pharmaceutical description', 'Unit', 'Product type',
        'Annual qty', 'Quarter qty', 'AMC', 'Transactions', 'Total refill qty',
        'Refill dates', 'Expiry dates', 'Qty by expiry date', 'Approval statuses'
    ], item_rows, [14, 48, 12, 22, 14, 14, 12, 12, 16, 26, 26, 34, 22])

    # 3. Repeated refill analysis
    rep_rows = [[
        r['item_code'], r['pharmaceutical_description'], r['number_of_transactions'],
        _num(r['total_refill_quantity']), r['number_of_expiry_dates'],
        'Yes' if r['identical_expiry_dates'] else 'No',
        'Yes' if r['different_expiry_dates'] else 'No',
    ] for r in data['repeated_refill_analysis']]
    _sheet(wb, '3. Repeated Refills', [
        'Item code', 'Pharmaceutical description', 'Number of transactions',
        'Total refill quantity', 'Number of expiry dates',
        'Identical expiry dates', 'Different expiry dates'
    ], rep_rows, [14, 52, 20, 22, 20, 22, 22])

    # 4. Expiry-date analysis
    exp_rows = [[
        e['expiry_date'], e['category'], _num(e['quantity']),
        e['transactions'], e['distinct_items']
    ] for e in data['expiry_date_analysis']['by_expiry_date']]
    exp_rows += [['', '', '', '', ''],
                 ['Category', 'Quantity', 'Transactions', 'Distinct items', '']]
    exp_rows += [[c['category'], _num(c['quantity']), c['transactions'], c['distinct_items'], '']
                 for c in data['expiry_date_analysis']['by_category']]
    _sheet(wb, '4. Expiry Analysis', [
        'Expiry date', 'Category / Summary', 'Quantity', 'Transactions', 'Distinct items'
    ], exp_rows, [18, 26, 18, 16, 18])

    # 5. Individual transactions (never merged)
    tx_rows = [[
        t['transaction_id'], t['item_code'], t['pharmaceutical_description'],
        _num(t['annual_quantity']), _num(t['quarter_quantity']), _num(t['amc']),
        _num(t['soh']), t['refill_date'], _num(t['refill_quantity']), t['expiry_date'],
        t['recommendation'], t['recommendation_note'], t['status'],
        t['submitted_by'], t['submitted_at'], t['reviewed_by'], t['reviewed_at'], t['decision_remark']
    ] for t in data['individual_transactions']]
    _sheet(wb, '5. Individual Transactions', [
        'Transaction ID', 'Item code', 'Pharmaceutical description',
        'Annual qty', 'Quarter qty', 'AMC', 'SOH', 'Refill date', 'Refill qty', 'Expiry date',
        'Recommendation', 'Recommendation note', 'Approval status',
        'Submitted by', 'Submitted at', 'Reviewed by', 'Reviewed at', 'Decision remark'
    ], tx_rows, [20, 13, 46, 13, 13, 11, 12, 13, 13, 13, 22, 28, 14, 16, 19, 16, 19, 28])

    return wb


def _type_totals(month_str):
    from django.db.models import Sum, Count, F
    from .models import RefillTransaction
    from .views import parse_month, month_range
    y, m = parse_month(month_str)
    start, end = month_range(y, m)
    return list(
        RefillTransaction.objects.filter(refill_date__gte=start, refill_date__lt=end)
        .values(type_name=F('pharmaceutical_item__product_type'))
        .annotate(total_quantity=Sum('refill_quantity'), transactions=Count('id'))
        .order_by('-total_quantity')
    )


def generate_monthly_pdf(month_str):
    data = build_monthly_analysis(month_str)
    o = data['overall']
    out = []
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'EPSSTitle', parent=styles['Title'], fontSize=15, textColor=colors.HexColor('#' + NAVY),
        spaceAfter=4
    )
    sub_style = ParagraphStyle('EPSSSub', parent=styles['Normal'], fontSize=9,
                               textColor=colors.HexColor('#555555'), spaceAfter=10)
    h2 = ParagraphStyle('EPSSH2', parent=styles['Heading2'], fontSize=11,
                        textColor=colors.HexColor('#' + NAVY), spaceBefore=10, spaceAfter=5)

    def make_table(headers, rows, col_widths=None, font_size=7):
        tdata = [[Paragraph(str(h), ParagraphStyle('th', fontSize=font_size, leading=font_size + 2,
                                                   textColor=colors.white, fontName='Helvetica-Bold')) for h in headers]]
        for r in rows:
            tdata.append([Paragraph(str('' if v is None else v).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'),
                                    ParagraphStyle('td', fontSize=font_size, leading=font_size + 2)) for v in r])
        t = Table(tdata, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#' + NAVY)),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#DCE4EB')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F5F8FA')]),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        return t

    out.append(Paragraph(getattr(settings, 'REPORT_BRAND_NAME', 'EPSS'), title_style))
    out.append(Paragraph(
        f"{getattr(settings, 'REPORT_BRANCH_NAME', 'EPSS AA01')} &mdash; Monthly Refill Analysis Report: {month_str}"
        f" &nbsp;|&nbsp; Reporting date (expiry basis): {o['reporting_date']}", sub_style))

    # 1. Overall
    out.append(Paragraph('1. Overall Monthly Analysis', h2))
    out.append(make_table(['Indicator', 'Value'], [
        ['Total refill transactions', _num(o['total_refill_transactions'])],
        ['Total quantity refilled', _num(o['total_quantity_refilled'])],
        ['Distinct pharmaceutical items', _num(o['distinct_pharmaceutical_items'])],
        ['Items with repeated refill transactions', _num(o['repeated_pharmaceutical_items'])],
        ['Accepted transactions', _num(o['accepted_transactions'])],
        ['Rejected transactions', _num(o['rejected_transactions'])],
        ['Pending transactions', _num(o['pending_transactions'])],
    ], [110 * mm, 50 * mm], 8))

    # 2. Approval status summary
    out.append(Paragraph('2. Approval Status Summary', h2))
    out.append(make_table(['Status', 'Transactions'],
                          [[s['status'], _num(s['transactions'])] for s in data['approval_status_summary']],
                          [110 * mm, 50 * mm], 8))

    # 3. Repeated refills
    out.append(Paragraph('3. Repeated Refill Analysis', h2))
    rep_rows = [[r['pharmaceutical_description'], _num(r['number_of_transactions']),
                 _num(r['total_refill_quantity']), _num(r['number_of_expiry_dates'])]
                for r in data['repeated_refill_analysis']]
    out.append(make_table(['Item', 'Transactions', 'Total qty', 'Expiry dates'],
                          rep_rows or [['No repeated items this month', '', '', '']],
                          [110 * mm, 22 * mm, 22 * mm, 22 * mm]))

    # 4. Expiry analysis
    out.append(Paragraph('4. Expiry-Date Analysis (based on actual reporting date)', h2))
    out.append(make_table(['Category', 'Quantity', 'Transactions', 'Distinct items'],
                          [[c['category'], _num(c['quantity']), _num(c['transactions']), _num(c['distinct_items'])]
                           for c in data['expiry_date_analysis']['by_category']] or [['No transactions', '', '', '']],
                          [70 * mm, 40 * mm, 40 * mm, 30 * mm]))
    out.append(Spacer(1, 6))
    out.append(make_table(['Expiry date', 'Quantity', 'Transactions', 'Category'],
                          [[e['expiry_date'], _num(e['quantity']), _num(e['transactions']), e['category']]
                           for e in data['expiry_date_analysis']['by_expiry_date']] or [['No transactions', '', '', '']],
                          [40 * mm, 40 * mm, 40 * mm, 60 * mm]))

    # 5. Item-level analysis
    out.append(PageBreak())
    out.append(Paragraph('5. Item-Level Refill Analysis', h2))
    out.append(make_table(
        ['Item', 'Annual', 'Quarter', 'AMC', 'Txns', 'Total qty', 'Refill dates', 'Expiry dates (qty)'],
        [[it['pharmaceutical_description'], _num(it['annual_quantity']), _num(it['quarter_quantity']),
          _num(it['amc']), _num(it['total_transactions']), _num(it['total_refill_quantity']),
          ', '.join(it['individual_refill_dates']),
          '; '.join(f"{x['expiry_date']} ({_num(x['quantity'])})" for x in it['quantity_by_expiry_date'])]
         for it in data['item_level_analysis']] or [['No transactions', '', '', '', '', '', '', '']],
        [62 * mm, 14 * mm, 14 * mm, 13 * mm, 11 * mm, 16 * mm, 30 * mm, 30 * mm], 6.5))

    # 6. Individual transactions
    out.append(PageBreak())
    out.append(Paragraph('6. Individual Refill Transactions (preserved separately)', h2))
    out.append(make_table(
        ['Transaction ID', 'Item', 'SOH', 'Refill date', 'Qty', 'Expiry date', 'Recommendation', 'Status'],
        [[t['transaction_id'], t['pharmaceutical_description'], _num(t['soh']), t['refill_date'],
          _num(t['refill_quantity']), t['expiry_date'], t['recommendation'], t['status']]
         for t in data['individual_transactions']] or [['No transactions', '', '', '', '', '', '', '']],
        [28 * mm, 62 * mm, 14 * mm, 18 * mm, 16 * mm, 18 * mm, 28 * mm, 20 * mm], 6.5))

    from io import BytesIO
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4),
        leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
        title=f'EPSS AA01 Monthly Refill Analysis - {month_str}',
        author=getattr(settings, 'REPORT_BRANCH_NAME', 'EPSS AA01'),
    )
    doc.build(out)
    return buf.getvalue()
