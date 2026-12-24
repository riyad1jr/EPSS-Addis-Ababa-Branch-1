from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import RefillTransactionViewSet, DashboardView
from .report_views import MonthlyAnalysisView, MonthlyReportExportView

router = DefaultRouter()
router.register('transactions', RefillTransactionViewSet, basename='refill-transactions')

urlpatterns = [
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('analysis/', MonthlyAnalysisView.as_view(), name='monthly-analysis'),
    path('reports/<str:fmt>/', MonthlyReportExportView.as_view(), name='monthly-report-export'),
    path('', include(router.urls)),
]
