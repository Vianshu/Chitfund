from rest_framework.permissions import BasePermission

class IsSuperAdmin(BasePermission):
    """
    Allows access only to super admin users.
    """
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == 'SUPER_ADMIN' and user.is_active and not user.is_debarred)

class IsSystemAnalyst(BasePermission):
    """
    Allows access to platform-wide system analysts.
    """
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated
            and user.role == 'ANALYST'
            and user.is_active
            and not user.is_debarred
        )

class IsActiveMember(BasePermission):
    """
    Allows access only to regular members who are not debarred.
    """
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and 
            user.is_authenticated and 
            user.role == 'MEMBER' and 
            user.is_active and 
            not user.is_debarred
        )

class IsApprovedManager(BasePermission):
    """
    Allows access only to members who have been approved to manager funds.
    """
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and 
            user.is_authenticated and 
            user.role == 'MEMBER' and 
            user.is_active and
            not user.is_debarred and
            user.is_approved_manager
        )

class IsSuperAdminOrAnalyst(BasePermission):
    """
    Allows access if role in ('SUPER_ADMIN', 'ANALYST') AND is_active AND not is_debarred.
    """
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and 
            user.is_authenticated and 
            user.role in ('SUPER_ADMIN', 'ANALYST') and 
            user.is_active and 
            not user.is_debarred
        )

class IsSuperAdminOrApprovedMember(BasePermission):
    """
    Allows SUPER_ADMIN always, or MEMBER with is_approved_manager=True.
    """
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active or user.is_debarred:
            return False
        
        if user.role == 'SUPER_ADMIN':
            return True
        elif user.role == 'MEMBER' and user.is_approved_manager:
            return True
        return False

class IsNotDebarred(BasePermission):
    """
    Global check: If a user is debarred or inactive, completely deny access.
    """
    message = "Your account has been debarred or deactivated."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return not request.user.is_debarred and request.user.is_active


class IsFundManagerOrSuperAdmin(BasePermission):
    """
    Allows access to SUPER_ADMIN users or approved managers.
    Object-level fund manager checks are done in services.
    """
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active or user.is_debarred:
            return False
        if user.role == 'SUPER_ADMIN':
            return True
        return user.role == 'MEMBER' and user.is_approved_manager
