from django_silk_mcp.helpers import (
    _check_limit,
    _check_request_id,
    _check_threshold_ms,
    _filter_project_frames,
    _normalize_query,
    _parse_columns_by_table,
    _requote_sql_for_explain,
    _resolve_request,
)

# ---------------------------------------------------------------------------
# _check_limit
# ---------------------------------------------------------------------------


def test_check_limit_with_zero_should_return_error():
    result = _check_limit("limit", 0)
    assert result is not None
    assert result.isError is True
    assert "limit" in result.content[0].text
    assert "at least 1" in result.content[0].text


def test_check_limit_with_negative_should_return_error():
    result = _check_limit("limit", -5)
    assert result is not None
    assert result.isError is True


def test_check_limit_with_above_max_should_return_error():
    result = _check_limit("limit", 501)
    assert result is not None
    assert result.isError is True
    assert "at most 500" in result.content[0].text


def test_check_limit_with_custom_max_exceeded_should_return_error():
    result = _check_limit("top_n", 101, max_val=100)
    assert result is not None
    assert result.isError is True
    assert "top_n" in result.content[0].text


def test_check_limit_with_valid_value_should_return_none():
    assert _check_limit("limit", 10) is None


def test_check_limit_with_max_value_should_return_none():
    assert _check_limit("limit", 500) is None


def test_check_limit_with_one_should_return_none():
    assert _check_limit("limit", 1) is None


# ---------------------------------------------------------------------------
# _check_threshold_ms
# ---------------------------------------------------------------------------


def test_check_threshold_ms_with_negative_should_return_error():
    result = _check_threshold_ms(-1.0)
    assert result is not None
    assert result.isError is True
    assert "threshold_ms" in result.content[0].text
    assert "non-negative" in result.content[0].text


def test_check_threshold_ms_with_zero_should_return_none():
    assert _check_threshold_ms(0.0) is None


def test_check_threshold_ms_with_positive_should_return_none():
    assert _check_threshold_ms(100.0) is None


# ---------------------------------------------------------------------------
# _check_request_id
# ---------------------------------------------------------------------------


def test_check_request_id_with_empty_string_should_return_none():
    assert _check_request_id("") is None


def test_check_request_id_with_valid_lowercase_uuid_should_return_none():
    assert _check_request_id("550e8400-e29b-41d4-a716-446655440000") is None


def test_check_request_id_with_valid_uppercase_uuid_should_return_none():
    assert _check_request_id("550E8400-E29B-41D4-A716-446655440000") is None


def test_check_request_id_with_invalid_string_should_return_error():
    result = _check_request_id("not-a-uuid")
    assert result is not None
    assert result.isError is True
    assert "request_id" in result.content[0].text
    assert "UUID" in result.content[0].text


def test_check_request_id_with_plain_integer_should_return_error():
    result = _check_request_id("12345")
    assert result is not None
    assert result.isError is True


def test_check_request_id_with_uuid_missing_dashes_should_return_error():
    result = _check_request_id("550e8400e29b41d4a716446655440000")
    assert result is not None
    assert result.isError is True


# ---------------------------------------------------------------------------
# _filter_project_frames
# ---------------------------------------------------------------------------


def test_filter_project_frames_with_empty_string_should_return_empty_list():
    assert _filter_project_frames("") == []


def test_filter_project_frames_with_project_frame_should_keep_it():
    traceback = (
        '  File "/app/myproject/views.py", line 42, in get\n    queryset = self.get_queryset()\n'
    )
    result = _filter_project_frames(traceback)
    assert 'File "/app/myproject/views.py", line 42, in get' in result
    assert "  → queryset = self.get_queryset()" in result


def test_filter_project_frames_with_site_packages_frame_should_strip_it():
    traceback = (
        '  File "/usr/local/lib/python3.11/site-packages/django/core/handlers/base.py",'
        " line 10, in get\n"
        "    pass\n"
    )
    assert _filter_project_frames(traceback) == []


def test_filter_project_frames_with_lib_python_frame_should_strip_it():
    traceback = '  File "/usr/local/lib/python3.11/threading.py", line 10, in run\n    pass\n'
    assert _filter_project_frames(traceback) == []


