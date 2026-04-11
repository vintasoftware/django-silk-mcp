"""
Integration tests that exercise the full MCP protocol stack using an in-process
in-memory client/server connection (mcp.shared.memory.create_connected_server_and_client_session).

These complement the unit tests in tests/tools/, which call tool.fn directly. The
integration tests verify the protocol layer: tool listing, capabilities negotiation,
isError propagation through convert_result, and outputSchema handling.

DB note: tests that trigger a tool error still hit the DB (to check for empty results).
Those tests use @pytest.mark.django_db to allow access. Since no test data is created,
thread-pool DB reads see an empty DB — transaction isolation mode does not matter.
"""

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from django_silk_mcp.server import create_server

EXPECTED_TOOLS = {
    "compare_requests",
    "explain_slow_queries",
    "get_cprofile_hotspots",
    "get_duplicate_queries",
    "get_most_expensive_endpoints",
    "get_overfetched_fields",
    "get_python_profiles",
    "get_query_sources",
    "get_request_queries",
    "get_request_time_breakdown",
    "get_slow_queries",
    "get_slow_requests",
}


@pytest.fixture(scope="session")
def integration_server():
    return create_server()


@pytest.fixture
async def client_session(integration_server):
    async with create_connected_server_and_client_session(integration_server) as session:
        yield session


@pytest.mark.anyio
async def test_list_tools_with_server_should_register_all_expected_tools(client_session):
    """All expected tools are present and no extras (e.g. a debug tool) have leaked in."""
    result = await client_session.list_tools()
    tool_names = {t.name for t in result.tools}
    assert tool_names == EXPECTED_TOOLS


@pytest.mark.anyio
async def test_list_tools_with_output_schema_workaround_should_have_none_on_all_tools(
    client_session,
):
    """Regression: output_schema must be cleared so isError results pass convert_result.

    FastMCP sets output_schema from TypedDict return annotations. With it set,
    convert_result() validates structuredContent even for isError=True results —
    crashing with a ValidationError and hiding the user-friendly _mcp_error() message.
    The workaround in server.py clears output_schema/output_model on all tools.
    """
    result = await client_session.list_tools()
    for tool in result.tools:
        assert tool.outputSchema is None, (
            f"Tool {tool.name!r} has outputSchema set — "
            "the server.py output_schema workaround may have been removed."
        )


@pytest.mark.anyio
@pytest.mark.django_db
async def test_call_tool_with_empty_db_should_return_is_error_through_full_protocol_stack(
    client_session,
):
    """Regression: _mcp_error() message must survive convert_result() in the full stack.

    Calls a tool on an empty DB so it returns _mcp_error(), then verifies that the
    user-friendly text arrives intact at the client — not replaced by a Pydantic
    ValidationError from convert_result() validating structuredContent against outputSchema.
    """
    result = await client_session.call_tool("get_slow_requests", {"threshold_ms": 1.0})
    assert result.isError is True
    text = " ".join(c.text for c in result.content if hasattr(c, "text"))
    assert "No requests slower than" in text
