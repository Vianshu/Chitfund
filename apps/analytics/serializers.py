from rest_framework import serializers

class ActiveRoundSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    round_number = serializers.IntegerField()
    status = serializers.CharField()
    timer_expires_at = serializers.DateTimeField(allow_null=True)


class PaymentStatsSerializer(serializers.Serializer):
    total_collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_pending = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_overdue = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_late_fees_collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    pending_count = serializers.IntegerField()
    overdue_count = serializers.IntegerField()


class RoundStatsSerializer(serializers.Serializer):
    total_rounds = serializers.IntegerField()
    completed_rounds = serializers.IntegerField()
    avg_winning_bid = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_manager_commission = serializers.DecimalField(max_digits=14, decimal_places=2)


class FundDashboardSerializer(serializers.Serializer):
    fund_id = serializers.UUIDField()
    fund_name = serializers.CharField()
    status = serializers.CharField()
    chit_value = serializers.DecimalField(max_digits=12, decimal_places=2)
    duration_months = serializers.IntegerField()
    number_of_members = serializers.IntegerField()
    member_count = serializers.IntegerField()
    current_round_number = serializers.IntegerField()
    active_round = ActiveRoundSerializer(allow_null=True)
    payment_stats = PaymentStatsSerializer()
    round_stats = RoundStatsSerializer()


class InstallmentStatsSerializer(serializers.Serializer):
    total_paid = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_pending = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_overdue = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_late_fees = serializers.DecimalField(max_digits=14, decimal_places=2)
    paid_count = serializers.IntegerField()
    pending_count = serializers.IntegerField()
    overdue_count = serializers.IntegerField()


class MemberSummarySerializer(serializers.Serializer):
    fund_id = serializers.UUIDField()
    member_id = serializers.UUIDField()
    member_email = serializers.EmailField()
    installment_stats = InstallmentStatsSerializer()
    has_won = serializers.BooleanField()
    won_round_number = serializers.IntegerField(allow_null=True)
    payout_amount = serializers.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    is_debarred = serializers.BooleanField()


class MonthlyTrendSerializer(serializers.Serializer):
    month = serializers.DateTimeField()
    total_collected = serializers.DecimalField(max_digits=14, decimal_places=2)
    payment_count = serializers.IntegerField()