def test_filter_project_frames_with_mixed_frames_should_keep_only_project_frames():
    traceback = (
        '  File "/app/myproject/serializers.py", line 10, in to_representation\n'
        "    return super().to_representation(instance)\n"
        '  File "/usr/local/lib/python3.11/site-packages/rest_framework/serializers.py",'
        " line 500, in to_representation\n"
        "    pass\n"
        '  File "/app/myproject/helpers.py", line 5, in get_data\n'
        "    return data\n"
    )
    result = _filter_project_frames(traceback)
    assert any("serializers.py" in line for line in result)
    assert any("helpers.py" in line for line in result)
    assert not any("rest_framework" in line for line in result)


# ---------------------------------------------------------------------------
# _resolve_request
# ---------------------------------------------------------------------------


def test_resolve_request_with_no_path_and_no_id_should_return_none():
    assert _resolve_request() is None


# ---------------------------------------------------------------------------
# _parse_columns_by_table
# ---------------------------------------------------------------------------


def test_parse_columns_by_table_with_single_table_should_return_its_columns():
    sql = 'SELECT "myapp_user"."id", "myapp_user"."name" FROM "myapp_user"'
    result = _parse_columns_by_table(sql)
    assert result == {"myapp_user": ["id", "name"]}


def test_parse_columns_by_table_with_multiple_tables_should_group_by_table():
    sql = (
        'SELECT "myapp_order"."id", "myapp_user"."email" '
        'FROM "myapp_order" JOIN "myapp_user" ON ...'
    )
    result = _parse_columns_by_table(sql)
    assert "id" in result["myapp_order"]
    assert "email" in result["myapp_user"]


def test_parse_columns_by_table_with_repeated_column_should_deduplicate():
    sql = 'SELECT "myapp_user"."id", "myapp_user"."id" FROM "myapp_user"'
    result = _parse_columns_by_table(sql)
    assert result["myapp_user"].count("id") == 1


def test_parse_columns_by_table_with_where_clause_should_ignore_filter_columns():
    sql = 'SELECT "myapp_user"."id" FROM "myapp_user" WHERE "myapp_user"."status" = \'active\''
    result = _parse_columns_by_table(sql)
    assert result["myapp_user"] == ["id"]


def test_parse_columns_by_table_with_invalid_sql_should_return_empty_dict():
    assert _parse_columns_by_table("NOT A VALID SQL") == {}


# ---------------------------------------------------------------------------
# _normalize_query
# ---------------------------------------------------------------------------


def test_normalize_query_with_integer_literal_should_replace_with_placeholder():
    sql = "SELECT * FROM foo WHERE id = 42"
    assert "?" in _normalize_query(sql)
    assert "42" not in _normalize_query(sql)


def test_normalize_query_with_string_literal_should_replace_with_placeholder():
    sql = "SELECT * FROM foo WHERE name = 'bar'"
    assert "?" in _normalize_query(sql)
    assert "'bar'" not in _normalize_query(sql)


def test_normalize_query_with_uuid_literal_should_replace_with_placeholder():
    sql = "SELECT * FROM foo WHERE id = ed9a7e8d-1234-5678-abcd-000000000000"
    assert "?" in _normalize_query(sql)
    assert "ed9a7e8d" not in _normalize_query(sql)


def test_normalize_query_with_extra_whitespace_should_collapse_it():
    sql = "SELECT  *  FROM   foo"
    assert "  " not in _normalize_query(sql)


def test_normalize_query_with_same_structure_different_values_should_be_equal():
    sql1 = "SELECT * FROM foo WHERE id = 1"
    sql2 = "SELECT * FROM foo WHERE id = 99"
    assert _normalize_query(sql1) == _normalize_query(sql2)


def test_normalize_query_with_different_tables_should_not_be_equal():
    sql1 = "SELECT * FROM foo WHERE id = 1"
    sql2 = "SELECT * FROM bar WHERE id = 1"
    assert _normalize_query(sql1) != _normalize_query(sql2)


# ---------------------------------------------------------------------------
# _requote_sql_for_explain — one test per documented case
# ---------------------------------------------------------------------------


