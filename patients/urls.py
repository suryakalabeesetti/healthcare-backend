from rest_framework.routers import DefaultRouter

from patients.views import PatientViewSet

app_name = "patients"

router = DefaultRouter()
router.register("", PatientViewSet, basename="patient")

urlpatterns = router.urls
