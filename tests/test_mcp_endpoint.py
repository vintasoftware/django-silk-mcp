from django.urls import reverse


def test_mcp_url_with_silk_mcp_name_should_resolve_to_silk_mcp_path():
    url = reverse("silk-mcp")
    assert url == "/silk/mcp"


def test_mcp_url_with_silk_mcp_name_should_contain_expected_path():
    url = reverse("silk-mcp")
    assert "/silk/mcp" in url


def test_mcp_view_with_silk_server_should_register_expected_tool_names():
    from django_silk_mcp.urls import _mcp

    tool_names = list(_mcp._tool_manager._tools.keys())
    assert "get_most_expensive_endpoints" in tool_names
    assert "get_slow_queries" in tool_names
    assert "get_duplicate_queries" in tool_names
