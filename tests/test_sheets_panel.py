"""Exercise the real write panel with fake storage and zero external I/O."""
import ast
import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit.testing.v1 import AppTest
from src.google_sheets import CellChange

ROOT = Path(__file__).resolve().parents[1]


class MemoryStorage:
    def __init__(self):
        self.states = {
            sku: {"sku_1": f"{sku}_1.jpg", "mini": f"{sku}_mini.jpg",
                  "workflow_status": "subido_filezilla"}
            for sku in ("A", "B")
        }

    def load_estado(self):
        return copy.deepcopy(self.states)

    def get_product_estado(self, sku):
        return copy.deepcopy(self.states[sku])

    def update_product_estado(self, sku, state):
        self.states[sku] = state


class FakeGateway:
    def __init__(self):
        self.fail_preview = False
        self.applied = []

    def preview_changes(self, *args):
        if self.fail_preview:
            raise TimeoutError("fixture")
        return [CellChange("output_csv", 2, "Imagen 1", "", "A_1.jpg",
                           "A", "SKU", ("SKU", "Imagen 1"))]

    def apply_changes(self, changes, **kwargs):
        self.applied.extend(changes)
        return len(changes)


@pytest.fixture
def panel(tmp_path, monkeypatch):
    credentials = tmp_path / "fake-credentials.json"
    credentials.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", str(credentials))
    monkeypatch.setenv("GOOGLE_SHEETS_SPREADSHEET_ID", "fixture")
    monkeypatch.setenv("OUTPUT_WORKSHEET", "output_csv")
    source = (ROOT / "app.py").read_text(encoding="utf-8-sig")
    node = next(n for n in ast.parse(source).body
                if isinstance(n, ast.FunctionDef) and n.name == "render_sheets_write_panel")
    script = """
import os
from pathlib import Path
import pandas as pd
import streamlit as st
from src.google_sheets import SheetsConflictError
SHEET_ALIASES = {}
def get_exportable_products():
    return st.session_state.products
def GoogleSheetsGateway(*args):
    return st.session_state.fake_gateway
""" + ast.get_source_segment(source, node) + """
if "products" in st.session_state:
    render_sheets_write_panel()
"""
    app = AppTest.from_string(script).run()
    storage, gateway = MemoryStorage(), FakeGateway()
    app.session_state["products"] = [{"SKU": "A"}, {"SKU": "B"}]
    app.session_state["storage"] = storage
    app.session_state["database"] = SimpleNamespace(audit=lambda *a, **k: None)
    app.session_state["fake_gateway"] = gateway
    app.run()
    return app, storage, gateway


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception


def test_only_skus_in_actual_preview_are_marked_updated(panel):
    app, storage, gateway = panel
    click(app, "Preparar vista previa")
    click(app, "Aplicar cambios mostrados")
    assert len(gateway.applied) == 1
    assert storage.states["A"]["output_csv_updated"] is True
    assert not storage.states["B"].get("output_csv_updated")


def test_failed_new_preview_discards_old_changes(panel):
    app, _, gateway = panel
    click(app, "Preparar vista previa")
    gateway.fail_preview = True
    click(app, "Preparar vista previa")
    assert not app.session_state["sheet_changes"]
    assert not any(b.label == "Aplicar cambios mostrados" for b in app.button)


def test_local_changes_after_preview_block_writes(panel):
    app, storage, gateway = panel
    click(app, "Preparar vista previa")
    storage.states["A"]["sku_1"] = "replacement.jpg"
    click(app, "Aplicar cambios mostrados")
    assert not gateway.applied
    assert app.error


def test_no_longer_exportable_product_blocks_writes(panel):
    app, _, gateway = panel
    click(app, "Preparar vista previa")
    app.session_state["products"] = [{"SKU": "B"}]
    click(app, "Aplicar cambios mostrados")
    assert not gateway.applied
    assert app.error
