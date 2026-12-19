"""
API documentation tests (drf-spectacular schema, Swagger UI, ReDoc).

SimpleTestCase: generating and serving the schema never touches the
database, so these tests need no test database at all.
"""

from django.conf import settings
from django.test import SimpleTestCase

PUBLIC_OPERATIONS = {
    ("/api/auth/register/", "post"),
    ("/api/auth/login/", "post"),
    ("/api/auth/token/refresh/", "post"),
}

MANDATORY_OPERATIONS = {
    ("/api/auth/register/", "post"),
    ("/api/auth/login/", "post"),
    ("/api/patients/", "post"),
    ("/api/patients/", "get"),
    ("/api/patients/{id}/", "get"),
    ("/api/patients/{id}/", "put"),
    ("/api/patients/{id}/", "delete"),
    ("/api/doctors/", "post"),
    ("/api/doctors/", "get"),
    ("/api/doctors/{id}/", "get"),
    ("/api/doctors/{id}/", "put"),
    ("/api/doctors/{id}/", "delete"),
    ("/api/mappings/", "post"),
    ("/api/mappings/", "get"),
    ("/api/mappings/{id}/", "get"),
    ("/api/mappings/{id}/", "delete"),
}

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


class APIDocumentationTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        response = cls.client_class().get("/api/schema/", {"format": "json"})
        cls.schema_status = response.status_code
        cls.schema = response.json()
        cls.schema_text = response.content.decode()

    def operations(self):
        for path, item in self.schema["paths"].items():
            for method, operation in item.items():
                if method in HTTP_METHODS:
                    yield path, method, operation

    def test_schema_endpoint_available(self):
        self.assertEqual(self.schema_status, 200)
        self.assertEqual(self.schema["info"]["title"], "Healthcare Backend API")
        self.assertEqual(self.schema["info"]["version"], "1.0.0")

    def test_swagger_ui_available(self):
        response = self.client.get("/api/docs/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("swagger-ui", response.content.decode().lower())

    def test_redoc_available(self):
        response = self.client.get("/api/redoc/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("redoc", response.content.decode().lower())

    def test_all_mandatory_operations_documented(self):
        documented = {(path, method) for path, method, _ in self.operations()}
        self.assertEqual(MANDATORY_OPERATIONS - documented, set())

    def test_operation_ids_unique(self):
        ids = [operation["operationId"] for _, _, operation in self.operations()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_operations_grouped_under_four_tags(self):
        expected = {"Authentication", "Patients", "Doctors", "Patient-Doctor Mappings"}
        self.assertEqual({tag["name"] for tag in self.schema["tags"]}, expected)
        for path, method, operation in self.operations():
            with self.subTest(path=path, method=method):
                self.assertEqual(len(operation["tags"]), 1)
                self.assertIn(operation["tags"][0], expected)

    def test_jwt_bearer_security_scheme(self):
        scheme = self.schema["components"]["securitySchemes"]["jwtAuth"]
        self.assertEqual(scheme, {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"})

    def test_public_endpoints_require_no_authentication(self):
        for path, method, operation in self.operations():
            if (path, method) in PUBLIC_OPERATIONS:
                with self.subTest(path=path, method=method):
                    # No global security requirement exists, so an absent or
                    # empty list means the operation is public.
                    self.assertIsNone(self.schema.get("security"))
                    self.assertFalse(operation.get("security"))

    def test_protected_endpoints_require_jwt(self):
        for path, method, operation in self.operations():
            if (path, method) not in PUBLIC_OPERATIONS:
                with self.subTest(path=path, method=method):
                    self.assertEqual(operation.get("security"), [{"jwtAuth": []}])
                    self.assertIn("401", operation["responses"])

    def test_mapping_detail_path_parameter_meaning_per_method(self):
        item = self.schema["paths"]["/api/mappings/{id}/"]

        def id_description(method):
            params = [p for p in item[method]["parameters"] if p["name"] == "id" and p["in"] == "path"]
            self.assertEqual(len(params), 1)
            return params[0]["description"]

        self.assertIn("PATIENT ID", id_description("get"))
        self.assertIn("MAPPING ID", id_description("delete"))
        self.assertEqual(item["get"]["operationId"], "mappings_patient_doctors_list")
        self.assertEqual(item["delete"]["operationId"], "mappings_destroy")
        self.assertNotIn("put", item)
        self.assertNotIn("patch", item)

    def test_errors_use_standard_envelope(self):
        error_schema = self.schema["components"]["schemas"]["ErrorResponse"]
        self.assertEqual(set(error_schema["properties"]), {"success", "message", "errors"})
        ref = "#/components/schemas/ErrorResponse"
        for path, method, operation in self.operations():
            for code, response in operation["responses"].items():
                if code.startswith(("4", "5")):
                    with self.subTest(path=path, method=method, code=code):
                        self.assertEqual(response["content"]["application/json"]["schema"]["$ref"], ref)

    def test_schema_does_not_expose_secrets(self):
        self.assertNotIn(settings.SECRET_KEY, self.schema_text)
        db_password = settings.DATABASES["default"].get("PASSWORD")
        if db_password:
            self.assertNotIn(db_password, self.schema_text)
