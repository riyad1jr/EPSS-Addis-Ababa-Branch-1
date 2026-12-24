from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import frontend

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/auth/', include('apps.accounts.urls')),
    path('api/master-data/', include('apps.masterdata.urls')),
    path('api/refills/', include('apps.refills.urls')),
    path('api/audit/', include('apps.audit.urls')),
    path('<path:path>', frontend, name='frontend'),
    path('', frontend, name='frontend-root'),
]
