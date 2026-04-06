from django.contrib import admin
from apps.rounds.models import Round, Bid

@admin.register(Round)
class RoundAdmin(admin.ModelAdmin):
    list_display = ['chit_fund', 'round_number', 'status', 'winner', 'winning_bid_amount', 'timer_expires_at']
    list_filter = ['status']
    search_fields = ['chit_fund__name']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    list_display = ['round', 'bidder', 'amount', 'is_winning_bid', 'placed_at']
    list_filter = ['is_winning_bid']
    search_fields = ['bidder__email']
    readonly_fields = ['placed_at']
