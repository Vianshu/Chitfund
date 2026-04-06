from django.contrib import admin
from apps.accounts.models import User, ManagerApplication


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('email', 'full_name', 'role', 'is_active', 'is_debarred', 'is_approved_manager')
    search_fields = ('email', 'full_name', 'phone')
    list_filter = ('role', 'is_active', 'is_debarred', 'is_approved_manager')
    ordering = ('-created_at',)

    fieldsets = (
        (None, {'fields': ('email',)}),
        ('Personal Info', {'fields': ('full_name', 'phone')}),
        ('Permissions', {'fields': ('role', 'is_active', 'is_debarred', 'is_approved_manager', 'is_staff', 'is_superuser')}),
        ('Important dates', {'fields': ('last_login', 'created_at', 'updated_at')}),
    )

    readonly_fields = ('last_login', 'created_at', 'updated_at')

@admin.register(ManagerApplication)
class ManagerApplicationAdmin(admin.ModelAdmin):
    list_display = ('applicant', 'status', 'applied_at', 'reviewed_at')
    search_fields = ('applicant__email', 'applicant__full_name')
    list_filter = ('status',)
    ordering = ('-applied_at',)
