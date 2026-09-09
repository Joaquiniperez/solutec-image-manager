from dataclasses import replace
from unittest.mock import MagicMock

import pytest

from src.google_sheets import GoogleSheetsGateway, SheetsConfigurationError, SheetsConflictError


def gateway_with_preview():
    worksheet = MagicMock()
    worksheet.get_all_values.return_value = [["SKU", "Foto 1"], ["A", ""], ["B", ""]]
    gateway = object.__new__(GoogleSheetsGateway)
    gateway.book = MagicMock()
    gateway.book.worksheet.return_value = worksheet
    changes = gateway.preview_changes(
        "output_csv", [{"SKU": "A", "Imagen 1": "A_1.jpg"}],
        {"sku": ["SKU"], "Imagen 1": ["Foto 1"]},
    )
    return gateway, worksheet, changes


@pytest.mark.parametrize("current", [
    [["SKU", "Foto 1"], ["B", ""], ["A", ""]],
    [["SKU", "Foto 1"]],
    [],
    [["Foto 1", "SKU"], ["", "A"], ["", "B"]],
    [["SKU", "Foto 1"], ["A", ""], ["A", ""]],
])
def test_preview_cannot_write_after_identity_or_schema_changes(current):
    gateway, worksheet, changes = gateway_with_preview()
    worksheet.get_all_values.return_value = current
    with pytest.raises(SheetsConflictError):
        gateway.apply_changes(changes)
    worksheet.batch_update.assert_not_called()


def test_mixed_sheet_batch_is_rejected_before_writing():
    gateway, worksheet, changes = gateway_with_preview()
    with pytest.raises(SheetsConflictError):
        gateway.apply_changes([*changes, replace(changes[0], sheet="other")])
    worksheet.batch_update.assert_not_called()


def test_preview_rejects_duplicate_skus():
    gateway, worksheet, _ = gateway_with_preview()
    worksheet.get_all_values.return_value = [["SKU", "Foto 1"], ["A", ""], ["A", ""]]
    with pytest.raises(SheetsConfigurationError):
        gateway.preview_changes("output_csv", [{"SKU": "A", "Imagen 1": "A.jpg"}], {"sku": ["SKU"], "Imagen 1": ["Foto 1"]})


def test_valid_preview_preserves_unrelated_cells_and_exposes_sku():
    gateway, worksheet, changes = gateway_with_preview()
    assert changes[0].sku == "A"
    assert gateway.apply_changes(changes) == 1
    worksheet.batch_update.assert_called_once_with(
        [{"range": "B2", "values": [["A_1.jpg"]]}], value_input_option="RAW"
    )
