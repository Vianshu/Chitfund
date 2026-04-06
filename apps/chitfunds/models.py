import uuid
from django.db import models
from django.conf import settings

class ChitFund(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        OPEN = 'open', 'Open'
        ACTIVE = 'active', 'Active'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_chit_funds')
    
    chit_value = models.DecimalField(max_digits=12, decimal_places=2)
    duration_months = models.PositiveIntegerField()
    monthly_installment = models.DecimalField(max_digits=12, decimal_places=2)
    manager_commission_percent = models.DecimalField(max_digits=5, decimal_places=2, default='5.00')
    number_of_members = models.PositiveIntegerField()
    current_round_number = models.PositiveIntegerField(default=0)
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    is_active = models.BooleanField(default=True)
    
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'chit_funds'
        indexes = [
            models.Index(fields=['status', 'is_active']),
            models.Index(fields=['created_by']),
            models.Index(fields=['start_date']),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class ChitFundMembership(models.Model):
    class Role(models.TextChoices):
        MANAGER = 'manager', 'Manager'
        MEMBER = 'member', 'Member'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    chit_fund = models.ForeignKey(ChitFund, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='chit_fund_memberships')
    
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    is_active = models.BooleanField(default=True)
    
    joined_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'chit_fund_memberships'
        constraints = [
            models.UniqueConstraint(fields=['chit_fund', 'user'], name='unique_membership_per_user_per_fund')
        ]
        indexes = [
            models.Index(fields=['user', 'role']),
            models.Index(fields=['chit_fund', 'role']),
            models.Index(fields=['is_active']),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.chit_fund.name} ({self.get_role_display()})"
