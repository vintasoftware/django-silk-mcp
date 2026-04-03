from django.urls import reverse


def test_mcp_url_resolves_to_silk_mcp():
    url = reverse("silk-mcp")
    assert url == "/silk/mcp"


def test_mcp_url_resolves_with_trailing_slash():
    url = reverse("silk-mcp")
    assert "/silk/mcp" in url


def test_mcp_view_uses_silk_server():
    from django_silk_mcp.urls import _mcp

    tool_names = list(_mcp._tool_manager._tools.keys())
    assert "get_most_expensive_endpoints" in tool_names
    assert "get_slow_queries" in tool_names
    assert "get_duplicate_queries" in tool_names
