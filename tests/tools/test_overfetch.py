from unittest.mock import patch

import pytest

from tests.tools.conftest import assert_tool_error


def test_get_overfetched_fields_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_overfetched_fields", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_no_matching_request_should_raise_error(tool):
    result = tool("get_overfetched_fields", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_select_queries_should_return_columns_by_table(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id", "myapp_user"."email" FROM "myapp_user"')
    result = tool("get_overfetched_fields", request_path="/api/test/")
    assert "myapp_user" in result["sql_columns_by_table"]
    assert "id" in result["sql_columns_by_table"]["myapp_user"]
    assert "email" in result["sql_columns_by_table"]["myapp_user"]


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_select_queries_should_include_path_and_note_keys(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    result = tool("get_overfetched_fields", request_path="/api/test/")
    assert result["path"] == "/api/test/"
    assert "note" in result


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_drf_unavailable_should_indicate_unavailable_serializer(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    result = tool("get_overfetched_fields", request_path="/api/test/")
    assert isinstance(result["serializer_fields"], str)


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_only_non_select_queries_should_return_empty_columns(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='UPDATE "myapp_user" SET "name" = \'foo\' WHERE "id" = 1')
    result = tool("get_overfetched_fields", request_path="/api/test/")
    assert result["sql_columns_by_table"] == {}


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_multiple_select_queries_should_deduplicate_columns(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id", "myapp_user"."email" FROM "myapp_user"')
    silk_query(req, query='SELECT "myapp_user"."id", "myapp_user"."name" FROM "myapp_user"')
    result = tool("get_overfetched_fields", request_path="/api/test/")
    cols = result["sql_columns_by_table"]["myapp_user"]
    assert cols.count("id") == 1
    assert "email" in cols
    assert "name" in cols


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_mixed_queries_should_only_include_select_columns(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    silk_query(req, query='UPDATE "myapp_user" SET "email" = \'x\' WHERE "id" = 1')
    result = tool("get_overfetched_fields", request_path="/api/test/")
    cols = result["sql_columns_by_table"].get("myapp_user", [])
    assert "id" in cols
    assert "email" not in cols


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_request_id_should_pin_to_specific_request(
    tool, silk_request, silk_query
):
    req1 = silk_request(path="/api/test/")
    silk_query(req1, query='SELECT "myapp_user"."id" FROM "myapp_user"')
    silk_request(path="/api/test/")  # second request with no queries
    result = tool("get_overfetched_fields", request_id=str(req1.id))
    assert "myapp_user" in result["sql_columns_by_table"]


@pytest.mark.django_db(databases=["default"])
def test_get_overfetched_fields_with_resolved_serializer_should_return_field_list(
    tool, silk_request, silk_query
):
    req = silk_request(path="/api/test/")
    silk_query(req, query='SELECT "myapp_user"."id", "myapp_user"."secret" FROM "myapp_user"')
    with (
        patch("django_silk_mcp.tools.overfetch.HAS_DRF", True),
        patch("django_silk_mcp.tools.overfetch._get_serializer_fields", return_value=["id"]),
    ):
        result = tool("get_overfetched_fields", request_path="/api/test/")
    assert result["serializer_fields"] == ["id"]
