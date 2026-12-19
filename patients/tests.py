from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from patients.models import Patient

User = get_user_model()
PASSWORD = "Example@12345"


class PatientAPITests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            email="usera@example.com", name="User A", password=PASSWORD
        )
        self.user_b = User.objects.create_user(
            email="userb@example.com", name="User B", password=PASSWORD
        )

        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

        self.patient_a = Patient.objects.create(
            owner=self.user_a,
            name="Alice Owner",
            age=30,
            gender=Patient.Gender.FEMALE,
            phone="+1-202-555-0101",
        )
        self.patient_b = Patient.objects.create(
            owner=self.user_b,
            name="Bob Owner",
            age=40,
            gender=Patient.Gender.MALE,
            phone="+1-202-555-0102",
        )

    @staticmethod
    def list_url():
        return reverse("patients:patient-list")

    @staticmethod
    def detail_url(pk):
        return reverse("patients:patient-detail", args=[pk])

    @staticmethod
    def valid_payload(**overrides):
        payload = {
            "name": "Charlie New",
            "age": 25,
            "gender": "M",
            "phone": "+1-202-555-0199",
            "email": "charlie@example.com",
        }
        payload.update(overrides)
        return payload

    # 1. Successful patient creation
    def test_successful_patient_creation(self):
        response = self.client_a.post(self.list_url(), self.valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        patient = Patient.objects.get(pk=response.data["id"])
        self.assertEqual(patient.owner, self.user_a)
        self.assertEqual(patient.name, "Charlie New")

    # 2. Patient creation without authentication
    def test_patient_creation_without_authentication(self):
        response = self.client.post(self.list_url(), self.valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # 3. Missing required fields
    def test_missing_required_fields(self):
        response = self.client_a.post(self.list_url(), {"name": "Incomplete"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("age", response.data["errors"])
        self.assertIn("gender", response.data["errors"])
        self.assertIn("phone", response.data["errors"])

    # 4. Invalid age
    def test_invalid_age(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(age=200), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("age", response.data["errors"])

    # 5. Invalid gender
    def test_invalid_gender(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(gender="X"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("gender", response.data["errors"])

    # 6. Invalid email
    def test_invalid_email(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(email="not-an-email"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    # 7. Invalid phone number
    def test_invalid_phone_number(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(phone="not-a-phone"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data["errors"])

    # 7b. Punctuation-only phone number rejected (the previous, weaker regex
    # accepted this).
    def test_punctuation_only_phone_number_rejected(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(phone="----------"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data["errors"])

    # 7c. Blank/whitespace-only name rejected
    def test_whitespace_only_name_rejected(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(name="   "), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])

    # 7d. Name exceeding the model's max_length rejected
    def test_name_exceeding_max_length_rejected(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(name="A" * 256), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])

    # 7e. Nonexistent/invalid FK-shaped input doesn't crash the endpoint
    def test_invalid_owner_type_ignored_safely(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(owner="not-an-id"), format="json"
        )

        # "owner" isn't a writable field at all, so a garbage value for it
        # is simply ignored rather than rejected or causing a server error.
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    # 8. Listing own patients
    def test_listing_own_patients(self):
        response = self.client_a.get(self.list_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertIn(self.patient_a.id, ids)

    # 9. Excluding other users' patients from list results
    def test_list_excludes_other_users_patients(self):
        response = self.client_a.get(self.list_url())

        ids = [item["id"] for item in response.data["results"]]
        self.assertNotIn(self.patient_b.id, ids)

    # 10. Retrieving own patient
    def test_retrieve_own_patient(self):
        response = self.client_a.get(self.detail_url(self.patient_a.id))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.patient_a.id)

    # 11. Retrieving another user's patient
    def test_retrieve_another_users_patient(self):
        response = self.client_a.get(self.detail_url(self.patient_b.id))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 12. Updating own patient
    def test_update_own_patient(self):
        response = self.client_a.put(
            self.detail_url(self.patient_a.id), self.valid_payload(name="Alice Updated"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.patient_a.refresh_from_db()
        self.assertEqual(self.patient_a.name, "Alice Updated")

    # 13. Updating another user's patient
    def test_update_another_users_patient(self):
        response = self.client_a.put(
            self.detail_url(self.patient_b.id), self.valid_payload(name="Hijacked"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.patient_b.refresh_from_db()
        self.assertEqual(self.patient_b.name, "Bob Owner")

    # 14. Deleting own patient
    def test_delete_own_patient(self):
        response = self.client_a.delete(self.detail_url(self.patient_a.id))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Patient.objects.filter(pk=self.patient_a.id).exists())

    # 15. Deleting another user's patient
    def test_delete_another_users_patient(self):
        response = self.client_a.delete(self.detail_url(self.patient_b.id))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Patient.objects.filter(pk=self.patient_b.id).exists())

    # 16. Retrieving a nonexistent patient
    def test_retrieve_nonexistent_patient(self):
        response = self.client_a.get(self.detail_url(999999))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 17. Attempting to assign a different owner during creation
    def test_cannot_assign_different_owner_on_create(self):
        payload = self.valid_payload(owner=self.user_b.id)
        response = self.client_a.post(self.list_url(), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        patient = Patient.objects.get(pk=response.data["id"])
        self.assertEqual(patient.owner, self.user_a)

    # 18. Attempting to change patient ownership during update
    def test_cannot_change_owner_on_update(self):
        payload = self.valid_payload(name="Alice Owner", owner=self.user_b.id)
        response = self.client_a.put(self.detail_url(self.patient_a.id), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.patient_a.refresh_from_db()
        self.assertEqual(self.patient_a.owner, self.user_a)

    # 19. Unauthenticated retrieve/update/delete rejected, record untouched
    def test_unauthenticated_detail_operations_rejected(self):
        url = self.detail_url(self.patient_a.id)

        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.put(url, self.valid_payload(), format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.patient_a.refresh_from_db()
        self.assertEqual(self.patient_a.name, "Alice Owner")

    # 20. Updating/deleting a nonexistent patient returns 404
    def test_update_and_delete_nonexistent_patient(self):
        put_response = self.client_a.put(self.detail_url(999999), self.valid_payload(), format="json")
        delete_response = self.client_a.delete(self.detail_url(999999))

        self.assertEqual(put_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(put_response.data["success"])
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)

    # 21. Malformed JSON on an authenticated endpoint gives the standard error shape
    def test_malformed_json_on_create_rejected(self):
        count_before = Patient.objects.count()
        response = self.client_a.post(
            self.list_url(), data='{"name": "Broken",', content_type="application/json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("message", response.data)
        self.assertEqual(Patient.objects.count(), count_before)

