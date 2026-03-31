import json

import pytest


@pytest.mark.django_db
def test_explain_slow_queries_with_no_matching_request_should_return_not_found_message(tool):
    result = tool("explain_slow_queries", request_path="/api/nonexistent/")
    assert "No recorded requests matching" in result


@pytest.mark.django_db
def test_explain_slow_queries_with_no_slow_queries_should_return_no_slow_queries_message(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT * FROM foo", time_taken=10.0)
    result = tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0)
    assert "No queries slower than" in result


@pytest.mark.django_db
def test_explain_slow_queries_with_non_select_query_should_skip_it(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="UPDATE foo SET x = 1", time_taken=200.0)
    result = json.loads(tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0))
    assert len(result) == 1
    assert "Skipped" in result[0]["explain"]


@pytest.mark.django_db
def test_explain_slow_queries_with_select_query_should_return_explain_key(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT 1", time_taken=200.0)
    result = json.loads(tool("explain_slow_queries", request_path="/api/test/", threshold_ms=100.0))
    assert len(result) == 1
    # On SQLite the EXPLAIN ANALYZE syntax is not supported — the error is caught gracefully
    assert "explain_analyze" in result[0]
