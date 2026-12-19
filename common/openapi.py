"""
OpenAPI (drf-spectacular) documentation helpers.

Everything in this module is documentation-only: these serializers are
never used to validate or render real requests, they only describe in the
schema what the existing views already accept and return. All example
values are fictional.
"""

from drf_spectacular.utils import OpenApiExample, OpenApiResponse, inline_serializer
from rest_framework import serializers

from accounts.serializers import UserSerializer

# --------------------------------------------------------------------------
# Standardized error envelope (common.exceptions.custom_exception_handler)
# --------------------------------------------------------------------------


class ErrorResponseSerializer(serializers.Serializer):
    success = serializers.BooleanField(
        default=False, help_text="Always false for an error response."
    )
    message = serializers.CharField(help_text="One human-readable summary of the error.")
    errors = serializers.JSONField(
        allow_null=True,
        help_text=(
            "null when there is nothing field-specific to report. For validation "
            "errors, an object mapping each field name (or `non_field_errors`) to a "
            "list of messages. For rejected JWTs, SimpleJWT's error detail object."
        ),
    )

    class Meta:
        ref_name = "ErrorResponse"


def _error(status_code, summary, message, errors=None, name=None):
    return OpenApiExample(
        name or summary,
        summary=summary,
        value={"success": False, "message": message, "errors": errors},
        response_only=True,
        status_codes=[str(status_code)],
    )


def error_response(description, *examples):
    return OpenApiResponse(
        response=ErrorResponseSerializer, description=description, examples=list(examples)
    )


# Reusable error responses -------------------------------------------------

UNAUTHORIZED = error_response(
    "Missing, malformed, expired or invalid JWT access token.",
    _error(401, "Missing token", "Authentication credentials were not provided."),
    _error(
        401,
        "Invalid or expired token",
        "Given token not valid for any token type",
        {
            "detail": "Given token not valid for any token type",
            "code": "token_not_valid",
            "messages": [
                {"token_class": "AccessToken", "token_type": "access", "message": "Token is invalid"}
            ],
        },
    ),
)

FORBIDDEN_NOT_CREATOR = error_response(
    "The authenticated user is not the creator of this doctor record.",
    _error(403, "Not the creator", "You do not have permission to perform this action."),
)


def not_found(model_name, description):
    return error_response(
        description,
        _error(404, "Not found", f"No {model_name} matches the given query."),
    )


UNSUPPORTED_MEDIA_TYPE = error_response(
    "The request body is not JSON, form data or multipart data.",
    _error(415, "Unsupported media type", 'Unsupported media type "text/plain" in request.'),
)

THROTTLED = error_response(
    "Rate limit exceeded for this endpoint. A Retry-After header is included.",
    _error(429, "Throttled", "Request was throttled. Expected available in 42 seconds."),
)

MALFORMED_JSON_EXAMPLE = _error(
    400,
    "Malformed JSON",
    "JSON parse error - Expecting property name enclosed in double quotes: line 1 column 2 (char 1)",
)


def validation_error(description, *examples):
    return error_response(description, *examples, MALFORMED_JSON_EXAMPLE)


# --------------------------------------------------------------------------
# Authentication request/response shapes (LoginView is a plain APIView and
# TokenRefreshView only returns "access" because ROTATE_REFRESH_TOKENS is off)
# --------------------------------------------------------------------------

EXAMPLE_ACCESS_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.example-access-token.signature"
EXAMPLE_REFRESH_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.example-refresh-token.signature"

LoginRequestSerializer = inline_serializer(
    name="Login",
    fields={
        "email": serializers.EmailField(help_text="Registered email address."),
        "password": serializers.CharField(
            write_only=True, style={"input_type": "password"}, help_text="Account password."
        ),
    },
)

LoginResponseSerializer = inline_serializer(
    name="LoginResponse",
    fields={
        "access": serializers.CharField(
            help_text="JWT access token. Send as `Authorization: Bearer <access>`."
        ),
        "refresh": serializers.CharField(
            help_text="JWT refresh token. Exchange at /api/auth/token/refresh/."
        ),
        "user": UserSerializer(),
    },
)

TokenRefreshRequestSerializer = inline_serializer(
    name="TokenRefresh",
    fields={"refresh": serializers.CharField(help_text="A valid, unexpired refresh token.")},
)

TokenRefreshResponseSerializer = inline_serializer(
    name="TokenRefreshResponse",
    fields={"access": serializers.CharField(help_text="A new JWT access token.")},
)
