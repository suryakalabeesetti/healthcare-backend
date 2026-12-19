from django.urls import path

from mappings.views import MappingDetailView, MappingListCreateView

app_name = "mappings"

urlpatterns = [
    path("", MappingListCreateView.as_view(), name="mapping-list-create"),
    path("<int:id>/", MappingDetailView.as_view(), name="mapping-detail"),
]
