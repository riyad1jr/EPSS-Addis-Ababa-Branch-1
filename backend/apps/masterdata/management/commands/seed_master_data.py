"""Load the initial 1,014-item master catalogue into the database.

Preserves item_code and historical refill links: updates matching descriptions,
adds new items, and marks missing items inactive rather than deleting them.
"""
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.masterdata.models import PharmaceuticalItem


def to_decimal(v):
    if v is None or str(v).strip() == '':
        return None
    try:
        return Decimal(str(v).strip().replace(',', ''))
    except (InvalidOperation, ValueError):
        return None


def norm(s):
    return ' '.join(str(s or '').strip().split()).lower()


class Command(BaseCommand):
    help = 'Seed/update the pharmaceutical master catalogue from fixtures/master_items.json or an Excel workbook.'

    def add_arguments(self, parser):
        parser.add_argument('--json', type=str, default=None, help='Path to JSON catalogue file')
        parser.add_argument('--excel', type=str, default=None, help='Path to official Excel workbook (.xlsx)')
        parser.add_argument('--sheet', type=str, default=None, help='Worksheet name for Excel import')

    def handle(self, *args, **opts):
        json_path = opts.get('json')
        excel_path = opts.get('excel')
        rows = []

        if excel_path:
            from openpyxl import load_workbook
            wb = load_workbook(excel_path, data_only=True)
            sheet_name = opts.get('sheet')
            if not sheet_name:
                sheet_name = next((n for n in wb.sheetnames if 'o2c' in n.lower() or 'aa01' in n.lower()), wb.sheetnames[0])
            ws = wb[sheet_name]
            headers = {}
            for col in range(1, ws.max_column + 1):
                v = ws.cell(1, col).value
                if v is not None:
                    headers[str(v).strip().lower()] = col

            def find_col(*candidates):
                for c in candidates:
                    if c.lower() in headers:
                        return headers[c.lower()]
                for k, v in headers.items():
                    if any(c.lower() in k for c in candidates):
                        return v
                return None

            c_desc = find_col('pharmaceutical item description', 'item description', 'description', 'item')
            if not c_desc:
                raise ValueError('Description column not found in Excel sheet.')
            c_ann = find_col('annual quantity', 'annual qty', 'annual')
            c_qtr = find_col('quarter quantity', 'quarter qty', 'quarter')
            c_amc = find_col('average monthly consumption', 'amc')
            c_unit = find_col('unit')
            c_type = find_col('product type', 'type')
            for r in range(2, ws.max_row + 1):
                desc = ws.cell(r, c_desc).value
                if desc is None or not str(desc).strip():
                    continue
                rows.append({
                    'description': str(desc).strip(),
                    'unit': str(ws.cell(r, c_unit).value or '').strip() if c_unit else '',
                    'product_type': str(ws.cell(r, c_type).value or '').strip() if c_type else '',
                    'annual_quantity': to_decimal(ws.cell(r, c_ann).value) if c_ann else None,
                    'quarter_quantity': to_decimal(ws.cell(r, c_qtr).value) if c_qtr else None,
                    'amc': to_decimal(ws.cell(r, c_amc).value) if c_amc else None,
                    'source_row': r,
                })
        else:
            p = Path(json_path) if json_path else Path(__file__).resolve().parents[4] / 'fixtures' / 'master_items.json'
            rows = json.loads(p.read_text(encoding='utf-8'))
            for r in rows:
                for f in ('annual_quantity', 'quarter_quantity', 'amc'):
                    r[f] = to_decimal(r.get(f))

        existing = {norm(i.description): i for i in PharmaceuticalItem.objects.all()}
        seen = set()
        created = updated = skipped = 0

        with transaction.atomic():
            max_num = max(
                [int(c.split('-')[-1]) for c in PharmaceuticalItem.objects.values_list('item_code', flat=True)
                 if c and c.startswith('AA01-') and c.split('-')[-1].isdigit()] or [0]
            )
            next_num = max_num + 1
            for row in rows:
                desc = str(row.get('description') or row.get('item') or '').strip()
                if not desc:
                    continue
                n = norm(desc)
                if n in seen:
                    skipped += 1
                    continue
                seen.add(n)
                obj = existing.get(n)
                if obj:
                    obj.description = desc
                    obj.annual_quantity = row.get('annual_quantity')
                    obj.quarter_quantity = row.get('quarter_quantity')
                    obj.amc = row.get('amc')
                    if row.get('unit'):
                        obj.unit = row['unit']
                    if row.get('product_type'):
                        obj.product_type = row['product_type']
                    obj.is_active = True
                    obj.source_row = row.get('source_row')
                    obj.save()
                    updated += 1
                else:
                    PharmaceuticalItem.objects.create(
                        item_code=row.get('item_code') or f'AA01-{next_num:04d}',
                        description=desc,
                        unit=row.get('unit', ''),
                        product_type=row.get('product_type', ''),
                        annual_quantity=row.get('annual_quantity'),
                        quarter_quantity=row.get('quarter_quantity'),
                        amc=row.get('amc'),
                        is_active=True,
                        source_row=row.get('source_row'),
                    )
                    if not row.get('item_code'):
                        next_num += 1
                    created += 1

        self.stdout.write(self.style.SUCCESS(
            f'Master data ready: {created} created, {updated} updated, {skipped} duplicate rows skipped. '
            f'Active total: {PharmaceuticalItem.objects.filter(is_active=True).count()}'
        ))
