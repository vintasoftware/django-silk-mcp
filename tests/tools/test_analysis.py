import pytest

from tests.tools.conftest import assert_tool_error


def test_get_request_time_breakdown_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_request_time_breakdown", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


def test_get_duplicate_queries_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_duplicate_queries", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


def test_get_request_queries_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_request_queries", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


def test_get_query_sources_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_query_sources", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


@pytest.mark.django_db(databases=["default"])
def test_get_request_time_breakdown_with_no_matching_request_should_raise_error(tool):
    result = tool("get_request_time_breakdown", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_request_time_breakdown_with_db_bound_request_should_return_db_bound_verdict(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/db-bound/", time_taken=1000.0)
    silk_query(req, time_taken=800.0)  # 80% DB time
    result = tool("get_request_time_breakdown", request_path="/api/db-bound/")
    assert result["db_pct"] >= 60
    assert "DB-bound" in result["verdict"]


@pytest.mark.django_db(databases=["default"])
def test_get_request_time_breakdown_with_python_bound_request_should_return_python_bound_verdict(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/py-bound/", time_taken=1000.0)
    silk_query(req, time_taken=100.0)  # 10% DB time
    result = tool("get_request_time_breakdown", request_path="/api/py-bound/")
    assert result["python_pct"] > 60
    assert "Python-bound" in result["verdict"]


@pytest.mark.django_db(databases=["default"])
def test_get_request_time_breakdown_with_zero_total_time_should_return_zero_percentages(
    tool, silk_request
):
    silk_request(path="/api/test/", time_taken=0.0)
    result = tool("get_request_time_breakdown", request_path="/api/test/")
    assert result["db_pct"] == 0
    assert result["python_pct"] == 0


@pytest.mark.django_db(databases=["default"])
def test_get_request_time_breakdown_with_request_id_should_use_pinned_request(
    tool, silk_request, silk_query
):
    req1 = silk_request(path="/api/test/", time_taken=1000.0)
    silk_request(path="/api/test/", time_taken=500.0)
    silk_query(req1, time_taken=800.0)
    result = tool("get_request_time_breakdown", request_id=str(req1.id))
    assert result["total_ms"] == 1000.0


@pytest.mark.django_db(databases=["default"])
def test_get_duplicate_queries_with_no_matching_request_should_raise_error(tool):
    result = tool("get_duplicate_queries", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_duplicate_queries_with_no_duplicates_should_raise_error(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/clean/")
    silk_query(req, query="SELECT * FROM foo WHERE id = 1")
    silk_query(req, query="SELECT * FROM bar WHERE id = 2")
    result = tool("get_duplicate_queries", request_path="/api/clean/")
    assert_tool_error(result, "No duplicate queries detected")


@pytest.mark.django_db(databases=["default"])
def test_get_duplicate_queries_with_n1_pattern_should_return_grouped_duplicates(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/n1/")
    for i in range(3):
        silk_query(req, query=f"SELECT * FROM foo WHERE id = {i}")
    result = tool("get_duplicate_queries", request_path="/api/n1/")
    assert len(result) > 0
    assert result[0]["occurrences"] == 3


@pytest.mark.django_db(databases=["default"])
def test_get_duplicate_queries_with_request_id_should_use_pinned_request(
    tool, silk_request, silk_query
):
    req1 = silk_request(path="/api/test/")
    for i in range(3):
        silk_query(req1, query=f"SELECT * FROM foo WHERE id = {i}")
    silk_request(path="/api/test/")  # second request with no queries
    result = tool("get_duplicate_queries", request_id=str(req1.id))
    assert result[0]["occurrences"] == 3


@pytest.mark.django_db(databases=["default"])
def test_get_request_queries_with_no_matching_request_should_raise_error(tool):
    result = tool("get_request_queries", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_request_queries_with_multiple_queries_should_return_all_sql(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT * FROM foo")
    silk_query(req, query="SELECT * FROM bar")
    result = tool("get_request_queries", request_path="/api/test/")
    assert result["num_queries"] == 2
    sqls = [q["sql"] for q in result["queries"]]
    assert "SELECT * FROM foo" in sqls
    assert "SELECT * FROM bar" in sqls


@pytest.mark.django_db(databases=["default"])
def test_get_request_queries_with_summary_only_and_long_sql_should_return_truncated_preview(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT " + "x" * 200 + " FROM foo")
    result = tool("get_request_queries", request_path="/api/test/", summary_only=True)
    query = result["queries"][0]
    assert "sql_preview" in query
    assert "sql" not in query
    assert query["sql_preview"].endswith("...")


@pytest.mark.django_db(databases=["default"])
def test_get_request_queries_with_summary_only_and_short_sql_should_not_truncate(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query="SELECT 1")
    result = tool("get_request_queries", request_path="/api/test/", summary_only=True)
    query = result["queries"][0]
    assert not query["sql_preview"].endswith("...")


@pytest.mark.django_db(databases=["default"])
def test_get_request_queries_with_request_id_should_use_pinned_request(
    tool, silk_request, silk_query
):
    req1 = silk_request(path="/api/test/")
    silk_query(req1, query="SELECT * FROM foo")
    silk_request(path="/api/test/")  # second request with no queries
    result = tool("get_request_queries", request_id=str(req1.id))
    assert result["num_queries"] == 1


@pytest.mark.django_db(databases=["default"])
def test_get_query_sources_with_no_matching_request_should_raise_error(tool):
    result = tool("get_query_sources", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_query_sources_with_no_filter_should_return_all_queries(tool, silk_request, silk_query):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    silk_query(req, query='SELECT "myapp_order"."id" FROM "myapp_order"')
    result = tool("get_query_sources", request_path="/api/test/")
    assert len(result) == 2


@pytest.mark.django_db(databases=["default"])
def test_get_query_sources_with_table_filter_should_return_only_matching_queries(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    silk_query(req, query='SELECT "myapp_order"."id" FROM "myapp_order"')
    result = tool("get_query_sources", request_path="/api/test/", table_filter="myapp_user")
    assert len(result) == 1
    assert "myapp_user" in result[0]["sql_preview"]


@pytest.mark.django_db(databases=["default"])
def test_get_query_sources_with_project_traceback_should_include_project_frames(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(
        req,
        query="SELECT * FROM foo",
        traceback=(
            '  File "/app/myproject/views.py", line 10, in get\n    qs = Foo.objects.all()\n'
        ),
    )
    result = tool("get_query_sources", request_path="/api/test/")
    assert len(result[0]["project_frames"]) > 0
    assert any("views.py" in frame for frame in result[0]["project_frames"])


@pytest.mark.django_db(databases=["default"])
def test_get_query_sources_with_library_only_traceback_should_use_fallback_message(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(
        req,
        query="SELECT * FROM foo",
        traceback=(
            '  File "/usr/local/lib/python3.11/site-packages/django/db/models/query.py",'
            " line 10, in _fetch_all\n"
            "    pass\n"
        ),
    )
    result = tool("get_query_sources", request_path="/api/test/")
    assert result[0]["project_frames"] == ["(no project frames — triggered by Django internals)"]
