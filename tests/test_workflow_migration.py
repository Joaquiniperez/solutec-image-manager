import json
import sqlite3
from pathlib import Path

import pytest

from src.database import Database


def has_marker(database):
    with database.connect() as connection:
        return connection.execute(
            "SELECT 1 FROM metadata WHERE key='legacy_estado_imagenes_migrated'"
        ).fetchone() is not None


def test_migration_preserves_existing_workflow_and_imports_absent(tmp_path):
    database = Database(str(tmp_path / "test.db"))
    database.upsert_workflow("A", {"status": "subido_filezilla", "sku_1": "new.jpg", "filezilla_uploaded": True})
    before = database.get_workflow("A")
    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"A": {"status": "pendiente", "sku_1": "old.jpg"}, "B": {"sku_1": "B_1.jpg"}}), encoding="utf-8")
    original = legacy.read_bytes()
    assert database.migrate_legacy_json(legacy) == 1
    assert database.get_workflow("A") == before
    assert database.get_workflow("B")["sku_1"] == "B_1.jpg"
    assert legacy.read_bytes() == original
    assert has_marker(database)
    assert database.migrate_legacy_json(legacy) == 0


@pytest.mark.parametrize("content", ["{broken", "[]", '{"A": null}', '{"": {}}'])
def test_invalid_legacy_is_preserved_and_can_be_retried(tmp_path, content):
    database = Database(str(tmp_path / "test.db"))
    legacy = tmp_path / "legacy.json"
    legacy.write_text(content, encoding="utf-8")
    assert database.migrate_legacy_json(legacy) == 0
    assert legacy.read_text(encoding="utf-8") == content
    assert not has_marker(database)
    legacy.write_text('{"A": {"sku_1": "recovered.jpg"}}', encoding="utf-8")
    assert database.migrate_legacy_json(legacy) == 1
    assert database.get_workflow("A")["sku_1"] == "recovered.jpg"


def test_unreadable_or_missing_legacy_does_not_mark_success(tmp_path, monkeypatch):
    database = Database(str(tmp_path / "test.db"))
    legacy = tmp_path / "legacy.json"
    assert database.migrate_legacy_json(legacy) == 0
    assert not has_marker(database)
    legacy.write_text('{"A": {}}', encoding="utf-8")
    with monkeypatch.context() as patcher:
        patcher.setattr(Path, "read_text", lambda *args, **kwargs: (_ for _ in ()).throw(PermissionError("denied")))
        assert database.migrate_legacy_json(legacy) == 0
    assert not has_marker(database)
    assert database.migrate_legacy_json(legacy) == 1


def test_migration_rolls_back_all_rows_on_database_failure(tmp_path):
    database = Database(str(tmp_path / "test.db"))
    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps({"A": {}, "B": {}}), encoding="utf-8")
    with database.connect() as connection:
        connection.execute("CREATE TRIGGER fail_b BEFORE INSERT ON workflow WHEN NEW.sku = 'B' BEGIN SELECT RAISE(ABORT, 'fixture failure'); END")
    with pytest.raises(sqlite3.IntegrityError, match="fixture failure"):
        database.migrate_legacy_json(legacy)
    assert database.load_workflow() == {}
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0
        connection.execute("DROP TRIGGER fail_b")
    assert not has_marker(database)
    assert legacy.exists()
    assert database.migrate_legacy_json(legacy) == 2
