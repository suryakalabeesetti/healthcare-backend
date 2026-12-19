import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_exception_handler

logger = logging.getLogger("healthcare")

_DEFAULT_MESSAGES = {
    400: "The request could not be processed.",
    401: "Authentication credentials were not provided or are invalid.",
    403: "You do not have permission to perform this action.",
    404: "The requested resource was not found.",
    405: "This method is not allowed on this endpoint.",
    415: "Unsupported request content type.",
    429: "Too many requests. Please try again later.",
}


def _flatten(detail):
    """
    Normalize DRF's exception detail — a string, a list, or an arbitrarily
    nested dict/list of ErrorDetail objects — into plain strings/lists/
    dicts only, so the response body is guaranteed to be plain JSON with
    no leftover DRF-internal objects.
    """
    if isinstance(detail, dict):
        return {key: _flatten(value) for key, value in detail.items()}
    if isinstance(detail, list):
        return [_flatten(item) for item in detail]
    return str(detail)


def _first_message(detail, fallback):
    """Pull one human-readable summary line out of a (possibly nested) detail."""
    if isinstance(detail, dict):
        for value in detail.values():
            message = _first_message(value, fallback)
            if message != fallback:
                return message
        return fallback
    if isinstance(detail, list):
        return _first_message(detail[0], fallback) if detail else fallback
    if detail in (None, ""):
        return fallback
    return str(detail)


def custom_exception_handler(exc, context):
    """
    Wraps DRF's default exception handler so every error response — 400,
    401, 403, 404, 405, 415, 429, and any genuinely unexpected exception —
    shares one envelope: {"success": false, "message": ..., "errors": ...}.

    Only ever touches error responses. A successful response never passes
    through here at all, so existing 200/201/204 payloads are unaffected.
    """
    response = drf_default_exception_handler(exc, context)

    if response is None:
        # DRF's own handler only recognizes APIException and Django's
        # Http404/PermissionDenied. Anything else here is a genuinely
        # unexpected error (a bug, an unhandled database error, etc.) and
        # must never be silently turned into a 400 or leak a traceback,
        # SQL, credentials or secrets to the client.
        request = context.get("request")
        logger.exception(
            "Unhandled exception on %s %s",
            getattr(request, "method", "?"),
            getattr(request, "path", "?"),
        )
        return Response(
            {
                "success": False,
                "message": "An unexpected error occurred. Please try again later.",
                "errors": None,
            },
            status=500,
        )

    detail = getattr(exc, "detail", response.data)
    flattened = _flatten(detail)
    fallback = _DEFAULT_MESSAGES.get(response.status_code, "Request failed.")
    message = _first_message(flattened, fallback)
    # A flat string/list detail has nothing field-specific to report
    # separately from "message"; only a dict carries per-field errors.
    errors = flattened if isinstance(flattened, dict) else None

    # Reuse the same Response object DRF built (headers such as
    # WWW-Authenticate and Retry-After are already set on it) and only
    # replace its body, so those headers and the original status code
    # survive untouched.
    response.data = {
        "success": False,
        "message": message,
        "errors": errors,
    }
    return response
