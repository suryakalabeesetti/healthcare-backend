from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import ScopedRateThrottle

User = get_user_model()

VALID_PASSWORD = "Example@12345"

# NOTE: DRF's SimpleRateThrottle binds THROTTLE_RATES = api_settings.DEFAULT_
# THROTTLE_RATES as a plain class attribute at import time. Overriding the
# REST_FRAMEWORK setting at test time (via django.test.override_settings)
# reloads api_settings but does NOT re-bind that already-captured dict, so
# it has no effect on throttling actually applied during a test. Patching
# the dict's contents in place (patch.dict, which mutates then restores)
# is what the throttle classes actually read at request time.


class RegistrationThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_registration_throttled_after_limit(self):
        url = reverse("accounts:register")
        with patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"register": "3/min"}):
            last_response = None
            for i in range(4):
                last_response = self.client.post(
                    url,
                    {
                        "name": f"Throttle User {i}",
                        "email": f"throttle{i}@example.com",
                        "password": VALID_PASSWORD,
                    },
                    format="json",
                )
        self.assertEqual(last_response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertFalse(last_response.data["success"])
        self.assertIn("Retry-After", last_response)


class LoginThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user(
            email="throttlelogin@example.com", name="Throttle Login", password=VALID_PASSWORD
        )

    def tearDown(self):
        cache.clear()

    def test_login_throttled_after_limit(self):
        url = reverse("accounts:login")
        with patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"login": "3/min"}):
            last_response = None
            for _ in range(4):
                last_response = self.client.post(
                    url,
                    {"email": "throttlelogin@example.com", "password": VALID_PASSWORD},
                    format="json",
                )
        self.assertEqual(last_response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class TokenRefreshThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        User.objects.create_user(
            email="throttlerefresh@example.com", name="Throttle Refresh", password=VALID_PASSWORD
        )

    def tearDown(self):
        cache.clear()

    def test_token_refresh_throttled_after_limit(self):
        login_response = self.client.post(
            reverse("accounts:login"),
            {"email": "throttlerefresh@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        refresh_token = login_response.data["refresh"]
        url = reverse("accounts:token_refresh")

        with patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"token_refresh": "3/min"}):
            last_response = None
            for _ in range(4):
                last_response = self.client.post(url, {"refresh": refresh_token}, format="json")
        self.assertEqual(last_response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
