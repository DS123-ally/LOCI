from app.main import PREVIEW_MEDIA_TYPES


def test_preview_assets_use_browser_media_types() -> None:
    assert PREVIEW_MEDIA_TYPES[".css"] == "text/css"
    assert PREVIEW_MEDIA_TYPES[".js"] == "application/javascript"
    assert PREVIEW_MEDIA_TYPES[".svg"] == "image/svg+xml"
