from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    OpenApiTypes,
    extend_schema,
    extend_schema_view,
)
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from common.openapi import (
    FORBIDDEN_NOT_CREATOR,
    UNAUTHORIZED,
    UNSUPPORTED_MEDIA_TYPE,
    _error,
    not_found,
    validation_error,
)

from doctors.models import Doctor
from doctors.permissions import IsCreatorOrReadOnly
from doctors.serializers import DoctorSerializer

DOCTORS_TAG = "Doctors"

DOCTOR_ID_PARAM = OpenApiParameter(
    "id", OpenApiTypes.INT, OpenApiParameter.PATH, description="ID of the doctor record."
)

DOCTOR_NOT_FOUND = not_found("Doctor", "No doctor with this ID exists.")

DOCTOR_VALIDATION_ERROR = validation_error(
    "Invalid input (e.g. missing required fields, experience outside 0-80, invalid "
    "phone or email, blank name/specialization/qualification).",
    _error(
        400,
        "Invalid experience",
        "Experience must be between 0 and 80 years.",
        {"experience_years": ["Experience must be between 0 and 80 years."]},
    ),
)

DOCTOR_REQUEST_EXAMPLE = OpenApiExample(
    "Doctor request",
    value={
        "name": "Dr. Sam Placeholder",
        "specialization": "Cardiology",
        "qualification": "MBBS, MD",
        "experience_years": 12,
        "phone": "+1-555-020-3040",
        "email": "sam.placeholder@example.com",
        "hospital_name": "Example General Hospital",
        "address": "7 Sample Avenue, Example City",
    },
    request_only=True,
)

DOCTOR_RESPONSE_VALUE = {
    "id": 5,
    "created_by": 1,
    "name": "Dr. Sam Placeholder",
    "specialization": "Cardiology",
    "qualification": "MBBS, MD",
    "experience_years": 12,
    "phone": "+1-555-020-3040",
    "email": "sam.placeholder@example.com",
    "hospital_name": "Example General Hospital",
    "address": "7 Sample Avenue, Example City",
    "created_at": "2026-02-01T10:00:00Z",
    "updated_at": "2026-02-01T10:00:00Z",
}


def _doctor_example(status_code):
    return OpenApiExample(
        "Doctor", value=DOCTOR_RESPONSE_VALUE, response_only=True, status_codes=[str(status_code)]
    )


CREATOR_NOTE = (
    "Every authenticated user can view all doctors, but only the user who created a "
    "doctor record can update or delete it (others receive 403). `created_by` is set "
    "by the backend and cannot be assigned or changed by the client."
)


@extend_schema_view(
    list=extend_schema(
        tags=[DOCTORS_TAG],
        operation_id="doctors_list",
        summary="List all doctors",
        description="Returns a paginated list of all doctors, regardless of who created them. " + CREATOR_NOTE,
        responses={200: DoctorSerializer(many=True), 401: UNAUTHORIZED},
    ),
    create=extend_schema(
        tags=[DOCTORS_TAG],
        operation_id="doctors_create",
        summary="Create a doctor",
        description="Creates a doctor record; the authenticated user becomes its creator. " + CREATOR_NOTE,
        responses={
            201: OpenApiResponse(DoctorSerializer, description="Doctor created."),
            400: DOCTOR_VALIDATION_ERROR,
            401: UNAUTHORIZED,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[DOCTOR_REQUEST_EXAMPLE, _doctor_example(201)],
    ),
    retrieve=extend_schema(
        tags=[DOCTORS_TAG],
        operation_id="doctors_retrieve",
        summary="Retrieve a doctor",
        description="Any authenticated user can retrieve any doctor. " + CREATOR_NOTE,
        parameters=[DOCTOR_ID_PARAM],
        responses={200: DoctorSerializer, 401: UNAUTHORIZED, 404: DOCTOR_NOT_FOUND},
        examples=[_doctor_example(200)],
    ),
    update=extend_schema(
        tags=[DOCTORS_TAG],
        operation_id="doctors_update",
        summary="Replace a doctor (creator only)",
        description="Full update; all required fields must be sent. " + CREATOR_NOTE,
        parameters=[DOCTOR_ID_PARAM],
        responses={
            200: DoctorSerializer,
            400: DOCTOR_VALIDATION_ERROR,
            401: UNAUTHORIZED,
            403: FORBIDDEN_NOT_CREATOR,
            404: DOCTOR_NOT_FOUND,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[DOCTOR_REQUEST_EXAMPLE, _doctor_example(200)],
    ),
    partial_update=extend_schema(
        tags=[DOCTORS_TAG],
        operation_id="doctors_partial_update",
        summary="Partially update a doctor (creator only)",
        description="Only the fields sent are changed. " + CREATOR_NOTE,
        parameters=[DOCTOR_ID_PARAM],
        responses={
            200: DoctorSerializer,
            400: DOCTOR_VALIDATION_ERROR,
            401: UNAUTHORIZED,
            403: FORBIDDEN_NOT_CREATOR,
            404: DOCTOR_NOT_FOUND,
            415: UNSUPPORTED_MEDIA_TYPE,
        },
        examples=[
            OpenApiExample("Partial update", value={"experience_years": 13}, request_only=True),
            _doctor_example(200),
        ],
    ),
    destroy=extend_schema(
        tags=[DOCTORS_TAG],
        operation_id="doctors_destroy",
        summary="Delete a doctor (creator only)",
        description=(
            "Deletes the doctor. All patient-doctor mappings that reference it are deleted "
            "with it (cascade); the patients themselves are not affected. " + CREATOR_NOTE
        ),
        parameters=[DOCTOR_ID_PARAM],
        responses={
            204: OpenApiResponse(description="Doctor deleted. No response body."),
            401: UNAUTHORIZED,
            403: FORBIDDEN_NOT_CREATOR,
            404: DOCTOR_NOT_FOUND,
        },
    ),
)


class DoctorViewSet(viewsets.ModelViewSet):
    """
    Every authenticated user can list and retrieve every doctor record —
    the queryset is deliberately NOT scoped to request.user, unlike
    PatientViewSet. Write access (update/partial_update/destroy) is
    restricted to the record's creator via the IsCreatorOrReadOnly
    object-level permission.
    """

    queryset = Doctor.objects.all()
    serializer_class = DoctorSerializer
    permission_classes = [IsAuthenticated, IsCreatorOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)
