from django.urls import include, path

urlpatterns = [
    path("silk/mcp", include("django_silk_mcp.urls")),
]
