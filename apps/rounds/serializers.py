from decimal import Decimal
from rest_framework import serializers
from apps.rounds.models import Round, Bid

class BidSerializer(serializers.ModelSerializer):
    bidder_email = serializers.EmailField(source='bidder.email', read_only=True)
    bidder_name = serializers.CharField(source='bidder.full_name', read_only=True)

    class Meta:
        model = Bid
        fields = [
            'id', 'round', 'bidder', 'bidder_email', 'bidder_name',
            'amount', 'is_winning_bid', 'placed_at'
        ]
        read_only_fields = fields


class PlaceBidSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bid
        fields = ['amount']

    def validate_amount(self, value):
        if value <= Decimal('0.00'):
            raise serializers.ValidationError("Bid amount must be greater than 0.00.")
        return value


class RoundSerializer(serializers.ModelSerializer):
    winner_email = serializers.EmailField(source='winner.email', read_only=True, allow_null=True)

    class Meta:
        model = Round
        fields = [
            'id', 'chit_fund', 'round_number', 'status', 'bid_start_time', 'bid_end_time',
            'timer_expires_at', 'winning_bid_amount', 'winner', 'winner_email',
            'dividend_per_member', 'manager_commission', 'net_installment', 
            'created_at', 'updated_at'
        ]
        read_only_fields = fields


class RoundDetailSerializer(RoundSerializer):
    bids = BidSerializer(many=True, read_only=True)
    bid_count = serializers.SerializerMethodField()
    winning_bid = serializers.SerializerMethodField()

    class Meta(RoundSerializer.Meta):
        fields = RoundSerializer.Meta.fields + ['bids', 'bid_count', 'winning_bid']
        read_only_fields = fields

    def get_bid_count(self, obj):
        return obj.bids.count()

    def get_winning_bid(self, obj):
        winning_bid = obj.bids.filter(is_winning_bid=True).first()
        if winning_bid:
            return BidSerializer(winning_bid).data
        return None
