from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import PharmaceuticalItemViewSet, MasterDataImportView

router = DefaultRouter()
router.register('items', PharmaceuticalItemViewSet, basename='master-items')

urlpatterns = [
    path('import/', MasterDataImportView.as_view(), name='master-import'),
    path('', include(router.urls)),
]
