"""Behavioral Streamlit regressions with an isolated catalog and no external I/O."""
import importlib
import io
import logging
from pathlib import Path

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    for name in ("GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_SHEETS_SPREADSHEET_ID",
                 "GOOGLE_DRIVE_FOLDER_ID", "OUTPUT_WORKSHEET_GID"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OUTPUT_DIR", str(tmp_path / "output"))
    monkeypatch.setenv("PRODUCTOS_FILE", str(tmp_path / "products.csv"))
    monkeypatch.setenv("CANVAS_SIZE", "1000")
    monkeypatch.setenv("MINI_SIZE", "300")
    monkeypatch.setenv("MIN_IMAGE_SIZE", "300")
    monkeypatch.setenv("JPEG_QUALITY", "92")
    (tmp_path / "products.csv").write_text(
        "SKU,PRODUCTO,STOCK\nA,Philips 221V8,2\nB,Raptor memoria,3\n",
        encoding="utf-8",
    )
    import config
    importlib.reload(config)
    from src.image_processing import ImageProcessor
    payload = io.BytesIO()
    Image.new("RGB", (600, 400), "blue").save(payload, format="JPEG")
    monkeypatch.setattr(ImageProcessor, "download_thumbnail_bytes", lambda *a, **k: payload.getvalue())
    monkeypatch.setattr(ImageProcessor, "download_image", lambda *a, **k: Image.new("RGB", (600, 400), "blue"))
    import streamlit as st
    st.cache_data.clear()
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception
    app.button(key="sid_A").click().run()
    assert not app.exception
    yield app, tmp_path
    st.cache_data.clear()
    logger = logging.getLogger("solutec")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        logging.getLogger().removeHandler(handler)
        handler.close()


def prepare(app, variant="sku_1"):
    app.session_state["current_preview"] = {
        "pil": Image.new("RGB", (600, 400), "blue"),
        "sku": "A", "variant": variant, "origin": "online",
        "scale": .82, "offset_x": 0, "offset_y": 0,
    }
    app.run()
    assert not app.exception


def test_overwrite_confirmation_survives_rerun(ui):
    app, root = ui
    path = root / "output" / "imagenes_aprobadas" / "A_1.jpg"
    Image.new("RGB", (1000, 1000), "red").save(path)
    before = path.read_bytes()
    prepare(app)
    app.button(key="online_A_sku_1_save").click().run()
    assert path.read_bytes() == before
    app.button(key="online_A_sku_1_overwrite").click().run()
    assert not app.exception
    assert path.read_bytes() != before
    assert app.session_state["current_preview"] is None
    assert (path.parent / "A_mini.jpg").exists()
    assert app.session_state["database"].tail(1)[0]["action"] == "save_image"


def test_cancel_overwrite_preserves_original_and_editor(ui):
    app, root = ui
    path = root / "output" / "imagenes_aprobadas" / "A_1.jpg"
    Image.new("RGB", (1000, 1000), "red").save(path)
    before = path.read_bytes()
    prepare(app)
    app.button(key="online_A_sku_1_save").click().run()
    app.button(key="online_A_sku_1_cancel_overwrite").click().run()
    assert not app.exception
    assert path.read_bytes() == before
    assert app.session_state["current_preview"] is not None


def test_switch_product_discards_preview_and_confirmation(ui):
    app, root = ui
    path = root / "output" / "imagenes_aprobadas" / "A_1.jpg"
    Image.new("RGB", (1000, 1000), "red").save(path)
    before = path.read_bytes()
    prepare(app)
    app.button(key="online_A_sku_1_save").click().run()
    app.button(key="sid_B").click().run()
    assert not app.exception
    assert app.session_state["current_preview"] is None
    assert path.read_bytes() == before


def test_duplicate_catalog_shows_diagnostic_without_widget_crash(ui):
    app, root = ui
    (root / "products.csv").write_text(
        "SKU,PRODUCTO,STOCK\nA,One,2\nA,Two,3\n", encoding="utf-8"
    )
    app.session_state["loader"].reload()
    app.run()
    assert not app.exception
    assert any("duplicado" in item.value for item in app.warning)


@pytest.mark.parametrize("outcome", ["empty", "error", "blank"])
def test_new_unsuccessful_search_clears_old_candidates(ui, monkeypatch, outcome):
    app, _ = ui
    old = {"title": "Old result", "image_url": "https://example.test/old.jpg"}
    app.session_state["search_results"] = [old]
    app.session_state["search_results_sku"] = "A"
    app.run()
    calls = []
    def search(*args, **kwargs):
        calls.append(args)
        if outcome == "error":
            raise TimeoutError("fixture timeout")
        return []
    monkeypatch.setattr(app.session_state["searcher"], "search_product_images", search)
    app.text_input(key="search_input_A").set_value("   " if outcome == "blank" else "no matches").run()
    next(b for b in app.button if b.label == "🔍 Buscar imágenes").click().run()
    assert not app.exception
    assert app.session_state["search_results"] == []
    if outcome == "blank":
        assert not calls


def test_replacing_candidate_refreshes_its_url_widget(ui, monkeypatch):
    app, _ = ui
    app.session_state["search_results"] = [{"title": "Old", "image_url": "https://example.test/old.jpg"}]
    app.session_state["search_results_sku"] = "A"
    app.run()
    monkeypatch.setattr(app.session_state["searcher"], "search_product_images", lambda *a, **k: [
        {"title": "New", "image_url": "https://example.test/new.jpg"}
    ])
    next(b for b in app.button if b.label == "🔍 Buscar imágenes").click().run()
    assert not app.exception
    assert [field.value for field in app.text_input if field.label == "URL"] == ["https://example.test/new.jpg"]


@pytest.mark.parametrize("query", ["Philips 221V8 oficial", ""])
def test_saved_search_is_restored_in_new_session(ui, query):
    app, _ = ui
    app.text_input(key="busqueda_edit_A").set_value(query).run()
    next(b for b in app.button if b.label == "💾 Guardar producto").click().run()
    restarted = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    restarted.button(key="sid_A").click().run()
    assert not restarted.exception
    assert restarted.text_input(key="busqueda_edit_A").value == query
    assert restarted.text_input(key="search_input_A").value == query


def test_edit_product_search_updates_search_box(ui):
    app, _ = ui
    app.text_input(key="busqueda_edit_A").set_value("new query").run()
    assert app.text_input(key="search_input_A").value == "new query"


def test_editor_respects_configured_canvas_and_mini(ui, monkeypatch):
    app, root = ui
    import config
    monkeypatch.setattr(config, "CANVAS_SIZE", 720)
    app.session_state["processor"].mini_size = 160
    prepare(app)
    app.button(key="online_A_sku_1_save").click().run()
    assert not app.exception
    with Image.open(root / "output" / "imagenes_aprobadas" / "A_1.jpg") as saved:
        assert saved.size == (720, 720)
    with Image.open(root / "output" / "imagenes_aprobadas" / "A_mini.jpg") as saved:
        assert saved.size == (160, 160)


def test_invalid_config_stops_before_initialization(ui, monkeypatch):
    _, root = ui
    import config
    monkeypatch.setattr(config, "CONFIG_ERRORS", ["CANVAS_SIZE inválido"])
    monkeypatch.setattr(config, "DATA_DIR", root / "must-not-be-created")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception
    assert [item.value for item in app.error] == ["CANVAS_SIZE inválido"]
    assert not (root / "must-not-be-created").exists()
    assert "database" not in app.session_state


@pytest.mark.parametrize("download_fails", [False, True])
def test_drive_does_not_fetch_on_unrelated_reruns(ui, monkeypatch, download_fails):
    app, root = ui
    from src.google_drive import GoogleDriveGateway, DriveAccessError
    credentials = root / "fake-creds.json"
    credentials.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(credentials))
    monkeypatch.setenv("GOOGLE_DRIVE_FOLDER_ID", "fixture-folder")
    calls = []
    downloads = []
    files = [{"id": str(i), "name": f"A_{i}.jpg", "match_score": 1} for i in range(5)]
    monkeypatch.setattr(GoogleDriveGateway, "__init__", lambda *a, **k: None)
    monkeypatch.setattr(GoogleDriveGateway, "list_images", lambda *a: calls.append("list") or files)
    monkeypatch.setattr(GoogleDriveGateway, "match_files", staticmethod(lambda *a: files))
    def download(self, file_id):
        downloads.append(file_id)
        if download_fails:
            raise DriveAccessError("fixture offline")
        return Image.new("RGB", (600, 400), "blue")
    monkeypatch.setattr(GoogleDriveGateway, "download_image", download)
    app.run()
    assert not app.exception
    assert not calls
    app.button(key="drive_A_search").click().run()
    assert calls == ["list"]
    assert not downloads
    app.button(key="drive_A_load_page").click().run()
    assert not app.exception
    assert sorted(downloads) == ["0", "1", "2", "3"]
    app.run()
    assert len(downloads) == 4
    app.selectbox(key="drive_A_page").select(2).run()
    assert len(downloads) == 4
    app.button(key="drive_A_load_page").click().run()
    assert sorted(downloads) == ["0", "1", "2", "3", "4"]
    if download_fails:
        assert any("No se pudo cargar" in w.value for w in app.warning)
    app.button(key="sid_B").click().run()
    assert not app.exception
    assert app.session_state["drive_matches"] is None
    assert len(downloads) == 5
