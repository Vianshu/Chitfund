import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.chitfunds.models import ChitFund
from apps.rounds.models import Round

class Payment(models.Model):
    class PaymentType(models.TextChoices):
        INSTALLMENT   = 'installment',    'Installment'
        WINNER_PAYOUT = 'winner_payout',  'Winner Payout'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PAID    = 'paid',    'Paid'
        OVERDUE = 'overdue', 'Overdue'
        WAIVED  = 'waived',  'Waived'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    round = models.ForeignKey(Round, on_delete=models.PROTECT, related_name='payments')
    chit_fund = models.ForeignKey(ChitFund, on_delete=models.PROTECT, related_name='payments')
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='payments')
    
    payment_type = models.CharField(max_length=20, choices=PaymentType.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    late_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_due = models.DecimalField(max_digits=12, decimal_places=2)
    
    due_date = models.DateField()
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'payments'
        constraints = [
            models.UniqueConstraint(
                fields=['round', 'member', 'payment_type'],
                name='unique_payment_per_member_per_round_per_type'
            )
        ]
        indexes = [
            models.Index(fields=['chit_fund', 'status']),
            models.Index(fields=['member', 'status']),
            models.Index(fields=['due_date', 'status']),
            models.Index(fields=['round']),
        ]

    def __str__(self):
        return f"{self.payment_type} - {self.member.email} - {self.status}"
