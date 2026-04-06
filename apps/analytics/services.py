from decimal import Decimal
from django.db.models import Sum, Count, Avg, Q
from django.db.models.functions import TruncMonth
from django.contrib.auth import get_user_model
from rest_framework.exceptions import NotFound

from apps.chitfunds.models import ChitFund, ChitFundMembership
from apps.rounds.models import Round
from apps.payments.models import Payment

def get_fund_dashboard(fund_id):
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found")

    payment_stats = Payment.objects.filter(chit_fund=fund).aggregate(
        total_collected=Sum('amount', filter=Q(status='paid', payment_type=Payment.PaymentType.INSTALLMENT)),
        total_pending=Sum('total_due', filter=Q(status='pending', payment_type=Payment.PaymentType.INSTALLMENT)),
        total_overdue=Sum('total_due', filter=Q(status='overdue', payment_type=Payment.PaymentType.INSTALLMENT)),
        total_late_fees_collected=Sum('late_fee', filter=Q(status='paid')),
        pending_count=Count('id', filter=Q(status='pending')),
        overdue_count=Count('id', filter=Q(status='overdue')),
    )

    round_stats = Round.objects.filter(chit_fund=fund).aggregate(
        total_rounds=Count('id'),
        completed_rounds=Count('id', filter=Q(status=Round.Status.COMPLETED)),
        avg_winning_bid=Avg('winning_bid_amount', filter=Q(status=Round.Status.COMPLETED)),
        total_manager_commission=Sum('manager_commission', filter=Q(status=Round.Status.COMPLETED)),
    )

    active_round = Round.objects.filter(
        chit_fund=fund, status__in=[Round.Status.ACTIVE, Round.Status.BIDDING]
    ).first()

    member_count = ChitFundMembership.objects.filter(
        chit_fund=fund, role=ChitFundMembership.Role.MEMBER, is_active=True
    ).count()

    return {
        'fund_id': str(fund.id),
        'fund_name': fund.name,
        'status': fund.status,
        'chit_value': fund.chit_value,
        'duration_months': fund.duration_months,
        'number_of_members': fund.number_of_members,
        'member_count': member_count,
        'current_round_number': fund.current_round_number,
        'active_round': {
            'id': str(active_round.id),
            'round_number': active_round.round_number,
            'status': active_round.status,
            'timer_expires_at': active_round.timer_expires_at,
        } if active_round else None,
        'payment_stats': {
            'total_collected': payment_stats['total_collected'] or Decimal('0.00'),
            'total_pending': payment_stats['total_pending'] or Decimal('0.00'),
            'total_overdue': payment_stats['total_overdue'] or Decimal('0.00'),
            'total_late_fees_collected': payment_stats['total_late_fees_collected'] or Decimal('0.00'),
            'pending_count': payment_stats['pending_count'] or 0,
            'overdue_count': payment_stats['overdue_count'] or 0,
        },
        'round_stats': {
            'total_rounds': round_stats['total_rounds'] or 0,
            'completed_rounds': round_stats['completed_rounds'] or 0,
            'avg_winning_bid': round_stats['avg_winning_bid'] or Decimal('0.00'),
            'total_manager_commission': round_stats['total_manager_commission'] or Decimal('0.00'),
        },
    }

def get_member_summary(fund_id, user_id):
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found")
        
    User = get_user_model()
    user = User.objects.filter(id=user_id).first()
    if not user:
        raise NotFound("User not found")

    stats = Payment.objects.filter(
        chit_fund=fund,
        member=user,
        payment_type=Payment.PaymentType.INSTALLMENT
    ).aggregate(
        total_paid=Sum('amount', filter=Q(status='paid')),
        total_pending=Sum('total_due', filter=Q(status='pending')),
        total_overdue=Sum('total_due', filter=Q(status='overdue')),
        total_late_fees=Sum('late_fee'),
        paid_count=Count('id', filter=Q(status='paid')),
        pending_count=Count('id', filter=Q(status='pending')),
        overdue_count=Count('id', filter=Q(status='overdue')),
    )

    won_round = Round.objects.filter(
        chit_fund=fund, winner=user
    ).first()

    return {
        'fund_id': str(fund.id),
        'member_id': str(user.id),
        'member_email': user.email,
        'installment_stats': {
            'total_paid': stats['total_paid'] or Decimal('0.00'),
            'total_pending': stats['total_pending'] or Decimal('0.00'),
            'total_overdue': stats['total_overdue'] or Decimal('0.00'),
            'total_late_fees': stats['total_late_fees'] or Decimal('0.00'),
            'paid_count': stats['paid_count'] or 0,
            'pending_count': stats['pending_count'] or 0,
            'overdue_count': stats['overdue_count'] or 0,
        },
        'has_won': won_round is not None,
        'won_round_number': won_round.round_number if won_round else None,
        'payout_amount': won_round.winning_bid_amount if won_round else None,
        'is_debarred': user.is_debarred,
    }

def get_admin_overview():
    User = get_user_model()

    fund_stats = ChitFund.objects.aggregate(
        total_funds=Count('id'),
        active_funds=Count('id', filter=Q(status=ChitFund.Status.ACTIVE)),
        completed_funds=Count('id', filter=Q(status=ChitFund.Status.COMPLETED)),
        draft_funds=Count('id', filter=Q(status=ChitFund.Status.DRAFT)),
        open_funds=Count('id', filter=Q(status=ChitFund.Status.OPEN)),
    )

    payment_stats = Payment.objects.aggregate(
        total_collected=Sum('amount', filter=Q(status='paid', payment_type=Payment.PaymentType.INSTALLMENT)),
        total_overdue=Sum('total_due', filter=Q(status='overdue')),
        total_late_fees=Sum('late_fee', filter=Q(status='paid')),
        overdue_count=Count('id', filter=Q(status='overdue')),
    )

    user_stats = User.objects.aggregate(
        total_users=Count('id'),
        active_users=Count('id', filter=Q(is_active=True, is_debarred=False)),
        debarred_users=Count('id', filter=Q(is_debarred=True)),
        approved_managers=Count('id', filter=Q(is_approved_manager=True)),
    )

    return {
        'fund_stats': fund_stats,
        'payment_stats': {
            'total_collected': payment_stats['total_collected'] or Decimal('0.00'),
            'total_overdue': payment_stats['total_overdue'] or Decimal('0.00'),
            'total_late_fees': payment_stats['total_late_fees'] or Decimal('0.00'),
            'overdue_count': payment_stats['overdue_count'] or 0,
        },
        'user_stats': user_stats,
    }

def get_monthly_trend(fund_id):
    trend = Payment.objects.filter(
        chit_fund_id=fund_id,
        status='paid',
        payment_type=Payment.PaymentType.INSTALLMENT
    ).annotate(
        month=TruncMonth('paid_at')
    ).values('month').annotate(
        total_collected=Sum('amount'),
        payment_count=Count('id')
    ).order_by('month')

    return list(trend)
