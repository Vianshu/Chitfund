from rest_framework.response import Response

def success_response(data=None, message="Success", status_code=200):
    """
    Standardized success response format.
    """
    return Response(
        {
            "success": True,
            "message": message,
            "data": data,
            "errors": None
        },
        status=status_code
    )

def error_response(errors=None, message="An error occurred", status_code=400):
    """
    Standardized error response format.
    """
    return Response(
        {
            "success": False,
            "message": message,
            "data": None,
            "errors": errors
        },
        status=status_code
    )
