import math
from decimal import Decimal

def ceil_decimal(value):
    """
    Rounds a Decimal up to the nearest integer.
    Used for all chit fund calculations like loss, dividend, and late fees.
    """
    if value is None:
        return Decimal('0.00')
    if not isinstance(value, Decimal):
        value = Decimal(str(value))
    return Decimal(math.ceil(value)).quantize(Decimal('0.01'))

def calculate_monthly_installment(chit_value, number_of_members):
    cv = Decimal(str(chit_value))
    nom = Decimal(str(number_of_members))
    return (cv / nom).quantize(Decimal('0.01'))

def calculate_loss(chit_value, winning_bid):
    cv = Decimal(str(chit_value))
    wb = Decimal(str(winning_bid))
    return (cv - wb).quantize(Decimal('0.01'))

def calculate_dividend(loss_amount, number_of_members):
    la = Decimal(str(loss_amount))
    nom = Decimal(str(number_of_members))
    div = la / nom
    return ceil_decimal(div)

def calculate_net_installment(monthly_installment, dividend):
    mi = Decimal(str(monthly_installment))
    div = Decimal(str(dividend))
    return (mi - div).quantize(Decimal('0.01'))

def calculate_late_fee(net_amount_due, late_fee_percentage):
    nad = Decimal(str(net_amount_due))
    lfp = Decimal(str(late_fee_percentage))
    fee = nad * (lfp / Decimal('100.0'))
    return ceil_decimal(fee)
