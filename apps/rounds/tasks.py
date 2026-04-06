import logging
from celery import shared_task
from django.utils import timezone
from apps.rounds.models import Round
from apps.chitfunds.models import ChitFund

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def close_expired_bidding_rounds(self):
    """
    Celery beat task scheduled to run every 1 minute.
    Checks for all active rounds where the timer has expired and invokes the closure logic.
    """
    from apps.rounds.services import close_bidding
    
    rounds = Round.objects.filter(status=Round.Status.BIDDING, timer_expires_at__lte=timezone.now())
    for rnd in rounds:
        try:
            close_bidding(rnd.id)
            logger.info(f"Successfully closed expired bidding for round {rnd.id}")
        except Exception as e:
            logger.error(f"Failed to close expired bidding for round {rnd.id}: {str(e)}")


@shared_task(bind=True, max_retries=3)
def create_round_for_fund(self, fund_id):
    """
    Idempotent task called passively when the prior round completes.
    Handles the asynchronous provisioning of the next pending round.
    """
    fund = ChitFund.objects.filter(id=fund_id).first()
    if not fund:
        logger.error(f"Cannot create round: Fund {fund_id} not found.")
        return

    # Check if a round with current_round_number already exists (Idempotency)
    round_exists = Round.objects.filter(chit_fund=fund, round_number=fund.current_round_number).exists()
    
    if not round_exists:
        try:
            Round.objects.create(
                chit_fund=fund,
                round_number=fund.current_round_number,
                status=Round.Status.PENDING
            )
            logger.info(f"Successfully created pending Round {fund.current_round_number} for fund {fund_id}")
        except Exception as e:
            logger.error(f"Failed to create round {fund.current_round_number} for fund {fund_id}: {str(e)}")
            self.retry(exc=e, countdown=60)
