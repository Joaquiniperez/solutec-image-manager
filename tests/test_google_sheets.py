from unittest.mock import MagicMock

import pytest

from src.google_sheets import GoogleSheetsGateway, SheetsConflictError


def make_gateway(values):
    worksheet = MagicMock()
    worksheet.get_all_values.return_value = values
    gateway = object.__new__(GoogleSheetsGateway)
    gateway.book = MagicMock()
    gateway.book.worksheet.return_value = worksheet
    return gateway, worksheet


def test_sheet_preview_and_exact_write():
    gateway, worksheet = make_gateway([["SKU", "Foto 1"], ["ABC", ""]])
    changes = gateway.preview_changes(
        "output_csv",
        [{"SKU": "ABC", "Imagen 1": "ABC_1.jpg"}],
        {"sku": ["SKU"], "Imagen 1": ["Foto 1"]},
    )
    assert len(changes) == 1
    assert gateway.apply_changes(changes) == 1
    worksheet.batch_update.assert_called_once()


def test_sheet_detects_concurrent_change():
    gateway, worksheet = make_gateway([["SKU", "Foto 1"], ["ABC", ""]])
    changes = gateway.preview_changes(
        "output_csv",
        [{"SKU": "ABC", "Imagen 1": "ABC_1.jpg"}],
        {"sku": ["SKU"], "Imagen 1": ["Foto 1"]},
    )
    worksheet.get_all_values.return_value = [["SKU", "Foto 1"], ["ABC", "other.jpg"]]
    with pytest.raises(SheetsConflictError, match="cambió"):
        gateway.apply_changes(changes)

