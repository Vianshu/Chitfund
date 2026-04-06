import logging
from decimal import Decimal
from django.utils import timezone
from datetime import timedelta
from decouple import config
from django.contrib.auth import get_user_model
from rest_framework.exceptions import NotFound

from apps.core.exceptions import BusinessLogicError
from apps.payments.models import Payment
from apps.chitfunds.models import ChitFundMembership

logger = logging.getLogger(__name__)

def create_payments_for_round(round_obj):
    due_days = config('PAYMENT_DUE_DAYS', default=7, cast=int)
    due_date = timezone.now().date() + timedelta(days=due_days)

    active_members = ChitFundMembership.objects.filter(
        chit_fund=round_obj.chit_fund,
        role='member',
        is_active=True
    ).select_related('user')

    for membership in active_members:
        user = membership.user
        if user == round_obj.winner:
            # Winner receives payout
            Payment.objects.get_or_create(
                round=round_obj,
                member=user,
                payment_type=Payment.PaymentType.WINNER_PAYOUT,
                defaults=dict(
                    chit_fund=round_obj.chit_fund,
                    amount=round_obj.winning_bid_amount,
                    total_due=round_obj.winning_bid_amount,
                    due_date=due_date,
                    status=Payment.Status.PENDING
                )
            )
        else:
            # Regular member pays net installment
            Payment.objects.get_or_create(
                round=round_obj,
                member=user,
                payment_type=Payment.PaymentType.INSTALLMENT,
                defaults=dict(
                    chit_fund=round_obj.chit_fund,
                    amount=round_obj.net_installment,
                    total_due=round_obj.net_installment,
                    due_date=due_date,
                    status=Payment.Status.PENDING
                )
            )


def mark_payment_paid(payment_id, actor, paid_at=None):
    payment = Payment.objects.filter(id=payment_id).first()
    if not payment:
        raise NotFound("Payment not found.")

    if actor.role != 'SUPER_ADMIN':
        is_manager = ChitFundMembership.objects.filter(
            chit_fund=payment.chit_fund,
            user=actor,
            role=ChitFundMembership.Role.MANAGER,
            is_active=True
        ).exists()
        if not is_manager:
            raise BusinessLogicError("You do not have permission to mark this payment as paid.")

    if payment.status not in [Payment.Status.PENDING, Payment.Status.OVERDUE]:
        raise BusinessLogicError("Payment is already paid or waived.")

    payment.status = Payment.Status.PAID
    payment.paid_at = paid_at or timezone.now()
    payment.save(update_fields=['status', 'paid_at', 'updated_at'])
    return payment


def apply_late_fees(payment_id):
    payment = Payment.objects.filter(id=payment_id).first()
    if not payment:
        return None

    if payment.status in [Payment.Status.PENDING, Payment.Status.OVERDUE] and payment.due_date < timezone.now().date():
        late_fee_percent = config('LATE_FEE_PERCENT', default='2.00')
        late_fee = payment.amount * Decimal(late_fee_percent) / Decimal('100')
        
        payment.late_fee += late_fee
        payment.total_due = payment.amount + payment.late_fee
        payment.status = Payment.Status.OVERDUE
        payment.save(update_fields=['late_fee', 'total_due', 'status', 'updated_at'])
        
    return payment


def check_and_debar_member(user_id):
    User = get_user_model()
    user = User.objects.filter(id=user_id).first()
    if not user:
        return None

    DEBARMENT_THRESHOLD = config('DEBARMENT_OVERDUE_COUNT', default=3, cast=int)
    
    overdue_count = Payment.objects.filter(
        member=user,
        payment_type=Payment.PaymentType.INSTALLMENT,
        status=Payment.Status.OVERDUE
    ).count()

    if overdue_count >= DEBARMENT_THRESHOLD:
        user.is_debarred = True
        user.save(update_fields=['is_debarred'])
        logger.warning(f"User {user.email} debarred: {overdue_count} overdue payments")
        
    return user
