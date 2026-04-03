from django.urls import re_path
from mcp_server.views import MCPServerStreamableHttpView

from django_silk_mcp.server import create_server

_mcp = create_server()

urlpatterns = [
    re_path(r"^mcp/?$", MCPServerStreamableHttpView.as_view(mcp_server=_mcp), name="silk-mcp"),
]
