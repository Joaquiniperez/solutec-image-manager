import json
from pathlib import Path

from src.storage import StorageManager


def test_storage_atomic_update_and_corrupt_file_recovery(tmp_path: Path):
    storage = StorageManager(
        str(tmp_path / "data"), str(tmp_path / "output" / "images")
    )
    storage.update_product_estado("ABC", {"status": "pendiente"})
    assert storage.get_product_estado("ABC")["status"] == "pendiente"
    assert list((tmp_path / "data").glob("*.tmp")) == []

    storage.cache_file.write_text("{broken", encoding="utf-8")
    assert storage.load_cache_busquedas() == {}
    assert list((tmp_path / "data").glob("cache_busquedas.json.corrupt.*"))


def test_storage_cache_round_trip(tmp_path: Path):
    storage = StorageManager(str(tmp_path / "data"))
    values = [{"image_url": "https://example.test/image.jpg"}]
    storage.cache_search_results("query", values)
    assert storage.get_cached_images("query") == values


def test_search_cache_version_discards_unsafe_legacy_results(tmp_path: Path):
    storage = StorageManager(str(tmp_path / "data"))
    storage.cache_search_results(
        "legacy-query", [{"title": "unsafe stale result"}]
    )
    storage.ensure_search_cache_version("safe-v2")
    assert storage.get_cached_images("legacy-query") == []
    assert storage.load_cache_busquedas()["_version"] == "safe-v2"


def test_legacy_workflow_is_migrated_once(tmp_path: Path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "estado_imagenes.json").write_text(
        json.dumps({"ABC": {"status": "imagenes_generadas", "sku_1": "ABC_1.jpg"}}),
        encoding="utf-8",
    )
    storage = StorageManager(str(data))
    assert storage.get_product_estado("ABC")["sku_1"] == "ABC_1.jpg"
    (data / "estado_imagenes.json").write_text("{}", encoding="utf-8")
    assert StorageManager(str(data)).get_product_estado("ABC")["sku_1"] == "ABC_1.jpg"
