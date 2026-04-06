from django.urls import path
from apps.payments import views

urlpatterns = [
    path('', views.PaymentListView.as_view(), name='payment_list'),
    path('<uuid:pk>/', views.PaymentDetailView.as_view(), name='payment_detail'),
    path('<uuid:pk>/mark-paid/', views.MarkPaymentPaidView.as_view(), name='payment_mark_paid'),
]
