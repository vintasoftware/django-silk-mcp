from datetime import UTC, datetime

import pytest
from asgiref.sync import async_to_sync
from mcp.types import CallToolResult
from model_bakery import baker

from django_silk_mcp.server import create_server


def assert_tool_error(result: object, match: str) -> None:
    """Assert that a tool returned an isError=True CallToolResult containing match."""
    assert isinstance(result, CallToolResult), f"Expected CallToolResult, got {type(result)}"
    assert result.isError is True, "Expected isError=True"
    error_text = " ".join(c.text for c in result.content if hasattr(c, "text"))
    assert match in error_text, f"Expected {match!r} in error text: {error_text!r}"


@pytest.fixture(scope="session")
def mcp_server():
    return create_server()


@pytest.fixture(scope="session")
def tool(mcp_server):
    """Return a callable that invokes a registered tool by name.

    Calls tool.fn directly rather than going through server.call_tool() because
    async_to_sync(call_tool) spawns a new thread that bypasses Django's test-transaction
    isolation (the tool's DB queries run outside the per-test rollback boundary).

    The convert_result() path (where the _mcp_error bug lived) is covered separately
    by test_mcp_error_passes_through_convert_result in this module.
    """

    def _tool(name, **kwargs):
        return async_to_sync(mcp_server._tool_manager._tools[name].fn)(**kwargs)

    return _tool


@pytest.fixture
def silk_request(db):
    def _make(**kwargs):
        kwargs.setdefault("path", "/api/test/")
        kwargs.setdefault("method", "GET")
        kwargs.setdefault("time_taken", 500.0)
        kwargs.setdefault("num_sql_queries", 0)
        kwargs.setdefault("start_time", datetime.now(tz=UTC))
        return baker.make("silk.Request", **kwargs)

    return _make


@pytest.fixture
def silk_query(db):
    def _make(request, **kwargs):
        kwargs.setdefault("query", "SELECT 1")
        kwargs.setdefault("time_taken", 10.0)
        return baker.make("silk.SQLQuery", request=request, **kwargs)

    return _make


@pytest.fixture
def silk_profile(db):
    def _make(request, **kwargs):
        kwargs.setdefault("name", "test_profile")
        kwargs.setdefault("func_name", "my_function")
        kwargs.setdefault("time_taken", 100.0)
        kwargs.setdefault("exception_raised", False)
        return baker.make("silk.Profile", request=request, **kwargs)

    return _make


def test_mcp_error_passes_through_convert_result(mcp_server):
    """Regression: _mcp_error() must survive convert_result() for every tool.

    FastMCP's convert_result() validates CallToolResult.structuredContent against
    output_schema even when isError=True, replacing the user-friendly message with an
    internal Pydantic ValidationError. The fix in server.py clears output_schema on all
    tools; this test ensures that fix is not accidentally removed.
    """
    from mcp.types import TextContent

    error_result = CallToolResult(
        content=[TextContent(type="text", text="test error message")],
        isError=True,
    )
    for tool_name, tool_obj in mcp_server._tool_manager._tools.items():
        try:
            converted = tool_obj.fn_metadata.convert_result(error_result)
        except Exception as exc:
            pytest.fail(
                f"Tool '{tool_name}': convert_result raised {type(exc).__name__} for an "
                f"isError=True result — _mcp_error() messages will be lost. "
                f"Check the output_schema workaround in server.py. Error: {exc}"
            )
        assert converted is error_result, (
            f"Tool '{tool_name}': convert_result must return the CallToolResult unchanged"
        )


MALFORMED_CPROFILE = """\
         1 function calls in 0.001 seconds

   Ordered by: cumulative time

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1 INVALID LINE MISSING FIELDS
"""

STDLIB_ONLY_CPROFILE = """\
         2 function calls in 0.001 seconds

   Ordered by: cumulative time

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    0.001    0.001    0.001    0.001 /usr/local/lib/python3.11/site-packages/django/core/handlers/base.py:10(get_response)  # noqa: E501
        1    0.000    0.000    0.000    0.000 {built-in method builtins.exec}
"""

SAMPLE_CPROFILE = """\
         5 function calls in 0.003 seconds

   Ordered by: cumulative time

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    0.002    0.002    0.003    0.003 /app/myproject/views.py:42(get_queryset)
        1    0.001    0.001    0.001    0.001 /app/myproject/serializers.py:10(to_representation)
        2    0.000    0.000    0.000    0.000 /usr/local/lib/python3.11/site-packages/django/db/models/sql/compiler.py:100(_fetch_all)  # noqa: E501
        1    0.000    0.000    0.000    0.000 {built-in method builtins.exec}
"""
