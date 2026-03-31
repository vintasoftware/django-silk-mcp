import json

import pytest


@pytest.mark.django_db
def test_get_overfetched_fields_with_no_matching_request_should_return_not_found_message(tool):
    result = tool("get_overfetched_fields", request_path="/api/nonexistent/")
    assert "No recorded requests matching" in result


@pytest.mark.django_db
def test_get_overfetched_fields_with_select_queries_should_return_columns_by_table(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id", "myapp_user"."email" FROM "myapp_user"')
    result = json.loads(tool("get_overfetched_fields", request_path="/api/test/"))
    assert "myapp_user" in result["sql_columns_by_table"]
    assert "id" in result["sql_columns_by_table"]["myapp_user"]
    assert "email" in result["sql_columns_by_table"]["myapp_user"]


@pytest.mark.django_db
def test_get_overfetched_fields_without_drf_should_indicate_unavailable_serializer(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    result = json.loads(tool("get_overfetched_fields", request_path="/api/test/"))
    # Without DRF or a resolvable URL, serializer_fields is a string message
    assert isinstance(result["serializer_fields"], str)


@pytest.mark.django_db
def test_get_overfetched_fields_with_only_non_select_queries_should_return_empty_columns(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='UPDATE "myapp_user" SET "name" = \'foo\' WHERE "id" = 1')
    result = json.loads(tool("get_overfetched_fields", request_path="/api/test/"))
    assert result["sql_columns_by_table"] == {}


@pytest.mark.django_db
def test_get_overfetched_fields_result_should_include_note(tool, silk_request, silk_query):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    result = json.loads(tool("get_overfetched_fields", request_path="/api/test/"))
    assert "note" in result
