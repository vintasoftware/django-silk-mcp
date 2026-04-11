from datetime import UTC, datetime, timedelta

import pytest

from tests.tools.conftest import assert_tool_error


def test_get_most_expensive_endpoints_with_zero_limit_should_raise_error(tool):
    result = tool("get_most_expensive_endpoints", limit=0)
    assert_tool_error(result, "at least 1")


def test_get_most_expensive_endpoints_with_negative_limit_should_raise_error(tool):
    result = tool("get_most_expensive_endpoints", limit=-1)
    assert_tool_error(result, "at least 1")


def test_get_slow_queries_with_negative_threshold_ms_should_raise_error(tool):
    result = tool("get_slow_queries", threshold_ms=-1.0)
    assert_tool_error(result, "non-negative")


def test_get_slow_queries_with_zero_limit_should_raise_error(tool):
    result = tool("get_slow_queries", limit=0)
    assert_tool_error(result, "at least 1")


def test_get_slow_requests_with_negative_threshold_ms_should_raise_error(tool):
    result = tool("get_slow_requests", threshold_ms=-50.0)
    assert_tool_error(result, "non-negative")


def test_get_slow_requests_with_zero_limit_should_raise_error(tool):
    result = tool("get_slow_requests", limit=0)
    assert_tool_error(result, "at least 1")


def test_compare_requests_with_zero_limit_should_raise_error(tool):
    result = tool("compare_requests", request_path="/api/test/", limit=0)
    assert_tool_error(result, "at least 1")


def test_compare_requests_with_negative_limit_should_raise_error(tool):
    result = tool("compare_requests", request_path="/api/test/", limit=-3)
    assert_tool_error(result, "at least 1")


@pytest.mark.django_db(databases=["default"])
def test_get_most_expensive_endpoints_with_no_data_should_raise_error(tool):
    result = tool("get_most_expensive_endpoints")
    assert_tool_error(result, "No requests recorded yet")


