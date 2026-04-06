from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException
from django.core.exceptions import ValidationError as DjangoValidationError
from apps.core.responses import error_response

class BusinessLogicError(APIException):
    status_code = 400
    default_detail = "A business logic constraint was violated."
    default_code = "business_logic_error"

def custom_exception_handler(exc, context):
    """
    Custom exception handler focusing on returning a uniform {success, message, data, errors} payload.
    Catches DRF APIExceptions and standard Django ValidationErrors.
    """
    # Call REST framework's default exception handler to get the standard error response.
    response = exception_handler(exc, context)

    # Convert standard Django ValidationErrors to DRF's format
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, 'message_dict'):
            errors = exc.message_dict
        else:
            errors = {'non_field_errors': exc.messages}
        return error_response(message="Validation Error", errors=errors, status_code=400)

    if response is not None:
        # Default DRF exception
        errors = response.data
        message = "An error occurred"
        if isinstance(errors, dict) and "detail" in errors:
            message = errors.pop("detail")
            if not errors:
                errors = None
        
        # In case the exception comes from bad auth, clarify message
        if response.status_code == 401:
            message = str(exc)
        if response.status_code == 403:
            message = str(exc)

        # Re-pack into our standardized format
        response.data = {
            "success": False,
            "message": message,
            "data": None,
            "errors": errors
        }

    return response
