import random
from decimal import Decimal
from django.utils import timezone
from django.db import transaction
from decouple import config
from datetime import timedelta
from django.contrib.auth import get_user_model
from rest_framework.exceptions import NotFound
from apps.core.exceptions import BusinessLogicError
from apps.rounds.models import Round, Bid
from apps.chitfunds.models import ChitFundMembership
from apps.core.utils import calculate_loss, calculate_dividend, calculate_net_installment


def _is_fund_manager_or_admin(fund, actor):
    if actor.role == 'SUPER_ADMIN':
        return True
    return ChitFundMembership.objects.filter(
        chit_fund=fund, user=actor,
        role=ChitFundMembership.Role.MANAGER, is_active=True
    ).exists()


def _get_eligible_bidders(round_obj):
    """Users who are active members and have NOT yet won any round in this fund."""
    User = get_user_model()
    past_winner_ids = Round.objects.filter(
        chit_fund=round_obj.chit_fund, winner__isnull=False
    ).values_list('winner_id', flat=True)
    return User.objects.filter(
        chit_fund_memberships__chit_fund=round_obj.chit_fund,
        chit_fund_memberships__role=ChitFundMembership.Role.MEMBER,
        chit_fund_memberships__is_active=True
    ).exclude(id__in=past_winner_ids)


def activate_round(round_id, actor):
    rnd = Round.objects.filter(id=round_id).select_related('chit_fund').first()
    if not rnd:
        raise NotFound("Round not found.")
    if not _is_fund_manager_or_admin(rnd.chit_fund, actor):
        raise BusinessLogicError("No permission to activate this round.")
    if rnd.status != Round.Status.PENDING:
        raise BusinessLogicError("Only pending rounds can be activated.")
    if rnd.round_number > 1:
        prev = Round.objects.filter(
            chit_fund=rnd.chit_fund, round_number=rnd.round_number - 1
        ).first()
        if not prev or prev.status != Round.Status.COMPLETED:
            raise BusinessLogicError("Previous round must be completed before activating this round.")
    rnd.status = Round.Status.ACTIVE
    rnd.save(update_fields=['status', 'updated_at'])
    return rnd


def open_bidding(round_id, actor):
    rnd = Round.objects.filter(id=round_id).select_related('chit_fund').first()
    if not rnd:
        raise NotFound("Round not found.")
    if not _is_fund_manager_or_admin(rnd.chit_fund, actor):
        raise BusinessLogicError("No permission to open bidding.")
    if rnd.status != Round.Status.ACTIVE:
        raise BusinessLogicError("Only active rounds can be opened for bidding.")
    
    bid_window = config('BID_WINDOW_MINUTES', default=60, cast=int)
    now = timezone.now()
    rnd.status = Round.Status.BIDDING
    rnd.bid_start_time = now
    rnd.timer_expires_at = now + timedelta(minutes=bid_window)
    rnd.save(update_fields=['status', 'bid_start_time', 'timer_expires_at', 'updated_at'])
    return rnd


def place_bid(round_id, user, validated_data):
    """
    Validates and places a bid for an active member.
    """
    amount = validated_data['amount']
    
    rnd = Round.objects.filter(id=round_id).select_related('chit_fund').first()
    if not rnd:
        raise NotFound("Round not found.")
        
    if rnd.status != Round.Status.BIDDING:
        raise BusinessLogicError("Cannot place a bid in a round that is not actively bidding.")

    if rnd.timer_expires_at and timezone.now() > rnd.timer_expires_at:
        raise BusinessLogicError("The bidding window for this round has closed.")
        
    # Verify the user is an active member of this round's chit fund
    membership = ChitFundMembership.objects.filter(
        chit_fund=rnd.chit_fund,
        user=user,
        is_active=True
    ).first()
    
    if not membership:
        raise BusinessLogicError("You must be an active member of this chit fund to bid.")

    # Bid amount constraints
    if amount <= Decimal('0.00'):
        raise BusinessLogicError("Bid amount must be strictly greater than 0.")
        
    if amount >= rnd.chit_fund.chit_value:
        raise BusinessLogicError("Bid amount must be strictly less than the total chit value. The winner must take a loss.")

    # Each member can only win a single round in a given fund
    has_won_previously = Round.objects.filter(
        chit_fund=rnd.chit_fund,
        winner=user,
        status__in=[Round.Status.COMPLETED]
    ).exists()
    
    if has_won_previously:
        raise BusinessLogicError("You have already won a previous round in this chit fund.")

    if Bid.objects.filter(round=rnd, bidder=user).exists():
        raise BusinessLogicError("You have already placed a bid in this round.")

    bid = Bid.objects.create(
        round=rnd,
        bidder=user,
        amount=amount
    )
    return bid


def close_bidding(round_id):
    """
    Core functional block for calculating results once bidding closes and advancing the fund.
    """
    # Import locally to avoid circular dependencies with tasks
    from apps.rounds.tasks import create_round_for_fund
    
    with transaction.atomic():
        rnd = Round.objects.select_for_update().select_related('chit_fund').filter(id=round_id).first()
        if not rnd:
            return None
            
        if rnd.status != Round.Status.BIDDING:
            return None

        # Sort ascending so the LOWEST bid amount wins
        winning_bid = rnd.bids.order_by('amount', 'placed_at').first()
        
        if not winning_bid:
            eligible = _get_eligible_bidders(rnd)
            if not eligible.exists():
                return None
            winner_user = random.choice(list(eligible))
            winning_bid_amount = rnd.chit_fund.chit_value
        else:
            winner_user = winning_bid.bidder
            winning_bid_amount = winning_bid.amount
            winning_bid.is_winning_bid = True
            winning_bid.save(update_fields=['is_winning_bid'])
            
        chit_value = rnd.chit_fund.chit_value
        
        loss_amount = calculate_loss(chit_value, winning_bid_amount)
        dividend_per_member = calculate_dividend(loss_amount, rnd.chit_fund.number_of_members)
        net_installment = calculate_net_installment(rnd.chit_fund.monthly_installment, dividend_per_member)
        manager_commission = chit_value * (rnd.chit_fund.manager_commission_percent / Decimal('100'))

        rnd.winner = winner_user
        rnd.winning_bid_amount = winning_bid_amount
        rnd.manager_commission = manager_commission
        rnd.dividend_per_member = dividend_per_member
        rnd.net_installment = net_installment
        rnd.status = Round.Status.COMPLETED
        rnd.bid_end_time = timezone.now()
        rnd.save(update_fields=[
            'status', 'winner', 'winning_bid_amount', 'manager_commission',
            'dividend_per_member', 'net_installment', 'bid_end_time', 'updated_at'
        ])
        
        from apps.payments.services import create_payments_for_round
        create_payments_for_round(rnd)
        
        # Advance the overarching fund state
        chit_fund = rnd.chit_fund
        if rnd.round_number < chit_fund.duration_months:
            chit_fund.current_round_number += 1
            chit_fund.save(update_fields=['current_round_number', 'updated_at'])
            transaction.on_commit(lambda: create_round_for_fund.delay(chit_fund.id))
        else:
            chit_fund.status = 'completed'
            chit_fund.is_active = False
            chit_fund.end_date = timezone.now().date()
            chit_fund.save(update_fields=['status', 'is_active', 'end_date', 'updated_at'])
            
    return rnd
