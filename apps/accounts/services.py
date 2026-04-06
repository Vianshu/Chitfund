from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal
from decouple import config
from apps.accounts.models import ManagerApplication
from apps.core.exceptions import BusinessLogicError

def _calculate_user_stats(user):
    """
    Gathers the required 8 fields for payment_stats_snapshot.
    """
    from apps.chitfunds.models import ChitFundMembership
    from apps.payments.models import Payment
    from apps.analytics.models import DefaulterTag

    memberships = ChitFundMembership.objects.filter(user=user, role='member')
    total_funds = memberships.count()
    funds_completed = memberships.filter(chit_fund__status='completed').count()
    
    payments = Payment.objects.filter(member=user)
    
    late_payments_count = payments.filter(is_late=True).count()
    
    # Calculate on-time ratio
    # Consider "resolved" payments (confirmed) for ratio calculation
    confirmed_payments = payments.filter(status='confirmed')
    total_confirmed = confirmed_payments.count()
    if total_confirmed > 0:
        on_time_count = confirmed_payments.filter(is_late=False).count()
        on_time_ratio = round(on_time_count / total_confirmed, 4)
    else:
        # If they haven't made any payments, ratio is 0.0 (unproven)
        on_time_ratio = 0.0

    total_paid_agg = confirmed_payments.aggregate(total=Sum('amount_paid'))['total']
    total_paid_decimal = total_paid_agg if total_paid_agg else Decimal('0.00')

    account_age_days = (timezone.now() - user.created_at).days
    
    # Has ever been debarred check
    is_ever_debarred = (user.debarred_at is not None) or payments.filter(debarment_triggered=True).exists()
    
    active_defaulters = DefaulterTag.objects.filter(member=user, is_resolved=False).count()

    return {
        "total_funds_participated": total_funds,
        "on_time_payment_ratio": on_time_ratio,
        "total_amount_paid": str(total_paid_decimal), # Decimal as string
        "late_payments_count": late_payments_count,
        "funds_completed": funds_completed,
        "account_age_days": account_age_days,
        "is_ever_debarred": is_ever_debarred,
        "active_defaulter_tags": active_defaulters,
    }


def create_manager_application(user, notes=""):
    """
    Enforces the 7 strict eligibility checks. If successful, captures stats snapshot 
    and returns a newly created pending application.
    """
    min_ratio = config('MIN_ONTIME_PAYMENT_RATIO', default=0.90, cast=float)
    min_age_days = config('MIN_ACCOUNT_AGE_DAYS', default=180, cast=int)
    cooldown_days = config('MANAGER_REAPPLICATION_COOLDOWN_DAYS', default=30, cast=int)

    # 1. Role must be MEMBER
    if user.role != 'MEMBER':
        raise BusinessLogicError("Only regular members are eligible to apply.")

    # 2. is_debarred must be False
    if user.is_debarred:
        raise BusinessLogicError("User is debarred from the platform.")

    # 3. Manager check
    if user.is_approved_manager:
        raise BusinessLogicError("You are already an approved manager.")

    # 4. Unique constraint check (prevent spamming queries if already pending)
    if ManagerApplication.objects.filter(applicant=user, status='pending').exists():
        raise BusinessLogicError("You already have a pending manager application.")

    # 5. Reapplication cooldown check
    last_rejected = ManagerApplication.objects.filter(applicant=user, status='rejected').order_by('-reviewed_at').first()
    if last_rejected and last_rejected.reviewed_at:
        days_since_rejection = (timezone.now() - last_rejected.reviewed_at).days
        if days_since_rejection < cooldown_days:
            raise BusinessLogicError(f"You must wait {cooldown_days} days after a rejection before reapplying.")

    # 6. Calculate stats
    stats = _calculate_user_stats(user)

    # 7. No active DefaulterTags
    if stats['active_defaulter_tags'] > 0:
        raise BusinessLogicError("You have active defaulter tags that must be resolved.")

    # 8. On-time payment ratio > threshold
    if stats['on_time_payment_ratio'] < min_ratio:
        raise BusinessLogicError(f"Your on-time payment ratio ({stats['on_time_payment_ratio']*100}%) is below the required minimum of {min_ratio*100}%.")

    # 9. At least 1 completed fund
    if stats['funds_completed'] < 1:
        raise BusinessLogicError("You must have participated in at least 1 fully completed chit fund.")

    # 10. Account age
    if stats['account_age_days'] < min_age_days:
        raise BusinessLogicError(f"Your account is {stats['account_age_days']} days old. A minimum of {min_age_days} days is required.")

    # 11. No pending/overdue payments globally
    from apps.payments.models import Payment
    if Payment.objects.filter(member=user, status__in=['pending', 'overdue']).exists():
        raise BusinessLogicError("You have pending or overdue payments which block application eligibility.")

    # All checks passed. Create the application.
    application = ManagerApplication.objects.create(
        applicant=user,
        notes=notes,
        payment_stats_snapshot=stats
    )
    return application


def approve_manager_application(application_id, reviewer):
    app = ManagerApplication.objects.filter(id=application_id, status='pending').first()
    if not app:
        raise BusinessLogicError("Pending application not found.")
        
    app.status = 'approved'
    app.reviewed_by = reviewer
    app.reviewed_at = timezone.now()
    app.save()

    user = app.applicant
    user.is_approved_manager = True
    user.manager_approved_by = reviewer
    user.manager_approved_at = timezone.now()
    user.save(update_fields=['is_approved_manager', 'manager_approved_by', 'manager_approved_at', 'updated_at'])
    
    return app


def reject_manager_application(application_id, reviewer, reason):
    app = ManagerApplication.objects.filter(id=application_id, status='pending').first()
    if not app:
        raise BusinessLogicError("Pending application not found.")
        
    app.status = 'rejected'
    app.reviewed_by = reviewer
    app.reviewed_at = timezone.now()
    app.rejection_reason = reason
    app.save()
    
    return app
