from django.utils import timezone
from rest_framework import serializers
from apps.payments.models import Payment

class PaymentSerializer(serializers.ModelSerializer):
    member_email = serializers.EmailField(source='member.email', read_only=True)
    member_name  = serializers.CharField(source='member.full_name', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'round', 'chit_fund', 'member', 'member_email', 'member_name',
            'payment_type', 'amount', 'late_fee', 'total_due', 'due_date',
            'paid_at', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = fields

class MarkPaidSerializer(serializers.Serializer):
    paid_at = serializers.DateTimeField(required=False, default=timezone.now)
