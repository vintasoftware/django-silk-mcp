import json

import pytest

from tests.integration.conftest import SAMPLE_CPROFILE


@pytest.mark.django_db
def test_get_python_profiles_with_no_matching_request_should_return_not_found_message(tool):
    result = tool("get_python_profiles", request_path="/api/nonexistent/")
    assert "No recorded requests matching" in result


@pytest.mark.django_db
def test_get_python_profiles_with_no_profile_data_should_return_no_silk_profile_message(
    tool, silk_request
):
    silk_request(path="/api/test/")
    result = tool("get_python_profiles", request_path="/api/test/")
    assert "No @silk_profile blocks recorded" in result


@pytest.mark.django_db
def test_get_python_profiles_with_profile_data_should_return_profile_blocks(
    tool, silk_request, silk_profile
):
    req = silk_request(path="/api/test/")
    silk_profile(req, name="my_func", time_taken=200.0)
    result = json.loads(tool("get_python_profiles", request_path="/api/test/"))
    assert len(result["profile_blocks"]) == 1
    assert result["profile_blocks"][0]["name"] == "my_func"
    assert result["profile_blocks"][0]["time_ms"] == 200.0


@pytest.mark.django_db
def test_get_python_profiles_with_request_id_should_use_pinned_request(
    tool, silk_request, silk_profile
):
    req1 = silk_request(path="/api/test/")
    silk_request(path="/api/test/")
    silk_profile(req1, name="func_on_req1")
    result = json.loads(tool("get_python_profiles", request_id=str(req1.id)))
    assert result["profile_blocks"][0]["name"] == "func_on_req1"


@pytest.mark.django_db
def test_get_cprofile_hotspots_with_no_matching_request_should_return_not_found_message(tool):
    result = tool("get_cprofile_hotspots", request_path="/api/nonexistent/")
    assert "No recorded requests matching" in result


@pytest.mark.django_db
def test_get_cprofile_hotspots_with_no_pyprofile_should_return_no_cprofile_message(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile="")
    result = tool("get_cprofile_hotspots", request_path="/api/test/")
    assert "No cProfile data" in result


@pytest.mark.django_db
def test_get_cprofile_hotspots_with_pyprofile_data_should_return_ranked_functions(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = json.loads(tool("get_cprofile_hotspots", request_path="/api/test/"))
    assert len(result["top_functions_by_cumtime"]) > 0
    assert "location" in result["top_functions_by_cumtime"][0]
    assert "cumtime_s" in result["top_functions_by_cumtime"][0]


@pytest.mark.django_db
def test_get_cprofile_hotspots_with_project_only_true_should_strip_site_packages(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = json.loads(
        tool("get_cprofile_hotspots", request_path="/api/test/", project_only=True)
    )
    locations = [f["location"] for f in result["top_functions_by_cumtime"]]
    assert not any("site-packages" in loc for loc in locations)
    assert not any("{built-in" in loc for loc in locations)


@pytest.mark.django_db
def test_get_cprofile_hotspots_with_project_only_false_should_include_all_frames(
    tool, silk_request
):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = json.loads(
        tool("get_cprofile_hotspots", request_path="/api/test/", project_only=False)
    )
    locations = [f["location"] for f in result["top_functions_by_cumtime"]]
    assert any("site-packages" in loc or "{built-in" in loc for loc in locations)


@pytest.mark.django_db
def test_get_cprofile_hotspots_with_top_n_should_limit_results(tool, silk_request):
    silk_request(path="/api/test/", pyprofile=SAMPLE_CPROFILE)
    result = json.loads(
        tool("get_cprofile_hotspots", request_path="/api/test/", top_n=1, project_only=False)
    )
    assert len(result["top_functions_by_cumtime"]) == 1
