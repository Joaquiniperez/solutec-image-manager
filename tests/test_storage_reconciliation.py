from unittest.mock import Mock

from src.storage import StorageManager


def test_repeated_reconciliation_does_not_write_or_change_timestamp(tmp_path, monkeypatch):
    storage = StorageManager(str(tmp_path / "data"), str(tmp_path / "images"))
    storage.sync_estado_with_files(["A"])
    before = storage.database.get_workflow("A")
    write = Mock(wraps=storage.database.upsert_workflow)
    monkeypatch.setattr(storage.database, "upsert_workflow", write)
    storage.sync_estado_with_files(["A"])
    storage.sync_estado_with_files(["A"])
    write.assert_not_called()
    assert storage.database.get_workflow("A") == before


def test_reconciliation_changes_only_image_inventory_preserving_workflow(tmp_path, monkeypatch):
    storage = StorageManager(str(tmp_path / "data"), str(tmp_path / "images"))
    storage.update_product_estado("A", {"workflow_status": "subido_filezilla", "filezilla_uploaded": True, "notas": "conservar"})
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "A_2.jpg").write_bytes(b"fixture inventory entry")
    write = Mock(wraps=storage.database.upsert_workflow)
    monkeypatch.setattr(storage.database, "upsert_workflow", write)
    storage.sync_estado_with_files(["A"])
    first = storage.database.get_workflow("A")
    assert first["sku_2"] == "A_2.jpg"
    assert first["status"] == "subido_filezilla"
    assert first["filezilla_uploaded"] is True
    assert first["notas"] == "conservar"
    storage.sync_estado_with_files(["A"])
    assert write.call_count == 1
    (tmp_path / "images" / "A_2.jpg").unlink()
    storage.sync_estado_with_files(["A"])
    assert write.call_count == 2
    assert storage.database.get_workflow("A")["sku_2"] is None


def test_new_storage_does_not_create_a_legacy_workflow_source(tmp_path):
    storage = StorageManager(str(tmp_path / "data"), str(tmp_path / "images"))
    assert not storage.estado_file.exists()
    assert storage.cache_file.exists()
    assert storage.candidatos_file.exists()
