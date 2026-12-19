from rest_framework.routers import DefaultRouter

from doctors.views import DoctorViewSet

app_name = "doctors"

router = DefaultRouter()
router.register("", DoctorViewSet, basename="doctor")

urlpatterns = router.urls
