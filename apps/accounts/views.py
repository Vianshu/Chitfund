from django.utils import timezone
from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth import get_user_model
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from apps.core.responses import success_response, error_response
from apps.core.permissions import IsSuperAdmin, IsActiveMember, IsNotDebarred
from apps.accounts.models import ManagerApplication
from apps.accounts.serializers import (
    UserSerializer, RegisterSerializer, UserUpdateSerializer, AdminUserUpdateSerializer,
    DebarUserSerializer, ManagerApplicationSerializer, ManagerApplicationDecisionSerializer,
    ManagerApplicationCreateSerializer
)
from apps.accounts.services import create_manager_application, approve_manager_application, reject_manager_application

User = get_user_model()

# ================= AUTH =================

class RegisterView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return success_response(data=UserSerializer(user).data, message="Registration successful", status_code=201)

class CurrentUserView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsNotDebarred]
    serializer_class = UserUpdateSerializer
    
    def get_object(self):
        return self.request.user

    def retrieve(self, request, *args, **kwargs):
        user = self.get_object()
        return success_response(data=UserSerializer(user).data)

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = self.get_serializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(data=UserSerializer(user).data, message="Profile updated")

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        return success_response(message="Logged out successfully")


# ================= USERS (SUPER_ADMIN) =================

class UserListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = UserSerializer
    queryset = User.objects.all().order_by('-created_at')
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ['email', 'full_name', 'phone']
    filterset_fields = ['role', 'is_active', 'is_debarred']

class UserDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsSuperAdmin]
    queryset = User.objects.all()
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return AdminUserUpdateSerializer
        return UserSerializer
        
    def retrieve(self, request, *args, **kwargs):
        user = self.get_object()
        return success_response(data=UserSerializer(user).data)

    def update(self, request, *args, **kwargs):
        user = self.get_object()
        serializer = self.get_serializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(data=UserSerializer(user).data, message="User updated successfully")

class UserDeactivateView(APIView):
    permission_classes = [IsSuperAdmin]
    
    def post(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return error_response(message="User not found", status_code=404)
        user.is_active = False
        user.save(update_fields=['is_active', 'updated_at'])
        return success_response(message="User deactivated")

class UserDebarView(APIView):
    permission_classes = [IsSuperAdmin]

    def post(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
        except User.DoesNotExist:
            return error_response(message="User not found", status_code=404)
            
        serializer = DebarUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        user.is_debarred = True
        user.is_active = False
        user.debarred_at = timezone.now()
        user.debarred_reason = serializer.validated_data['debarred_reason']
        user.save(update_fields=['is_debarred', 'is_active', 'debarred_at', 'debarred_reason', 'updated_at'])
        
        return success_response(message="User debarred successfully")


# ================= MANAGER APPLICATIONS =================

class ManagerApplicationCreateView(generics.CreateAPIView):
    permission_classes = [IsActiveMember]
    serializer_class = ManagerApplicationCreateSerializer
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        app = create_manager_application(
            user=request.user,
            notes=serializer.validated_data.get('notes', '')
        )
        return success_response(
            data=ManagerApplicationSerializer(app).data, 
            message="Manager application submitted successfully", 
            status_code=201
        )

class MyManagerApplicationListView(generics.ListAPIView):
    permission_classes = [IsActiveMember]
    serializer_class = ManagerApplicationSerializer
    
    def get_queryset(self):
        return ManagerApplication.objects.filter(applicant=self.request.user).order_by('-applied_at')

class AdminManagerApplicationListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = ManagerApplicationSerializer
    queryset = ManagerApplication.objects.all().select_related('applicant').order_by('-applied_at')
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['status']
    search_fields = ['applicant__email', 'applicant__full_name']

class AdminManagerApplicationDetailView(generics.RetrieveAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = ManagerApplicationSerializer
    queryset = ManagerApplication.objects.all()

    def retrieve(self, request, *args, **kwargs):
        app = self.get_object()
        return success_response(data=self.get_serializer(app).data)

class ManagerApplicationApproveView(APIView):
    permission_classes = [IsSuperAdmin]
    
    def post(self, request, pk):
        app = approve_manager_application(pk, request.user)
        return success_response(data=ManagerApplicationSerializer(app).data, message="Application approved")

class ManagerApplicationRejectView(APIView):
    permission_classes = [IsSuperAdmin]
    
    def post(self, request, pk):
        serializer = ManagerApplicationDecisionSerializer(data=request.data, context={'action': 'reject'})
        serializer.is_valid(raise_exception=True)
        app = reject_manager_application(
            application_id=pk, 
            reviewer=request.user, 
            reason=serializer.validated_data.get('rejection_reason', '')
        )
        return success_response(data=ManagerApplicationSerializer(app).data, message="Application rejected")
