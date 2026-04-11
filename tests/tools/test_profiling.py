import pytest

from tests.tools.conftest import (
    MALFORMED_CPROFILE,
    SAMPLE_CPROFILE,
    STDLIB_ONLY_CPROFILE,
    assert_tool_error,
)


def test_get_python_profiles_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_python_profiles", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


def test_get_cprofile_hotspots_with_invalid_request_id_should_raise_error(tool):
    result = tool("get_cprofile_hotspots", request_id="not-a-uuid")
    assert_tool_error(result, "UUID")


def test_get_cprofile_hotspots_with_zero_top_n_should_raise_error(tool):
    result = tool("get_cprofile_hotspots", request_path="/api/test/", top_n=0)
    assert_tool_error(result, "at least 1")


def test_get_cprofile_hotspots_with_negative_top_n_should_raise_error(tool):
    result = tool("get_cprofile_hotspots", request_path="/api/test/", top_n=-5)
    assert_tool_error(result, "at least 1")


@pytest.mark.django_db(databases=["default"])
def test_get_python_profiles_with_no_matching_request_should_raise_error(tool):
    result = tool("get_python_profiles", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_python_profiles_with_no_profile_data_should_raise_error(tool, silk_request):
    silk_request(path="/api/test/")
    result = tool("get_python_profiles", request_path="/api/test/")
    assert_tool_error(result, "No @silk_profile blocks recorded")


@pytest.mark.django_db(databases=["default"])
def test_get_python_profiles_with_profile_data_should_return_profile_blocks(
    tool, silk_request, silk_profile
):
    req = silk_request(path="/api/test/")
    silk_profile(req, name="my_func", time_taken=200.0, exception_raised=False)
    result = tool("get_python_profiles", request_path="/api/test/")
    block = result["profile_blocks"][0]
    assert block["name"] == "my_func"
    assert block["time_ms"] == 200.0
    assert block["db_ms"] == 0.0
    assert block["python_ms"] == 200.0
    assert block["num_queries"] == 0
    assert block["exception_raised"] is False
    assert "tip" in result


@pytest.mark.django_db(databases=["default"])
def test_get_python_profiles_with_attached_queries_should_compute_db_ms_and_num_queries(
    tool, silk_request, silk_query, silk_profile
):
    req = silk_request(path="/api/test/")
    q1 = silk_query(req, time_taken=30.0)
    q2 = silk_query(req, time_taken=20.0)
    profile = silk_profile(req, name="my_func", time_taken=100.0)
    profile.queries.set([q1, q2])
    result = tool("get_python_profiles", request_path="/api/test/")
    block = result["profile_blocks"][0]
    assert block["db_ms"] == 50.0
    assert block["num_queries"] == 2
    assert block["python_ms"] == 50.0


@pytest.mark.django_db(databases=["default"])
def test_get_python_profiles_with_multiple_profiles_should_return_sorted_by_time_descending(
    tool, silk_request, silk_profile
):
    req = silk_request(path="/api/test/")
    silk_profile(req, name="slow_func", time_taken=300.0)
    silk_profile(req, name="fast_func", time_taken=100.0)
    result = tool("get_python_profiles", request_path="/api/test/")
    times = [b["time_ms"] for b in result["profile_blocks"]]
    assert times == sorted(times, reverse=True)


@pytest.mark.django_db(databases=["default"])
def test_get_python_profiles_with_request_id_should_use_pinned_request(
    tool, silk_request, silk_profile
):
    req1 = silk_request(path="/api/test/")
    silk_request(path="/api/test/")
    silk_profile(req1, name="func_on_req1")
    result = tool("get_python_profiles", request_id=str(req1.id))
    assert result["profile_blocks"][0]["name"] == "func_on_req1"


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_no_matching_request_should_raise_error(tool):
    result = tool("get_cprofile_hotspots", request_path="/api/nonexistent/")
    assert_tool_error(result, "No recorded requests matching")


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_no_pyprofile_should_raise_error(tool, silk_request):
    silk_request(path="/api/test/", pyprofile="")
    result = tool("get_cprofile_hotspots", request_path="/api/test/")
    assert_tool_error(result, "No cProfile data")


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_pyprofile_data_should_return_all_expected_fields(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", project_only=False)
    assert len(result["top_functions_by_cumtime"]) > 0
    entry = result["top_functions_by_cumtime"][0]
    assert "location" in entry
    assert "cumtime_s" in entry
    assert "tottime_s" in entry
    assert "ncalls" in entry
    assert "note" in result


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_pyprofile_data_should_sort_by_cumtime_descending(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", project_only=False)
    cumtimes = [f["cumtime_s"] for f in result["top_functions_by_cumtime"]]
    assert cumtimes == sorted(cumtimes, reverse=True)


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_project_only_true_should_strip_site_packages(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", project_only=True)
    locations = [f["location"] for f in result["top_functions_by_cumtime"]]
    assert not any("site-packages" in loc for loc in locations)
    assert not any("{built-in" in loc for loc in locations)


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_project_only_false_should_include_all_frames(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", project_only=False)
    locations = [f["location"] for f in result["top_functions_by_cumtime"]]
    assert any("site-packages" in loc or "{built-in" in loc for loc in locations)


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_project_only_true_and_no_project_frames_should_raise_error(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=STDLIB_ONLY_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", project_only=True)
    assert_tool_error(result, "No functions found")


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_top_n_should_limit_results(tool, silk_request):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", top_n=1, project_only=False)
    assert len(result["top_functions_by_cumtime"]) == 1


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_request_id_should_use_pinned_request(tool, silk_request):
    req1 = silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    silk_request(path="/api/test/", pyprofile="")  # second request, no cprofile data
    result = tool("get_cprofile_hotspots", request_id=str(req1.id))
    assert len(result["top_functions_by_cumtime"]) > 0


@pytest.mark.django_db(databases=["default"])
def test_get_cprofile_hotspots_with_malformed_lines_should_raise_error(tool, silk_request):
    silk_request(path="/api/test/", pyprofile=MALFORMED_CPROFILE)
    result = tool("get_cprofile_hotspots", request_path="/api/test/", project_only=False)
    assert_tool_error(result, "No functions found")
