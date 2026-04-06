from django.contrib import admin
from apps.payments.models import Payment

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['chit_fund', 'round', 'member', 'payment_type', 'amount', 'late_fee', 'total_due', 'status', 'due_date', 'paid_at']
    list_filter = ['status', 'payment_type']
    search_fields = ['member__email', 'chit_fund__name']
    readonly_fields = ['created_at', 'updated_at']
