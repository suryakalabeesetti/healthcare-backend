from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from doctors.models import Doctor

User = get_user_model()
PASSWORD = "Example@12345"


class DoctorAPITests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            email="doctorusera@example.com", name="Doctor User A", password=PASSWORD
        )
        self.user_b = User.objects.create_user(
            email="doctoruserb@example.com", name="Doctor User B", password=PASSWORD
        )

        self.client_a = APIClient()
        self.client_a.force_authenticate(user=self.user_a)

        self.client_b = APIClient()
        self.client_b.force_authenticate(user=self.user_b)

        self.doctor_a = Doctor.objects.create(
            created_by=self.user_a,
            name="Dr. Alice",
            specialization="Cardiology",
            qualification="MBBS, MD",
            experience_years=10,
            phone="+1-202-555-0111",
        )
        self.doctor_b = Doctor.objects.create(
            created_by=self.user_b,
            name="Dr. Bob",
            specialization="Neurology",
            qualification="MBBS, DM",
            experience_years=15,
            phone="+1-202-555-0112",
        )

    @staticmethod
    def list_url():
        return reverse("doctors:doctor-list")

    @staticmethod
    def detail_url(pk):
        return reverse("doctors:doctor-detail", args=[pk])

    @staticmethod
    def valid_payload(**overrides):
        payload = {
            "name": "Dr. Charlie",
            "specialization": "Dermatology",
            "qualification": "MBBS",
            "experience_years": 5,
            "phone": "+1-202-555-0199",
            "email": "charlie.doc@example.com",
        }
        payload.update(overrides)
        return payload

    # 1. Successful doctor creation
    def test_successful_doctor_creation(self):
        response = self.client_a.post(self.list_url(), self.valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        doctor = Doctor.objects.get(pk=response.data["id"])
        self.assertEqual(doctor.created_by, self.user_a)

    # 2. Unauthenticated doctor creation
    def test_unauthenticated_doctor_creation(self):
        count_before = Doctor.objects.count()
        response = self.client.post(self.list_url(), self.valid_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(Doctor.objects.count(), count_before)

    # 3. Unauthenticated doctor listing
    def test_unauthenticated_doctor_listing(self):
        response = self.client.get(self.list_url())

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # 4. Missing required fields
    def test_missing_required_fields(self):
        response = self.client_a.post(self.list_url(), {"name": "Incomplete"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertIn("specialization", response.data["errors"])
        self.assertIn("qualification", response.data["errors"])
        self.assertIn("experience_years", response.data["errors"])
        self.assertIn("phone", response.data["errors"])

    # 5. Invalid experience
    def test_invalid_experience(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(experience_years=200), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("experience_years", response.data["errors"])

    # 6. Invalid phone number
    def test_invalid_phone_number(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(phone="not-a-phone"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data["errors"])

    # 6b. Punctuation-only phone number rejected
    def test_punctuation_only_phone_number_rejected(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(phone="()()()()--"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone", response.data["errors"])

    # 7. Invalid email
    def test_invalid_email(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(email="not-an-email"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data["errors"])

    # 7b. Negative experience rejected
    def test_negative_experience_rejected(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(experience_years=-1), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("experience_years", response.data["errors"])

    # 7c. Blank/whitespace-only name rejected
    def test_whitespace_only_name_rejected(self):
        response = self.client_a.post(
            self.list_url(), self.valid_payload(name="   "), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data["errors"])

    # 8. Listing own and other users' doctors
    def test_listing_includes_own_and_other_users_doctors(self):
        response = self.client_a.get(self.list_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in response.data["results"]]
        self.assertIn(self.doctor_a.id, ids)
        self.assertIn(self.doctor_b.id, ids)

    # 9. Retrieving own doctor
    def test_retrieve_own_doctor(self):
        response = self.client_a.get(self.detail_url(self.doctor_a.id))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.doctor_a.id)

    # 10. Retrieving another user's doctor
    def test_retrieve_another_users_doctor(self):
        response = self.client_a.get(self.detail_url(self.doctor_b.id))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.doctor_b.id)

    # 11. Updating own doctor
    def test_update_own_doctor(self):
        response = self.client_a.put(
            self.detail_url(self.doctor_a.id),
            self.valid_payload(name="Dr. Alice Updated"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.doctor_a.refresh_from_db()
        self.assertEqual(self.doctor_a.name, "Dr. Alice Updated")

    # 12. Rejecting updates to another user's doctor
    def test_reject_update_of_another_users_doctor(self):
        response = self.client_a.put(
            self.detail_url(self.doctor_b.id), self.valid_payload(name="Hijacked"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.doctor_b.refresh_from_db()
        self.assertEqual(self.doctor_b.name, "Dr. Bob")

    # 13. Deleting own doctor
    def test_delete_own_doctor(self):
        response = self.client_a.delete(self.detail_url(self.doctor_a.id))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Doctor.objects.filter(pk=self.doctor_a.id).exists())

    # 14. Rejecting deletion of another user's doctor
    def test_reject_deletion_of_another_users_doctor(self):
        response = self.client_a.delete(self.detail_url(self.doctor_b.id))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Doctor.objects.filter(pk=self.doctor_b.id).exists())

    # 15. Retrieving a nonexistent doctor
    def test_retrieve_nonexistent_doctor(self):
        response = self.client_a.get(self.detail_url(999999))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    # 16. Attempting to assign another creator during creation
    def test_cannot_assign_different_creator_on_create(self):
        payload = self.valid_payload(created_by=self.user_b.id)
        response = self.client_a.post(self.list_url(), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        doctor = Doctor.objects.get(pk=response.data["id"])
        self.assertEqual(doctor.created_by, self.user_a)

    # 17. Attempting to change creator during update
    def test_cannot_change_creator_on_update(self):
        payload = self.valid_payload(name="Dr. Alice", created_by=self.user_b.id)
        response = self.client_a.put(self.detail_url(self.doctor_a.id), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.doctor_a.refresh_from_db()
        self.assertEqual(self.doctor_a.created_by, self.user_a)

    # 18. Rejecting unauthorized PATCH requests
    def test_reject_unauthorized_patch(self):
        response = self.client_a.patch(
            self.detail_url(self.doctor_b.id), {"name": "Patched"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.doctor_b.refresh_from_db()
        self.assertEqual(self.doctor_b.name, "Dr. Bob")

    # 19. Unauthenticated retrieve/update/delete rejected, record untouched
    def test_unauthenticated_detail_operations_rejected(self):
        url = self.detail_url(self.doctor_a.id)

        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.put(url, self.valid_payload(), format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Doctor.objects.filter(pk=self.doctor_a.id, name="Dr. Alice").exists())

    # 20. Updating/deleting a nonexistent doctor returns 404
    def test_update_and_delete_nonexistent_doctor(self):
        put_response = self.client_a.put(self.detail_url(999999), self.valid_payload(), format="json")
        delete_response = self.client_a.delete(self.detail_url(999999))

        self.assertEqual(put_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(put_response.data["success"])
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)

