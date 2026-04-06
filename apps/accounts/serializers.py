from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from apps.accounts.models import ManagerApplication

User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id', 'email', 'full_name', 'phone', 'role', 
            'is_active', 'is_debarred', 'is_approved_manager',
            'debarred_at', 'debarred_reason',
            'manager_approved_at', 'created_at'
        ]
        read_only_fields = [
            'id', 'email', 'full_name', 'phone', 'role', 
            'is_active', 'is_debarred', 'is_approved_manager',
            'debarred_at', 'debarred_reason',
            'manager_approved_at', 'created_at'
        ]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, 
        required=True, 
        validators=[validate_password]
    )
    
    class Meta:
        model = User
        fields = ['email', 'full_name', 'phone', 'password']

    def create(self, validated_data):
        user = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            full_name=validated_data['full_name'],
            phone=validated_data['phone'],
            role='MEMBER'
        )
        return user


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['full_name', 'phone']


class AdminUserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['full_name', 'phone', 'role', 'is_active', 'is_approved_manager']
        
    def validate_role(self, value):
        choices = dict(User.ROLE_CHOICES).keys()
        if value not in choices:
            raise serializers.ValidationError(f"Role must be one of {list(choices)}")
        return value


class DebarUserSerializer(serializers.Serializer):
    debarred_reason = serializers.CharField(required=True, min_length=10)


class ManagerApplicationSerializer(serializers.ModelSerializer):
    applicant_email = serializers.EmailField(source='applicant.email', read_only=True)
    applicant_name = serializers.CharField(source='applicant.full_name', read_only=True)
    
    class Meta:
        model = ManagerApplication
        fields = [
            'id', 'applicant', 'applicant_email', 'applicant_name', 'status', 
            'applied_at', 'reviewed_at', 'reviewed_by', 'rejection_reason', 
            'notes', 'payment_stats_snapshot', 'created_at'
        ]
        read_only_fields = [
            'id', 'applicant', 'applicant_email', 'applicant_name', 'status', 
            'applied_at', 'reviewed_at', 'reviewed_by', 'rejection_reason', 
            'notes', 'payment_stats_snapshot', 'created_at'
        ]


class ManagerApplicationDecisionSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True)
    rejection_reason = serializers.CharField(required=False, allow_blank=True)
    
    def validate(self, data):
        action = self.context.get('action')
        if action == 'reject':
            rejection_reason = data.get('rejection_reason', '').strip()
            if not rejection_reason:
                raise serializers.ValidationError({"rejection_reason": "Rejection reason is required when rejecting an application."})
        return data

class ManagerApplicationCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ManagerApplication
        fields = ['notes']
