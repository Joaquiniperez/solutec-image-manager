from pathlib import Path


def test_candidate_grid_never_embeds_remote_image_url_directly():
    source = Path("app.py").read_text(encoding="utf-8-sig")
    assert "st.image(result['image_url']" not in source
    assert "st.image(preview_payload" in source
    assert "cached_candidate_previews(candidate_urls)" in source
    assert "disabled=not bool(preview_payload)" in source


def test_drive_grid_never_embeds_remote_thumbnail_link_directly():
    source = Path("app.py").read_text(encoding="utf-8-sig")
    assert 'st.image(item["thumbnailLink"]' not in source
    assert "cached_drive_preview(" in source
    assert 'disabled=not bool(preview_payload)' in source


def test_candidate_selection_does_not_rerun_before_editor():
    source = Path("app.py").read_text(encoding="utf-8-sig")
    selection = source[source.index('f"Usar como {variant[-1]}"') :]
    selection = selection[: selection.index("except Exception as e:")]
    assert "st.rerun()" not in selection
    assert "Imagen preparada" in selection
