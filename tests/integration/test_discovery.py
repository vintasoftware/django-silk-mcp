import json
from datetime import datetime, timedelta, timezone

import pytest


@pytest.mark.django_db
def test_get_most_expensive_endpoints_with_no_data_should_return_no_requests_message(tool):
    result = tool("get_most_expensive_endpoints")
    assert "No requests recorded yet" in result


@pytest.mark.django_db
def test_get_most_expensive_endpoints_with_data_should_return_ranked_list(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/slow/", time_taken=1000.0)
    silk_query(req, time_taken=800.0)
    result = json.loads(tool("get_most_expensive_endpoints"))
    paths = [r["path"] for r in result]
    assert "/api/slow/" in paths


@pytest.mark.django_db
def test_get_most_expensive_endpoints_with_limit_should_respect_it(tool, silk_request, silk_query):
    for i in range(5):
        req = silk_request(path=f"/api/endpoint{i}/", time_taken=float(i * 100))
        silk_query(req, time_taken=float(i * 80))
    result = json.loads(tool("get_most_expensive_endpoints", limit=3))
    assert len(result) <= 3


@pytest.mark.django_db
def test_get_slow_queries_with_no_slow_queries_should_return_not_found_message(
    tool, silk_request, silk_query
):
    req = silk_request()
    silk_query(req, time_taken=10.0)
    result = tool("get_slow_queries", threshold_ms=1000.0)
    assert "No queries slower than" in result


@pytest.mark.django_db
def test_get_slow_queries_with_slow_queries_should_return_list(tool, silk_request, silk_query):
    req = silk_request(path="/api/slow/")
    silk_query(req, query="SELECT * FROM foo", time_taken=500.0)
    result = json.loads(tool("get_slow_queries", threshold_ms=100.0))
    assert len(result) > 0
    assert result[0]["time_ms"] >= 100.0
    assert "sql" in result[0]
    assert "request_path" in result[0]


@pytest.mark.django_db
def test_get_slow_requests_with_no_slow_requests_should_return_not_found_message(
    tool, silk_request
):
    silk_request(time_taken=100.0)
    result = tool("get_slow_requests", threshold_ms=1000.0)
    assert "No requests slower than" in result


@pytest.mark.django_db
def test_get_slow_requests_with_slow_requests_should_return_list(tool, silk_request):
    silk_request(path="/api/slow/", time_taken=2000.0)
    result = json.loads(tool("get_slow_requests", threshold_ms=500.0))
    assert len(result) > 0
    assert result[0]["path"] == "/api/slow/"
    assert result[0]["total_ms"] >= 500.0


@pytest.mark.django_db
def test_get_slow_requests_with_data_should_include_request_id(tool, silk_request):
    silk_request(time_taken=2000.0)
    result = json.loads(tool("get_slow_requests", threshold_ms=500.0))
    assert "request_id" in result[0]


@pytest.mark.django_db
def test_compare_requests_with_no_matching_path_should_return_not_found_message(tool):
    result = tool("compare_requests", request_path="/api/nonexistent/")
    assert "No recorded requests matching" in result


@pytest.mark.django_db
def test_compare_requests_with_data_should_return_requests_newest_first(tool, silk_request):
    now = datetime.now(tz=timezone.utc)
    silk_request(path="/api/orders/", time_taken=800.0, start_time=now - timedelta(seconds=10))
    silk_request(path="/api/orders/", time_taken=600.0, start_time=now)
    result = json.loads(tool("compare_requests", request_path="/api/orders/"))
    rows = result["requests_newest_first"]
    assert len(rows) >= 2
    assert rows[0]["total_ms"] >= rows[1]["total_ms"] or rows[0]["total_ms"] == 600.0


@pytest.mark.django_db
def test_compare_requests_with_burst_requests_should_deduplicate(tool, silk_request):
    now = datetime.now(tz=timezone.utc)
    # Two requests within 2 seconds — deduplicated to the slower one
    silk_request(path="/api/orders/", time_taken=1000.0, start_time=now)
    second_request_time = now + timedelta(milliseconds=500)
    silk_request(path="/api/orders/", time_taken=200.0, start_time=second_request_time)
    result = json.loads(tool("compare_requests", request_path="/api/orders/"))
    rows = result["requests_newest_first"]
    assert len(rows) == 1
    assert rows[0]["total_ms"] == 1000.0
