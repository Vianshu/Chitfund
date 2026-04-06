import uuid
from django.db import models
from django.conf import settings
from apps.chitfunds.models import ChitFund


class Round(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIVE = 'active', 'Active'
        BIDDING = 'bidding', 'Bidding'
        COMPLETED = 'completed', 'Completed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    chit_fund = models.ForeignKey(ChitFund, on_delete=models.PROTECT, related_name='rounds')
    round_number = models.PositiveIntegerField()
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    
    bid_start_time = models.DateTimeField(null=True, blank=True)
    bid_end_time = models.DateTimeField(null=True, blank=True)
    timer_expires_at = models.DateTimeField(null=True, blank=True)
    
    winning_bid_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        null=True, blank=True, 
        on_delete=models.SET_NULL, 
        related_name='won_rounds'
    )
    
    dividend_per_member = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    manager_commission = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    net_installment = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'rounds'
        ordering = ['round_number']
        constraints = [
            models.UniqueConstraint(fields=['chit_fund', 'round_number'], name='unique_round_per_fund')
        ]
        indexes = [
            models.Index(fields=['chit_fund', 'status']),
            models.Index(fields=['status', 'timer_expires_at']),
            models.Index(fields=['winner']),
        ]

    def __str__(self):
        return f"{self.chit_fund.name} - Round {self.round_number} ({self.get_status_display()})"


class Bid(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    round = models.ForeignKey(Round, on_delete=models.CASCADE, related_name='bids')
    bidder = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='bids')
    
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_winning_bid = models.BooleanField(default=False)
    
    placed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bids'
        constraints = [
            models.UniqueConstraint(fields=['round', 'bidder'], name='unique_bid_per_user_per_round')
        ]
        indexes = [
            models.Index(fields=['round', 'amount']),
            models.Index(fields=['bidder']),
            models.Index(fields=['is_winning_bid']),
        ]

    def __str__(self):
        return f"Bid by {self.bidder.email} for {self.amount} (Round {self.round.round_number})"
