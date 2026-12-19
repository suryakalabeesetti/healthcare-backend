from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from common.exceptions import custom_exception_handler

User = get_user_model()

VALID_PASSWORD = "Example@12345"


class RegistrationTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts:register")
        # Registration is rate-limited; clear counters so earlier tests in
        # this run never push a later one over the limit.
        cache.clear()

    def test_successful_registration(self):
        payload = {
            "name": "Test User",
            "email": "test@example.com",
            "password": VALID_PASSWORD,
        }
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["email"], "test@example.com")
        self.assertEqual(response.data["name"], "Test User")
        self.assertNotIn("password", response.data)
        self.assertTrue(User.objects.filter(email="test@example.com").exists())

    def test_duplicate_email_rejected(self):
        User.objects.create_user(email="dup@example.com", name="First", password=VALID_PASSWORD)

        payload = {"name": "Second", "email": "dup@example.com", "password": VALID_PASSWORD}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    def test_case_insensitive_duplicate_email_rejected(self):
        User.objects.create_user(email="case@example.com", name="First", password=VALID_PASSWORD)

        payload = {"name": "Second", "email": "CASE@EXAMPLE.COM", "password": VALID_PASSWORD}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    def test_invalid_email_format_rejected(self):
        payload = {"name": "Test User", "email": "not-an-email", "password": VALID_PASSWORD}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    def test_missing_required_fields_rejected(self):
        response = self.client.post(self.url, {"email": "onlyemail@example.com"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])
        self.assertIn("password", response.data["errors"])

    def test_blank_name_rejected(self):
        payload = {"name": "   ", "email": "blankname@example.com", "password": VALID_PASSWORD}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])
        self.assertFalse(User.objects.filter(email="blankname@example.com").exists())

    def test_weak_password_rejected(self):
        payload = {"name": "Test User", "email": "weak@example.com", "password": "123"}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data["errors"])
        self.assertFalse(User.objects.filter(email="weak@example.com").exists())

    def test_malformed_json_body_rejected(self):
        response = self.client.post(
            self.url, data="{not valid json", content_type="application/json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])

    def test_unsupported_content_type_rejected(self):
        response = self.client.post(
            self.url, data="name=x&email=x@example.com", content_type="text/plain"
        )

        self.assertEqual(response.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_password_is_hashed_not_stored_in_plaintext(self):
        payload = {"name": "Test User", "email": "hash@example.com", "password": VALID_PASSWORD}
        self.client.post(self.url, payload, format="json")

        user = User.objects.get(email="hash@example.com")
        self.assertNotEqual(user.password, VALID_PASSWORD)
        self.assertTrue(user.password.startswith("pbkdf2_") or ":" in user.password)
        self.assertTrue(user.check_password(VALID_PASSWORD))

    def test_password_never_exposed_in_response(self):
        payload = {"name": "Test User", "email": "safe@example.com", "password": VALID_PASSWORD}
        response = self.client.post(self.url, payload, format="json")

        self.assertNotIn("password", response.data)
        self.assertNotIn("password", str(response.content))


class LoginTests(APITestCase):
    def setUp(self):
        self.url = reverse("accounts:login")
        cache.clear()
        self.user = User.objects.create_user(
            email="login@example.com", name="Login User", password=VALID_PASSWORD
        )

    def test_successful_login_returns_tokens(self):
        response = self.client.post(
            self.url, {"email": "login@example.com", "password": VALID_PASSWORD}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertNotIn("password", response.data["user"])

    def test_incorrect_password_rejected(self):
        response = self.client.post(
            self.url, {"email": "login@example.com", "password": "WrongPassword@123"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        # The message must not reveal whether the email or the password
        # was wrong, and must not echo back any credential.
        self.assertNotIn("WrongPassword", str(response.data))
        self.assertEqual(response.data["message"], "Invalid email or password.")

    def test_nonexistent_email_gives_same_generic_message(self):
        response = self.client.post(
            self.url, {"email": "doesnotexist@example.com", "password": VALID_PASSWORD}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["message"], "Invalid email or password.")

    def test_inactive_user_login_rejected(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            self.url, {"email": "login@example.com", "password": VALID_PASSWORD}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_missing_credentials_rejected(self):
        response = self.client.post(self.url, {"email": "login@example.com"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])


class TokenRefreshTests(APITestCase):
    def setUp(self):
        self.login_url = reverse("accounts:login")
        self.refresh_url = reverse("accounts:token_refresh")
        cache.clear()
        User.objects.create_user(
            email="refresh@example.com", name="Refresh User", password=VALID_PASSWORD
        )

    def test_token_refresh_issues_new_access_token(self):
        login_response = self.client.post(
            self.login_url,
            {"email": "refresh@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        refresh_token = login_response.data["refresh"]

        response = self.client.post(self.refresh_url, {"refresh": refresh_token}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)

    def test_invalid_refresh_token_rejected(self):
        response = self.client.post(self.refresh_url, {"refresh": "not-a-real-token"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(response.data["success"])

    def test_expired_refresh_token_rejected(self):
        user = User.objects.get(email="refresh@example.com")
        refresh = RefreshToken.for_user(user)
        refresh.set_exp(lifetime=timedelta(seconds=-10))

        response = self.client.post(self.refresh_url, {"refresh": str(refresh)}, format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(response.data["success"])
        self.assertNotIn("access", response.data)


class JWTSecurityTests(APITestCase):
    """Protected-endpoint behaviour under invalid, malformed and expired JWTs."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            email="jwtsec@example.com", name="JWT User", password=VALID_PASSWORD
        )
        self.protected_url = reverse("patients:patient-list")

    def test_missing_token_rejected(self):
        response = self.client.get(self.protected_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(response.data["success"])

    def test_malformed_authorization_header_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer not.a.jwt")
        response = self.client.get(self.protected_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_wrong_auth_scheme_rejected(self):
        token = str(AccessToken.for_user(self.user))
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        response = self.client.get(self.protected_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_expired_token_rejected(self):
        token = AccessToken.for_user(self.user)
        token.set_exp(lifetime=timedelta(seconds=-10))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get(self.protected_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(response.data["success"])

    def test_valid_token_is_accepted(self):
        token = str(AccessToken.for_user(self.user))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get(self.protected_url)

        self.assertIn(response.status_code, (status.HTTP_200_OK,))

    def test_refresh_token_cannot_be_used_as_access_token(self):
        refresh = RefreshToken.for_user(self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh}")
        response = self.client.get(self.protected_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class CustomExceptionHandlerTests(SimpleTestCase):
    """Unit tests for common.exceptions.custom_exception_handler directly."""

    def setUp(self):
        self.request = RequestFactory().get("/api/patients/")
        self.context = {"view": None, "request": self.request}

    def test_validation_error_wrapped_with_field_errors(self):
        exc = ValidationError({"phone": ["Enter a valid phone number."]})
        response = custom_exception_handler(exc, self.context)

        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["success"])
        self.assertIn("phone", response.data["errors"])
        self.assertIsInstance(response.data["message"], str)

    def test_not_found_wrapped_without_field_errors(self):
        exc = NotFound("No Patient matches the given query.")
        response = custom_exception_handler(exc, self.context)

        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.data["success"])
        self.assertIsNone(response.data["errors"])

    def test_unexpected_exception_returns_generic_500_without_leaking_details(self):
        try:
            raise Exception("password=hunter2 secret_key=super-secret db-connection-failed")
        except Exception as exc:
            response = custom_exception_handler(exc, self.context)

        self.assertEqual(response.status_code, 500)
        self.assertFalse(response.data["success"])
        self.assertIsNone(response.data["errors"])
        body = str(response.data)
        self.assertNotIn("hunter2", body)
        self.assertNotIn("secret_key", body)
        self.assertNotIn("db-connection-failed", body)