def test_requote_sql_for_explain_with_bare_uuid_should_wrap_in_quotes():
    sql = "SELECT * FROM foo WHERE id = ed9a7e8d-1234-5678-abcd-000000000000"
    assert "'ed9a7e8d-1234-5678-abcd-000000000000'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_empty_equality_param_should_add_empty_string():
    sql = "SELECT * FROM foo WHERE name = )"
    assert "= '')" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_unquoted_string_after_eq_should_quote_it():
    sql = "SELECT * FROM foo WHERE status = active AND other = 1"
    assert "= 'active'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_unquoted_multiword_string_after_eq_should_quote_it():
    sql = "SELECT * FROM foo WHERE origin = WIPO Madrid AND x = 1"
    assert "= 'WIPO Madrid'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_bare_in_list_should_quote_each_item():
    sql = "SELECT * FROM foo WHERE status IN (active, inactive)"
    assert "IN ('active', 'inactive')" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_multiword_in_list_should_quote_each_item():
    sql = "SELECT * FROM foo WHERE type IN (office action, watch)"
    result = _requote_sql_for_explain(sql)
    assert "'office action'" in result
    assert "'watch'" in result


def test_requote_sql_for_explain_with_unquoted_regex_arg_should_quote_it():
    sql = r"SELECT * FROM foo WHERE val ~ regexp_replace(x, \d+)"
    assert r"'\d+'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_bare_datetime_should_quote_it():
    sql = "SELECT * FROM foo WHERE created > 2026-03-24 11:14:03.4+00:00"
    assert "'2026-03-24 11:14:03.4+00:00'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_bare_date_should_quote_it():
    sql = "SELECT * FROM foo WHERE date = 2026-03-24"
    assert "'2026-03-24'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_empty_comma_arg_should_replace_with_empty_string():
    sql = "SELECT FUNC(x, , y) FROM foo"
    assert ", ''," in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_empty_aggregate_delimiter_should_add_empty_string():
    sql = "SELECT STRING_AGG(x, \n ORDER BY y) FROM foo"
    assert "'' ORDER BY" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_hyphenated_value_after_eq_should_quote_it():
    sql = "SELECT * FROM foo WHERE slug = hernany-costillas AND x = 1"
    assert "= 'hernany-costillas'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_unquoted_then_value_should_quote_it():
    sql = "SELECT CASE WHEN x = 1 THEN trademark ELSE other END FROM foo"
    assert "THEN 'trademark'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_multiword_then_value_should_quote_it():
    sql = "SELECT CASE WHEN x = 1 THEN United States ELSE other END FROM foo"
    assert "THEN 'United States'" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_empty_array_literal_should_replace_with_empty_array():
    sql = "SELECT * FROM foo WHERE ids = []::uuid[]"
    assert "'{}'::uuid[]" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_bare_text_cast_should_quote_identifier():
    sql = "SELECT (docket_id)::text FROM foo"
    assert "'docket_id'::text" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_bare_trailing_func_arg_should_quote_it():
    sql = "SELECT COALESCE(x, unknown) FROM foo"
    assert "COALESCE(x, 'unknown')" in _requote_sql_for_explain(sql)


def test_requote_sql_for_explain_with_already_quoted_string_should_not_double_quote():
    sql = "SELECT * FROM foo WHERE name = 'already_quoted'"
    assert _requote_sql_for_explain(sql).count("'already_quoted'") == 1


def test_requote_sql_for_explain_with_sql_keyword_after_eq_should_not_quote_it():
    # The guard fires when a keyword is captured by unquoted_string_after_eq_pattern
    # but that keyword is followed by THEN (only in that pattern's lookahead).
    # e.g. "= IS THEN" — IS is a SQL keyword and should not be quoted.
    sql = "SELECT CASE WHEN x = IS THEN other END FROM foo"
    result = _requote_sql_for_explain(sql)
    assert "= 'IS'" not in result


def test_requote_sql_for_explain_with_sql_keyword_in_then_clause_should_not_quote_it():
    # e.g. "THEN NULL" — NULL is a SQL keyword and must not be wrapped in quotes
    sql = "SELECT CASE WHEN x = 1 THEN NULL ELSE other END FROM foo"
    result = _requote_sql_for_explain(sql)
    assert "THEN 'NULL'" not in result


def test_requote_sql_for_explain_with_sql_keyword_as_trailing_func_arg_should_not_quote_it():
    # e.g. COALESCE(x, NULL) — NULL must not be quoted
    sql = "SELECT COALESCE(x, NULL) FROM foo"
    result = _requote_sql_for_explain(sql)
    assert "COALESCE(x, 'NULL')" not in result
    assert "COALESCE(x, NULL)" in result
