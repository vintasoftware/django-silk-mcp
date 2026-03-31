from unittest.mock import MagicMock, patch

from django_silk_mcp.helpers import _get_serializer_fields


def _make_resolve_result(view_cls=None, view_class=None):
    func = MagicMock()
    func.cls = view_cls
    func.view_class = view_class
    match = MagicMock()
    match.func = func
    return match


def test_get_serializer_fields_with_unresolvable_url_should_return_none():
    with patch("django_silk_mcp.helpers.resolve", side_effect=Exception("no match")):
        assert _get_serializer_fields("/api/nonexistent/") is None


def test_get_serializer_fields_with_view_without_serializer_class_should_return_none():
    view_cls = MagicMock(spec=[])  # no serializer_class attribute
    match = _make_resolve_result(view_cls=view_cls)
    with patch("django_silk_mcp.helpers.resolve", return_value=match):
        assert _get_serializer_fields("/api/test/") is None


def test_get_serializer_fields_with_view_without_cls_or_view_class_should_return_none():
    func = MagicMock(spec=[])  # no cls or view_class
    match = MagicMock()
    match.func = func
    with patch("django_silk_mcp.helpers.resolve", return_value=match):
        assert _get_serializer_fields("/api/test/") is None


def test_get_serializer_fields_with_viewset_with_serializer_should_return_field_names():
    serializer_instance = MagicMock()
    serializer_instance.fields.keys.return_value = ["id", "name", "email"]
    serializer_cls = MagicMock(return_value=serializer_instance)
    view_cls = MagicMock()
    view_cls.serializer_class = serializer_cls
    match = _make_resolve_result(view_cls=view_cls)
    with patch("django_silk_mcp.helpers.resolve", return_value=match):
        result = _get_serializer_fields("/api/test/")
    assert result == ["id", "name", "email"]


def test_get_serializer_fields_with_apiview_using_view_class_should_return_field_names():
    serializer_instance = MagicMock()
    serializer_instance.fields.keys.return_value = ["id", "title"]
    serializer_cls = MagicMock(return_value=serializer_instance)
    view_class = MagicMock()
    view_class.serializer_class = serializer_cls
    # cls is None, view_class is set
    match = _make_resolve_result(view_cls=None, view_class=view_class)
    with patch("django_silk_mcp.helpers.resolve", return_value=match):
        result = _get_serializer_fields("/api/test/")
    assert result == ["id", "title"]
