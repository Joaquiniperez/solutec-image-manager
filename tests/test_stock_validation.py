"""Only confirmed positive stock may enter the image work queue."""
import csv

import pytest

from src.product_loader import ProductLoader


def load_product(tmp_path, stock):
    path = tmp_path / "stock.csv"
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(["SKU", "PRODUCTO", "STOCK"])
        writer.writerow(["A", "Test product", stock])
    return ProductLoader(str(path))


@pytest.mark.parametrize("stock", ["", "   ", "consultar", "pendiente de ingreso", "DISPONIBLE A PEDIDO", "inf"])
def test_unknown_stock_is_not_available_or_pending(tmp_path, stock):
    loader = load_product(tmp_path, stock)
    product = loader.get_all_products()[0]
    assert product["HAS_STOCK"] == "0"
    assert not loader.has_available_stock(product)
    assert loader.get_work_queue() == []


@pytest.mark.parametrize("stock", ["1", "2.5", "0,5", " DISPONIBLE ", "stock disponible"])
def test_positive_or_explicitly_available_stock_enters_queue(tmp_path, stock):
    loader = load_product(tmp_path, stock)
    assert [product["SKU"] for product in loader.get_work_queue()] == ["A"]


@pytest.mark.parametrize("stock", ["0", "0.0", "0,0", "-2", "SIN STOCK", "NO DISPONIBLE", "NaN"])
def test_unavailable_stock_stays_out_of_queue(tmp_path, stock):
    assert load_product(tmp_path, stock).get_work_queue() == []


def test_catalog_without_stock_column_does_not_assume_availability(tmp_path):
    path = tmp_path / "no_stock.csv"
    path.write_text("SKU,PRODUCTO\nA,Test product\n", encoding="utf-8")
    loader = ProductLoader(str(path))
    assert len(loader.get_all_products()) == 1
    assert loader.get_work_queue() == []
