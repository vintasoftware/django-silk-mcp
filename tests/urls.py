from django.urls import include, path

urlpatterns = [
    path("silk/", include("django_silk_mcp.urls")),
]
