from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import (
    SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
)

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # API v1
    path('api/v1/auth/',      include('apps.accounts.urls')),
    path('api/v1/chitfunds/', include('apps.chitfunds.urls')),
    path('api/v1/rounds/',    include('apps.rounds.urls')),
    path('api/v1/payments/',  include('apps.payments.urls')),
    path('api/v1/analytics/', include('apps.analytics.urls')),

    # Swagger
    path('api/schema/',        SpectacularAPIView.as_view(),        name='schema'),
    path('api/docs/',          SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/docs/redoc/',    SpectacularRedocView.as_view(url_name='schema'),   name='redoc'),
]
