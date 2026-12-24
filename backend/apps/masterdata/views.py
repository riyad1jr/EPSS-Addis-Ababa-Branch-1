from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from openpyxl import load_workbook

from apps.accounts.permissions import IsAdminRole, IsAdminOrReadOnly
from apps.audit.utils import log_audit
from .models import PharmaceuticalItem
from .serializers import PharmaceuticalItemSerializer, PharmaceuticalItemReadSerializer


class PharmaceuticalItemViewSet(viewsets.ModelViewSet):
    queryset = PharmaceuticalItem.objects.all()
    permission_classes = [IsAuthenticated, IsAdminOrReadOnly]

    def get_serializer_class(self):
        if self.action in ('list', 'retrieve'):
            return PharmaceuticalItemReadSerializer
        return PharmaceuticalItemSerializer

    def get_queryset(self):
        qs = PharmaceuticalItem.objects.all()
        q = self.request.query_params.get('q') or self.request.query_params.get('search')
        product_type = self.request.query_params.get('product_type')
        active = self.request.query_params.get('active')
        if q:
            qs = qs.filter(
                Q(description__icontains=q) | Q(item_code__icontains=q) | Q(unit__icontains=q)
            )
        if product_type:
            qs = qs.filter(product_type=product_type)
        if active == 'true':
            qs = qs.filter(is_active=True)
        elif active == 'false':
            qs = qs.filter(is_active=False)
        return qs.order_by('description')

    def perform_update(self, serializer):
        item = serializer.save()
        log_audit(self.request, 'MASTER_DATA_UPDATE', 'PharmaceuticalItem', item.id, {
            'description': item.description,
        })

    @action(detail=False, methods=['get'], url_path='meta')
    def meta(self, request):
        types = list(
            PharmaceuticalItem.objects.exclude(product_type='')
            .values_list('product_type', flat=True)
            .distinct().order_by('product_type')
        )
        return Response({
            'product_types': types,
            'total': PharmaceuticalItem.objects.count(),
            'active': PharmaceuticalItem.objects.filter(is_active=True).count(),
        })


class MasterDataImportView(APIView):
    """
    Admin-only import from an uploaded Excel workbook.
    Expected columns (case-insensitive, flexible matching):
      - Pharmaceutical item description (required)
      - Annual quantity
      - Quarter quantity
      - AMC / Average Monthly Consumption
    Optional: Unit, Product type / Type.
    Matches existing items by normalized description to preserve IDs and historical links.
    Updating master data does NOT delete historical refill transactions.
    """
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request):
        f = request.FILES.get('file')
        if not f:
            return Response({'detail': 'Upload an Excel file as form field "file".'}, status=400)
        try:
            wb = load_workbook(f, data_only=True)
        except Exception as e:
            return Response({'detail': f'Could not read Excel file: {e}'}, status=400)

        # Prefer a sheet containing "O2C" or "AA01"; else first sheet
        sheet_name = wb.sheetnames[0]
        for name in wb.sheetnames:
            n = name.lower()
            if 'o2c' in n or 'aa01' in n:
                sheet_name = name
                break
        ws = wb[sheet_name]

        headers = {}
        for col in range(1, ws.max_column + 1):
            val = ws.cell(1, col).value
            if val is None:
                continue
            headers[str(val).strip().lower()] = col

        def find_col(*candidates):
            for c in candidates:
                lc = c.lower()
                if lc in headers:
                    return headers[lc]
            for k, v in headers.items():
                for c in candidates:
                    if c.lower() in k:
                        return v
            return None

        col_desc = find_col('pharmaceutical item description', 'item description', 'description', 'item')
        col_annual = find_col('annual quantity', 'annual qty', 'annual')
        col_quarter = find_col('quarter quantity', 'quarter qty', 'quarter')
        col_amc = find_col('average monthly consumption', 'amc')
        col_unit = find_col('unit')
        col_type = find_col('product type', 'type')

        if not col_desc:
            return Response(
                {'detail': 'Could not find a pharmaceutical description column in the workbook.'},
                status=400,
            )

        def to_decimal(v):
            if v is None or str(v).strip() == '':
                return None
            try:
                return Decimal(str(v).strip().replace(',', ''))
            except (InvalidOperation, ValueError):
                return None

        def norm(s):
            return ' '.join(str(s or '').strip().split()).lower()

        existing_by_desc = {norm(i.description): i for i in PharmaceuticalItem.objects.all()}
        created = updated = skipped = 0
        invalid = []  # non-empty cells that are not numbers
        seen = set()

        with transaction.atomic():
            max_num = 0
            for code in PharmaceuticalItem.objects.values_list('item_code', flat=True):
                if code and code.startswith('AA01-'):
                    try:
                        max_num = max(max_num, int(code.split('-')[-1]))
                    except ValueError:
                        pass
            next_num = max_num + 1

            for row_idx in range(2, ws.max_row + 1):
                desc = ws.cell(row_idx, col_desc).value
                if desc is None or not str(desc).strip():
                    continue
                desc = str(desc).strip()
                n = norm(desc)
                if n in seen:
                    skipped += 1
                    continue
                seen.add(n)

                annual = to_decimal(ws.cell(row_idx, col_annual).value) if col_annual else None
                quarter = to_decimal(ws.cell(row_idx, col_quarter).value) if col_quarter else None
                amc = to_decimal(ws.cell(row_idx, col_amc).value) if col_amc else None
                for label, col, parsed in (('Annual', col_annual, annual), ('Quarter', col_quarter, quarter), ('AMC', col_amc, amc)):
                    if col and parsed is None:
                        raw = ws.cell(row_idx, col).value
                        if raw is not None and str(raw).strip():
                            invalid.append(f'row {row_idx} {label}')
                unit = str(ws.cell(row_idx, col_unit).value).strip() if col_unit and ws.cell(row_idx, col_unit).value is not None else ''
                ptype = str(ws.cell(row_idx, col_type).value).strip() if col_type and ws.cell(row_idx, col_type).value is not None else ''

                obj = existing_by_desc.get(n)
                if obj:
                    obj.description = desc
                    # A missing column, blank cell or bad value keeps the stored number.
                    if annual is not None:
                        obj.annual_quantity = annual
                    if quarter is not None:
                        obj.quarter_quantity = quarter
                    if amc is not None:
                        obj.amc = amc
                    if unit:
                        obj.unit = unit
                    if ptype:
                        obj.product_type = ptype
                    obj.is_active = True
                    obj.source_row = row_idx
                    obj.save()
                    updated += 1
                else:
                    PharmaceuticalItem.objects.create(
                        item_code=f"AA01-{next_num:04d}",
                        description=desc,
                        unit=unit,
                        product_type=ptype,
                        annual_quantity=annual,
                        quarter_quantity=quarter,
                        amc=amc,
                        is_active=True,
                        source_row=row_idx,
                    )
                    next_num += 1
                    created += 1

        log_audit(request, 'MASTER_DATA_IMPORT', 'PharmaceuticalItem', None, {
            'filename': getattr(f, 'name', ''),
            'sheet': sheet_name,
            'created': created,
            'updated': updated,
            'skipped_duplicates_in_file': skipped,
            'invalid_values': len(invalid),
        })
        return Response({
            'sheet': sheet_name,
            'created': created,
            'updated': updated,
            'skipped_duplicates_in_file': skipped,
            'total_active': PharmaceuticalItem.objects.filter(is_active=True).count(),
            'invalid_values': len(invalid),
            'invalid_examples': invalid[:10],
        })
