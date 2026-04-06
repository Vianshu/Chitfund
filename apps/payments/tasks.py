import logging
from datetime import date
from celery import shared_task
from apps.payments.models import Payment

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def apply_daily_late_fees(self):
    from apps.payments.services import apply_late_fees, check_and_debar_member
    
    payments = Payment.objects.filter(
        status__in=[Payment.Status.PENDING, Payment.Status.OVERDUE],
        due_date__lt=date.today(),
        payment_type=Payment.PaymentType.INSTALLMENT
    )
    
    for payment in payments:
        try:
            apply_late_fees(payment.id)
            check_and_debar_member(payment.member_id)
        except Exception as e:
            logger.error(f"Failed to process late fees for payment {payment.id}: {str(e)}")
