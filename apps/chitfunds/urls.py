from django.urls import path
from apps.chitfunds import views

urlpatterns = [
    # BASE CRUD
    path('', views.ChitFundListView.as_view(), name='chitfund_list'),
    path('create/', views.ChitFundCreateView.as_view(), name='chitfund_create'),
    path('<uuid:pk>/', views.ChitFundDetailView.as_view(), name='chitfund_detail'),
    
    # ACTIONS / TRANSITIONS
    path('<uuid:pk>/join/', views.JoinFundView.as_view(), name='chitfund_join'),
    path('<uuid:pk>/publish/', views.PublishFundView.as_view(), name='chitfund_publish'),
    path('<uuid:pk>/start/', views.StartFundView.as_view(), name='chitfund_start'),
    path('<uuid:pk>/cancel/', views.CancelFundView.as_view(), name='chitfund_cancel'),
    
    # MEMBERSHIP
    path('<uuid:pk>/members/<uuid:uid>/', views.RemoveMemberView.as_view(), name='chitfund_remove_member'),
]
