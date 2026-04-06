from django.utils import timezone
from rest_framework.exceptions import NotFound
from apps.core.exceptions import BusinessLogicError
from apps.core.utils import calculate_monthly_installment
from apps.chitfunds.models import ChitFund, ChitFundMembership


def _is_fund_manager_or_admin(fund, actor):
    if actor.role == 'SUPER_ADMIN':
        return True
    return ChitFundMembership.objects.filter(
        chit_fund=fund,
        user=actor,
        role=ChitFundMembership.Role.MANAGER,
        is_active=True
    ).exists()


def create_chit_fund(user, validated_data):
    """
    Creates a new draft chit fund. Assumes user authorization checks and schema validation 
    are already bounded, focusing primarily on financial integrity and membership assignment.
    """
    if user.role != 'SUPER_ADMIN' and not user.is_approved_manager:
        raise BusinessLogicError("Only super admins or approved managers can create chit funds.")

    chit_value = validated_data['chit_value']
    number_of_members = validated_data['number_of_members']
    
    fund = ChitFund.objects.create(
        name=validated_data['name'],
        chit_value=chit_value,
        number_of_members=number_of_members,
        monthly_installment=calculate_monthly_installment(chit_value, number_of_members),
        duration_months=validated_data['duration_months'],
        manager_commission_percent=validated_data.get('manager_commission_percent', '5.00'),
        created_by=user,
        status=ChitFund.Status.DRAFT,
    )
    
    if user.role == 'MEMBER':
        ChitFundMembership.objects.create(
            chit_fund=fund,
            user=user,
            role=ChitFundMembership.Role.MANAGER
        )
        
    return fund


def join_fund(fund_id, user):
    """
    Allows a user to join an open fund. Ensures capacity limits and role separation rules.
    """
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found.")
        
    if fund.status != ChitFund.Status.OPEN:
        raise BusinessLogicError("You can only join open chit funds.")
        
    existing_membership = ChitFundMembership.objects.filter(chit_fund=fund, user=user).first()
    if existing_membership:
        raise BusinessLogicError("You are already a member of this chit fund.")

    if ChitFundMembership.objects.filter(
        chit_fund=fund, user=user, role=ChitFundMembership.Role.MANAGER
    ).exists():
        raise BusinessLogicError("The fund manager cannot join as a member.")

    active_members_count = ChitFundMembership.objects.filter(
        chit_fund=fund, 
        role=ChitFundMembership.Role.MEMBER, 
        is_active=True
    ).count()
    
    if active_members_count >= fund.number_of_members:
        raise BusinessLogicError("This chit fund has already reached maximum capacity.")
        
    membership = ChitFundMembership.objects.create(
        chit_fund=fund,
        user=user,
        role=ChitFundMembership.Role.MEMBER
    )
    return membership


def publish_fund(fund_id, actor):
    """
    Transitions a fund from draft to open, allowing members to join.
    """
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found.")
        
    if not _is_fund_manager_or_admin(fund, actor):
        raise BusinessLogicError("You do not have permission to publish this fund.")
        
    if fund.status != ChitFund.Status.DRAFT:
        raise BusinessLogicError("Only draft funds can be published.")
        
    fund.status = ChitFund.Status.OPEN
    fund.save(update_fields=['status', 'updated_at'])
    return fund


def start_fund(fund_id, actor):
    """
    Transitions a fund from open to active, beginning the first round.
    Requires exactly the required number of members.
    """
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found.")
        
    if not _is_fund_manager_or_admin(fund, actor):
        raise BusinessLogicError("You do not have permission to start this fund.")
        
    if fund.status != ChitFund.Status.OPEN:
        raise BusinessLogicError("Only open funds can be started.")
        
    active_members_count = ChitFundMembership.objects.filter(
        chit_fund=fund, 
        role=ChitFundMembership.Role.MEMBER, 
        is_active=True
    ).count()
    
    if active_members_count != fund.number_of_members:
        raise BusinessLogicError(f"Fund member count ({active_members_count}) does not match the required capacity ({fund.number_of_members}).")
        
    fund.status = ChitFund.Status.ACTIVE
    fund.start_date = timezone.now().date()
    fund.current_round_number = 1
    fund.save(update_fields=['status', 'start_date', 'current_round_number', 'updated_at'])

    # Trigger asynchronous creation of the first round
    from apps.rounds.tasks import create_round_for_fund
    create_round_for_fund.delay(str(fund.id))

    return fund


def cancel_fund(fund_id, actor):
    """
    Emergency override to cancel a fund.
    """
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found.")
        
    if actor.role != 'SUPER_ADMIN':
        raise BusinessLogicError("Only Super Admins can cancel a fund.")
        
    if fund.status in [ChitFund.Status.COMPLETED, ChitFund.Status.CANCELLED]:
        raise BusinessLogicError(f"Cannot cancel a fund that is already {fund.get_status_display().lower()}.")
        
    fund.status = ChitFund.Status.CANCELLED
    fund.is_active = False
    fund.save(update_fields=['status', 'is_active', 'updated_at'])
    return fund


def remove_member(fund_id, member_user_id, actor):
    """
    Soft deletes an active membership. Only viable during pre-launch stages.
    """
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        raise NotFound("Chit fund not found.")
        
    if not _is_fund_manager_or_admin(fund, actor):
        raise BusinessLogicError("You do not have permission to remove members from this fund.")
        
    if fund.status not in [ChitFund.Status.DRAFT, ChitFund.Status.OPEN]:
        raise BusinessLogicError("Members can only be removed while the fund is in draft or open states.")
        
    membership = ChitFundMembership.objects.filter(
        chit_fund=fund, 
        user_id=member_user_id, 
        is_active=True
    ).first()
    
    if not membership:
        raise NotFound("Active membership not found.")
        
    if membership.role == ChitFundMembership.Role.MANAGER:
        raise BusinessLogicError("Cannot remove a manager role membership.")
        
    membership.is_active = False
    membership.save(update_fields=['is_active'])
    return membership