@pytest.mark.django_db(databases=["default"])
def test_get_most_expensive_endpoints_with_data_should_return_ranked_list(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/slow/", time_taken=1000.0)
    silk_query(req, time_taken=800.0)
    result = tool("get_most_expensive_endpoints")
    assert len(result) > 0
    paths = [r["path"] for r in result]
    assert "/api/slow/" in paths


@pytest.mark.django_db(databases=["default"])
def test_get_most_expensive_endpoints_with_data_should_include_expected_fields(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/fields/", time_taken=500.0)
    silk_query(req, time_taken=200.0)
    result = tool("get_most_expensive_endpoints")
    row = next(r for r in result if r["path"] == "/api/fields/")
    assert "path" in row
    assert "method" in row
    assert "avg_total_ms" in row
    assert "avg_db_ms" in row
    assert "avg_python_ms" in row
    assert "avg_query_count" in row
    assert "request_count" in row


@pytest.mark.django_db(databases=["default"])
def test_get_most_expensive_endpoints_with_multiple_endpoints_should_order_by_db_time_descending(
    tool, silk_request, silk_query
):
    req_cheap = silk_request(path="/api/cheap/", time_taken=200.0)
    silk_query(req_cheap, time_taken=50.0)
    req_expensive = silk_request(path="/api/expensive/", time_taken=1000.0)
    silk_query(req_expensive, time_taken=900.0)
    result = tool("get_most_expensive_endpoints")
    paths = [r["path"] for r in result]
    assert paths.index("/api/expensive/") < paths.index("/api/cheap/")


@pytest.mark.django_db(databases=["default"])
def test_get_most_expensive_endpoints_with_limit_should_respect_it(tool, silk_request, silk_query):
    for i in range(5):
        req = silk_request(path=f"/api/endpoint{i}/", time_taken=float(i * 100))
        silk_query(req, time_taken=float(i * 80))
    result = tool("get_most_expensive_endpoints", limit=3)
    assert len(result) <= 3


@pytest.mark.django_db(databases=["default"])
def test_get_slow_queries_with_no_slow_queries_should_raise_error(tool, silk_request, silk_query):
    req = silk_request()
    silk_query(req, time_taken=10.0)
    result = tool("get_slow_queries", threshold_ms=1000.0)
    assert_tool_error(result, "No queries slower than")


@pytest.mark.django_db(databases=["default"])
def test_get_slow_queries_with_slow_queries_should_return_list(tool, silk_request, silk_query):
    req = silk_request(path="/api/slow/")
    silk_query(req, query="SELECT * FROM foo", time_taken=500.0)
    result = tool("get_slow_queries", threshold_ms=100.0)
    assert len(result) > 0
    assert result[0]["time_ms"] >= 100.0
    assert "sql" in result[0]
    assert "request_path" in result[0]
    assert "request_id" in result[0]
    assert "request_method" in result[0]


@pytest.mark.django_db(databases=["default"])
def test_get_slow_queries_with_multiple_queries_should_order_by_time_descending(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/slow/")
    silk_query(req, time_taken=200.0)
    silk_query(req, time_taken=800.0)
    result = tool("get_slow_queries", threshold_ms=100.0)
    times = [r["time_ms"] for r in result]
    assert times == sorted(times, reverse=True)


@pytest.mark.django_db(databases=["default"])
def test_get_slow_queries_with_limit_should_respect_it(tool, silk_request, silk_query):
    req = silk_request(path="/api/slow/")
    for i in range(5):
        silk_query(req, time_taken=float(200 + i * 100))
    result = tool("get_slow_queries", threshold_ms=100.0, limit=3)
    assert len(result) <= 3


@pytest.mark.django_db(databases=["default"])
def test_get_slow_queries_with_default_threshold_should_raise_error(tool, silk_request, silk_query):
    req = silk_request()
    silk_query(req, time_taken=50.0)
    result = tool("get_slow_queries")
    assert_tool_error(result, "No queries slower than")


@pytest.mark.django_db(databases=["default"])
def test_get_slow_requests_with_no_slow_requests_should_raise_error(tool, silk_request):
    silk_request(time_taken=100.0)
    result = tool("get_slow_requests", threshold_ms=1000.0)
    assert_tool_error(result, "No requests slower than")


@pytest.mark.django_db(databases=["default"])
def test_get_slow_requests_with_slow_requests_should_return_list(tool, silk_request):
    silk_request(path="/api/slow/", time_taken=2000.0)
    result = tool("get_slow_requests", threshold_ms=500.0)
    assert len(result) > 0
    assert result[0]["path"] == "/api/slow/"
    assert result[0]["total_ms"] >= 500.0
    assert "request_id" in result[0]
    assert "method" in result[0]
    assert "db_ms" in result[0]
    assert "python_ms" in result[0]
    assert "num_queries" in result[0]
    assert "start_time" in result[0]


@pytest.mark.django_db(databases=["default"])
def test_get_slow_requests_with_multiple_requests_should_order_by_total_time_descending(
    tool, silk_request
):
    silk_request(path="/api/medium/", time_taken=600.0)
    silk_request(path="/api/very-slow/", time_taken=2000.0)
    result = tool("get_slow_requests", threshold_ms=500.0)
    total_times = [r["total_ms"] for r in result]
    assert total_times == sorted(total_times, reverse=True)


@pytest.mark.django_db(databases=["default"])
def test_get_slow_requests_with_limit_should_respect_it(tool, silk_request):
    for i in range(5):
        silk_request(path=f"/api/slow{i}/", time_taken=float(1000 + i * 100))
    result = tool("get_slow_requests", threshold_ms=500.0, limit=3)
    assert len(result) <= 3


@pytest.mark.django_db(databases=["default"])
def test_get_slow_requests_with_default_threshold_should_raise_error(tool, silk_request):
    silk_request(time_taken=100.0)
    result = tool("get_slow_requests")
    assert_tool_error(result, "No requests slower than")


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_no_matching_path_should_raise_error(tool):
    result = tool("compare_requests", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_data_should_return_requests_newest_first(tool, silk_request):
    now = datetime.now(tz=UTC)
    silk_request(path="/api/orders/", time_taken=800.0, start_time=now - timedelta(seconds=10))
    silk_request(path="/api/orders/", time_taken=600.0, start_time=now)
    result = tool("compare_requests", request_path="/api/orders/")
    rows = result["requests_newest_first"]
    assert len(rows) == 2
    # Newest first: the request started at `now` should appear before the older one
    assert rows[0]["start_time"] > rows[1]["start_time"]


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_data_should_include_expected_fields(tool, silk_request):
    silk_request(path="/api/orders/", time_taken=600.0)
    result = tool("compare_requests", request_path="/api/orders/")
    assert "path" in result
    assert "requests_newest_first" in result
    assert "note" in result
    assert "tip" in result
    row = result["requests_newest_first"][0]
    assert "request_id" in row
    assert "start_time" in row
    assert "method" in row
    assert "total_ms" in row
    assert "db_ms" in row
    assert "python_ms" in row
    assert "num_queries" in row


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_partial_path_should_match_requests(tool, silk_request):
    silk_request(path="/api/orders/123/", time_taken=500.0)
    result = tool("compare_requests", request_path="/api/orders/")
    rows = result["requests_newest_first"]
    assert len(rows) == 1


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_limit_should_respect_it(tool, silk_request):
    now = datetime.now(tz=UTC)
    for i in range(6):
        silk_request(
            path="/api/orders/",
            time_taken=500.0,
            start_time=now - timedelta(seconds=i * 10),
        )
    result = tool("compare_requests", request_path="/api/orders/", limit=3)
    rows = result["requests_newest_first"]
    assert len(rows) <= 3


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_burst_requests_should_deduplicate(tool, silk_request):
    now = datetime.now(tz=UTC)
    # Two requests within 2 seconds — deduplicated to the slower one
    silk_request(path="/api/orders/", time_taken=1000.0, start_time=now)
    silk_request(
        path="/api/orders/", time_taken=200.0, start_time=now + timedelta(milliseconds=500)
    )
    result = tool("compare_requests", request_path="/api/orders/")
    rows = result["requests_newest_first"]
    assert len(rows) == 1
    assert rows[0]["total_ms"] == 1000.0


@pytest.mark.django_db(databases=["default"])
def test_compare_requests_with_well_separated_requests_should_keep_all(tool, silk_request):
    now = datetime.now(tz=UTC)
    silk_request(path="/api/orders/", time_taken=500.0, start_time=now - timedelta(seconds=5))
    silk_request(path="/api/orders/", time_taken=700.0, start_time=now)
    result = tool("compare_requests", request_path="/api/orders/")
    rows = result["requests_newest_first"]
    assert len(rows) == 2
