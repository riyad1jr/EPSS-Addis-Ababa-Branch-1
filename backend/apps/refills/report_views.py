from datetime import datetime

from django.http import HttpResponse
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.utils import log_audit
from .analysis import build_monthly_analysis
from .reports import generate_monthly_xlsx, generate_monthly_pdf
from .views import parse_month


class MonthlyAnalysisView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        month = request.query_params.get('month')
        if not month:
            month = datetime.now().strftime('%Y-%m')
        if not parse_month(month):
            return Response({'detail': 'Provide month as YYYY-MM.'}, status=400)
        try:
            data = build_monthly_analysis(month)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)

        # Optional item filter for focused analysis view
        item_id = request.query_params.get('item_id')
        if item_id:
            data['item_level_analysis'] = [
                x for x in data['item_level_analysis'] if x['item_code'] == item_id or str(x.get('id')) == str(item_id)
            ]
        return Response(data)


class MonthlyReportExportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, fmt):
        month = request.query_params.get('month')
        if not month:
            month = datetime.now().strftime('%Y-%m')
        if not parse_month(month):
            return Response({'detail': 'Provide month as YYYY-MM.'}, status=400)
        fmt = fmt.lower()
        filename = f'EPSS_AA01_Refill_Report_{month}'
        log_audit(request, 'REPORT_EXPORTED', 'MonthlyReport', month, {'format': fmt, 'month': month})
        if fmt == 'xlsx':
            wb = generate_monthly_xlsx(month)
            resp = HttpResponse(
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            resp['Content-Disposition'] = f'attachment; filename="{filename}.xlsx"'
            wb.save(resp)
            return resp
        if fmt == 'pdf':
            content = generate_monthly_pdf(month)
            resp = HttpResponse(content, content_type='application/pdf')
            resp['Content-Disposition'] = f'attachment; filename="{filename}.pdf"'
            return resp
        return Response({'detail': 'Supported formats: xlsx, pdf.'}, status=400)
