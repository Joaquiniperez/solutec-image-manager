from pathlib import Path

import pytest
from src.product_loader import ProductLoader


@pytest.mark.parametrize("second", ["A", "a"])
def test_duplicate_skus_are_rejected_before_rendering(tmp_path: Path, second):
    path = tmp_path / "products.csv"
    path.write_text(f"SKU,PRODUCTO,STOCK\nA,One,2\n{second},Two,3\n", encoding="utf-8")
    loader = ProductLoader(str(path))
    assert loader.get_all_products() == []
    assert "duplicad" in loader.last_error.lower()


def test_repaired_catalog_clears_previous_validation_error(tmp_path: Path):
    path = tmp_path / "products.csv"
    path.write_text("SKU,PRODUCTO,STOCK\nA,One,2\nA,Two,3\n", encoding="utf-8")
    loader = ProductLoader(str(path))
    assert loader.last_error
    path.write_text("SKU,PRODUCTO,STOCK\nA,One,2\nB,Two,3\n", encoding="utf-8")
    loader.reload()
    assert not loader.last_error
    assert len(loader.get_all_products()) == 2

