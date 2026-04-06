from django.urls import path
from apps.analytics import views

urlpatterns = [
    path('funds/<uuid:fund_id>/dashboard/', views.FundDashboardView.as_view(), name='fund_dashboard'),
    path('funds/<uuid:fund_id>/members/<uuid:user_id>/summary/', views.MemberSummaryView.as_view(), name='member_summary'),
    path('funds/<uuid:fund_id>/trends/monthly/', views.MonthlyTrendView.as_view(), name='monthly_trend'),
    path('admin/overview/', views.AdminOverviewView.as_view(), name='admin_overview'),
]
