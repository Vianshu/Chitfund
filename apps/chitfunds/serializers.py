from decimal import Decimal
from rest_framework import serializers
from apps.chitfunds.models import ChitFund, ChitFundMembership
from apps.core.utils import calculate_monthly_installment

class ChitFundMembershipSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.full_name', read_only=True)

    class Meta:
        model = ChitFundMembership
        fields = [
            'id', 'chit_fund', 'user', 'user_email', 'user_name', 
            'role', 'is_active', 'joined_at'
        ]
        read_only_fields = ['id', 'chit_fund', 'user', 'user_email', 'user_name', 'joined_at']


class ChitFundSerializer(serializers.ModelSerializer):
    """Read-only serializer for displaying ChitFunds"""
    class Meta:
        model = ChitFund
        fields = [
            'id', 'name', 'created_by', 'chit_value', 'duration_months',
            'monthly_installment', 'manager_commission_percent', 'number_of_members',
            'current_round_number', 'status', 'is_active', 'start_date', 'end_date',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'name', 'created_by', 'chit_value', 'duration_months',
            'monthly_installment', 'manager_commission_percent', 'number_of_members',
            'current_round_number', 'status', 'is_active', 'start_date', 'end_date',
            'created_at', 'updated_at'
        ]


class ChitFundDetailSerializer(serializers.ModelSerializer):
    """Detailed read-only serializer for displaying a single ChitFund with nested info"""
    memberships = ChitFundMembershipSerializer(many=True, read_only=True)
    member_count = serializers.SerializerMethodField()
    created_by_email = serializers.EmailField(source='created_by.email', read_only=True)

    class Meta:
        model = ChitFund
        fields = [
            'id', 'name', 'created_by', 'created_by_email', 'chit_value', 'duration_months',
            'monthly_installment', 'manager_commission_percent', 'number_of_members',
            'member_count', 'current_round_number', 'status', 'is_active', 'start_date', 'end_date',
            'created_at', 'updated_at', 'memberships'
        ]
        read_only_fields = [
            'id', 'name', 'created_by', 'created_by_email', 'chit_value', 'duration_months',
            'monthly_installment', 'manager_commission_percent', 'number_of_members',
            'member_count', 'current_round_number', 'status', 'is_active', 'start_date', 'end_date',
            'created_at', 'updated_at', 'memberships'
        ]

    def get_member_count(self, obj):
        return obj.memberships.filter(is_active=True).count()


class CreateChitFundSerializer(serializers.ModelSerializer):
    """Writable serializer for creating ChitFunds"""
    class Meta:
        model = ChitFund
        fields = [
            'id', 'name', 'chit_value', 'duration_months',
            'monthly_installment', 'manager_commission_percent', 'number_of_members',
            'status', 'current_round_number', 'created_by'
        ]
        read_only_fields = [
            'id', 'status', 'current_round_number', 'created_by'
        ]

    def validate_number_of_members(self, value):
        if value < 2:
            raise serializers.ValidationError("A chit fund requires at least 2 members.")
        return value

    def validate_manager_commission_percent(self, value):
        if value < Decimal('0.00') or value > Decimal('10.00'):
            raise serializers.ValidationError("Manager commission percent must be between 0.00 and 10.00.")
        return value

    def validate(self, attrs):
        chit_value = attrs.get('chit_value')
        number_of_members = attrs.get('number_of_members')
        monthly_installment = attrs.get('monthly_installment')

        # Run financial validation matching exact calculation formula
        if chit_value is not None and number_of_members is not None and monthly_installment is not None:
            expected_installment = calculate_monthly_installment(chit_value, number_of_members)
            if monthly_installment != expected_installment:
                raise serializers.ValidationError({
                    'monthly_installment': f"Monthly installment must be exactly {expected_installment}."
                })
        
        return attrs
