from rest_framework.permissions import BasePermission

class IsAccountOwner(BasePermission):
    """
    Object-level permission to allow only the owner of the user profile to modify it.
    """
    def has_object_permission(self, request, view, obj):
        return obj == request.user

class IsApplicantOrSuperAdmin(BasePermission):
    """
    Object-level permission to allow applicant to read their application, 
    and superadmin to read or process it.
    """
    def has_object_permission(self, request, view, obj):
        if request.user and request.user.role == 'SUPER_ADMIN':
            return True
        return obj.applicant == request.user

class IsFundManager(BasePermission):
    """
    Allows access if the user is explicitly set as the 'manager' in ChitFundMembership 
    for the specific fund in the URL kwargs. User must be active and not debarred.
    """
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active or user.is_debarred:
            return False
            
        fund_id = view.kwargs.get('fund_id') or view.kwargs.get('pk')
        if not fund_id:
            return False
            
        # Import lazily to avoid circular imports during app initialization
        from apps.chitfunds.models import ChitFundMembership
        return ChitFundMembership.objects.filter(
            user=user, 
            chit_fund_id=fund_id, 
            role='manager', 
            is_active=True
        ).exists()

class IsFundManagerOrSuperAdmin(BasePermission):
    """
    Allows SUPER_ADMIN always, or the explicit manager of the fund in the URL.
    Both must be active and not debarred.
    """
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active or user.is_debarred:
            return False
            
        if user.role == 'SUPER_ADMIN':
            return True
            
        fund_id = view.kwargs.get('fund_id') or view.kwargs.get('pk')
        if not fund_id:
            return False
            
        from apps.chitfunds.models import ChitFundMembership
        return ChitFundMembership.objects.filter(
            user=user, 
            chit_fund_id=fund_id, 
            role='manager', 
            is_active=True
        ).exists()
