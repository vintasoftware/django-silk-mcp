import pytest

from tests.tools.conftest import assert_tool_error


def test_explain_slow_queries_with_invalid_request_id_should_raise_error(tool):
    result = tool("explain_slow_queries", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


def test_explain_slow_queries_with_negative_threshold_ms_should_raise_error(tool):
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=-10.0)
    assert_tool_error(result, "non-negative")


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_no_matching_request_should_raise_error(tool):
    result = tool("explain_slow_queries", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_no_slow_queries_should_raise_error(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT * FROM foo", time_taken=10.0)
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0)
    assert_tool_error(result, "No queries slower than")


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_default_threshold_and_fast_query_should_raise_error(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT * FROM foo", time_taken=10.0)
    result = tool("explain_slow_queries", request_path="/api/test/")
    assert_tool_error(result, "No queries slower than")


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_non_select_query_should_skip_it(tool, silk_request, silk_query):
    req = silk_request(path="/api/test/")
    silk_query(req, query="UPDATE foo SET x = 1", time_taken=200.0)
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0)
    assert len(result) == 1
    assert "Skipped" in result[0]["explain"]


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_select_query_should_return_explain_analyze_key(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT 1", time_taken=200.0)
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0)
    assert len(result) == 1
    assert "explain_analyze" in result[0]


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_select_query_should_include_time_ms_and_sql_preview(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT 1", time_taken=200.0)
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0)
    assert "time_ms" in result[0]
    assert "sql_preview" in result[0]


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_request_id_should_pin_to_specific_request(
    tool, silk_request, silk_query
):
    req1 = silk_request(path="/api/test/")
    silk_query(req1, query="SELECT 1", time_taken=200.0)
    silk_request(path="/api/test/")  # second request with no slow queries
    result = tool("explain_slow_queries", request_id=str(req1.id), threshold_ms=100.0)
    assert len(result) == 1


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_with_multiple_slow_queries_should_return_all_ordered_by_time(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT 1", time_taken=100.0)
    silk_query(req, query="SELECT 2", time_taken=300.0)
    silk_query(req, query="SELECT 3", time_taken=200.0)
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=50.0)
    assert len(result) == 3
    assert result[0]["time_ms"] >= result[1]["time_ms"] >= result[2]["time_ms"]


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_on_postgres_with_select_query_should_return_valid_plan(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/pg-explain/")
    silk_query(req, query="SELECT 1", time_taken=200.0)
    result = tool("explain_slow_queries", request_path="/api/pg-explain/", threshold_ms=100.0)
    assert len(result) == 1
    plan = result[0]["explain_analyze"]
    assert "Error running EXPLAIN" not in plan
    assert "cost=" in plan
    assert "actual time=" in plan


@pytest.mark.django_db(databases=["default"])
def test_explain_slow_queries_on_postgres_with_select_query_should_include_execution_time(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/pg-explain-timing/")
    silk_query(req, query="SELECT 1", time_taken=200.0)
    result = tool(
        "explain_slow_queries", request_path="/api/pg-explain-timing/", threshold_ms=100.0
    )
    plan = result[0]["explain_analyze"]
    assert "Execution Time:" in plan or "Planning Time:" in plan
