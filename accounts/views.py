from django.contrib.auth import authenticate
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView as BaseTokenRefreshView

from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, extend_schema_view

from accounts.serializers import UserRegistrationSerializer, UserSerializer
from common.openapi import (
    EXAMPLE_ACCESS_TOKEN,
    EXAMPLE_REFRESH_TOKEN,
    THROTTLED,
    UNSUPPORTED_MEDIA_TYPE,
    LoginRequestSerializer,
    LoginResponseSerializer,
    TokenRefreshRequestSerializer,
    TokenRefreshResponseSerializer,
    _error,
    error_response,
    validation_error,
)

AUTH_TAG = "Authentication"

EXAMPLE_USER = {
    "id": 1,
    "name": "Jane Example",
    "email": "jane.example@example.com",
    "is_active": True,
    "is_staff": False,
    "date_joined": "2026-01-15T09:30:00Z",
}


@extend_schema_view(
    post=extend_schema(
    tags=[AUTH_TAG],
    operation_id="auth_register",
    summary="Register a new user account",
    description=(
        "Public endpoint (no token required). Creates a user account. The email is "
        "normalized to lowercase and must be unique (case-insensitive). The password "
        "must satisfy Django's password validators and is stored hashed; it is never "
        "returned. Rate limited per client (`register` scope)."
    ),
    auth=[],
    request=UserRegistrationSerializer,
    responses={
        201: OpenApiResponse(UserSerializer, description="Account created."),
        400: validation_error(
            "Invalid input: missing fields, blank name, invalid or duplicate email, or weak password.",
            _error(
                400,
                "Duplicate email",
                "A user with this email already exists.",
                {"email": ["A user with this email already exists."]},
            ),
            _error(
                400,
                "Weak password",
                "This password is too short. It must contain at least 8 characters.",
                {
                    "password": [
                        "This password is too short. It must contain at least 8 characters.",
                        "This password is too common.",
                        "This password is entirely numeric.",
                    ]
                },
            ),
        ),
        415: UNSUPPORTED_MEDIA_TYPE,
        429: THROTTLED,
    },
    examples=[
        OpenApiExample(
            "Register request",
            value={
                "name": "Jane Example",
                "email": "jane.example@example.com",
                "password": "Str0ng-Example-Pass!",
            },
            request_only=True,
        ),
        OpenApiExample("Registered user", value=EXAMPLE_USER, response_only=True, status_codes=["201"]),
    ],
    )
)
class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/ - create a new user account."""

    serializer_class = UserRegistrationSerializer
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@extend_schema_view(
    post=extend_schema(
    tags=[AUTH_TAG],
    operation_id="auth_login",
    summary="Log in and obtain JWT tokens",
    description=(
        "Public endpoint (no token required). Returns a JWT access token, a refresh "
        "token and the user profile. Use the access token in Swagger's **Authorize** "
        "dialog (paste only the token; Swagger adds the `Bearer` prefix). Wrong "
        "email, wrong password and inactive accounts all return the same generic 401 "
        "message. Rate limited per client (`login` scope)."
    ),
    auth=[],
    request=LoginRequestSerializer,
    responses={
        200: OpenApiResponse(LoginResponseSerializer, description="Authenticated; tokens issued."),
        400: validation_error(
            "Email or password missing.",
            _error(400, "Missing credentials", "Email and password are required."),
        ),
        401: error_response(
            "Invalid email or password (or inactive account).",
            _error(401, "Invalid credentials", "Invalid email or password."),
        ),
        415: UNSUPPORTED_MEDIA_TYPE,
        429: THROTTLED,
    },
    examples=[
        OpenApiExample(
            "Login request",
            value={"email": "jane.example@example.com", "password": "Str0ng-Example-Pass!"},
            request_only=True,
        ),
        OpenApiExample(
            "Tokens issued",
            value={"access": EXAMPLE_ACCESS_TOKEN, "refresh": EXAMPLE_REFRESH_TOKEN, "user": EXAMPLE_USER},
            response_only=True,
            status_codes=["200"],
        ),
    ],
    )
)
class LoginView(APIView):
    """POST /api/auth/login/ - authenticate and issue JWT tokens."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            raise ValidationError("Email and password are required.")

        # ModelBackend.authenticate() already refuses to return a user whose
        # is_active is False, so inactive accounts fall into the same
        # "invalid credentials" branch below without leaking account state.
        user = authenticate(request, username=email, password=password)

        if user is None:
            raise AuthenticationFailed("Invalid email or password.")

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


@extend_schema_view(
    post=extend_schema(
    tags=[AUTH_TAG],
    operation_id="auth_token_refresh",
    summary="Refresh the JWT access token",
    description=(
        "Public endpoint (no access token required). Exchanges a valid refresh token "
        "for a new access token. Refresh tokens are not rotated, so only `access` is "
        "returned. Rate limited per client (`token_refresh` scope)."
    ),
    auth=[],
    request=TokenRefreshRequestSerializer,
    responses={
        200: OpenApiResponse(TokenRefreshResponseSerializer, description="New access token issued."),
        400: validation_error(
            "The refresh field is missing.",
            _error(400, "Missing refresh", "This field is required.", {"refresh": ["This field is required."]}),
        ),
        401: error_response(
            "The refresh token is invalid or expired.",
            _error(
                401,
                "Invalid refresh token",
                "Token is invalid",
                {"detail": "Token is invalid", "code": "token_not_valid"},
            ),
        ),
        415: UNSUPPORTED_MEDIA_TYPE,
        429: THROTTLED,
    },
    examples=[
        OpenApiExample("Refresh request", value={"refresh": EXAMPLE_REFRESH_TOKEN}, request_only=True),
        OpenApiExample(
            "New access token", value={"access": EXAMPLE_ACCESS_TOKEN}, response_only=True, status_codes=["200"]
        ),
    ],
    )
)
class TokenRefreshView(BaseTokenRefreshView):
    """POST /api/auth/token/refresh/ - adds scoped throttling to SimpleJWT's view."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "token_refresh"
