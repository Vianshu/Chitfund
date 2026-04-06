from django.contrib import admin
from apps.chitfunds.models import ChitFund, ChitFundMembership

@admin.register(ChitFund)
class ChitFundAdmin(admin.ModelAdmin):
    list_display = ('name', 'status', 'chit_value', 'number_of_members', 'created_by', 'is_active', 'start_date')
    list_filter = ('status', 'is_active')
    search_fields = ('name', 'created_by__email', 'created_by__full_name')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')

@admin.register(ChitFundMembership)
class ChitFundMembershipAdmin(admin.ModelAdmin):
    list_display = ('chit_fund', 'user', 'role', 'is_active', 'joined_at')
    list_filter = ('role', 'is_active')
    search_fields = ('user__email', 'user__full_name', 'chit_fund__name')
    ordering = ('-joined_at',)
    readonly_fields = ('joined_at',)
