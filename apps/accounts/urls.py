from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.accounts import views

urlpatterns = [
    # AUTHENTICATION
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/logout/', views.LogoutView.as_view(), name='logout'),
    path('auth/me/', views.CurrentUserView.as_view(), name='current_user'),

    # USERS (SUPER_ADMIN)
    path('users/', views.UserListView.as_view(), name='user_list'),
    path('users/<uuid:pk>/', views.UserDetailView.as_view(), name='user_detail'),
    path('users/<uuid:pk>/deactivate/', views.UserDeactivateView.as_view(), name='user_deactivate'),
    path('users/<uuid:pk>/debar/', views.UserDebarView.as_view(), name='user_debar'),

    # MANAGER APPLICATIONS
    path('applications/manager/', views.AdminManagerApplicationListView.as_view(), name='manager_application_root'),
    path('applications/manager/create/', views.ManagerApplicationCreateView.as_view(), name='manager_application_create'),
    path('applications/manager/my/', views.MyManagerApplicationListView.as_view(), name='manager_application_my_list'),
    path('applications/manager/<uuid:pk>/', views.AdminManagerApplicationDetailView.as_view(), name='manager_application_admin_detail'),
    path('applications/manager/<uuid:pk>/approve/', views.ManagerApplicationApproveView.as_view(), name='manager_application_approve'),
    path('applications/manager/<uuid:pk>/reject/', views.ManagerApplicationRejectView.as_view(), name='manager_application_reject'),
]
