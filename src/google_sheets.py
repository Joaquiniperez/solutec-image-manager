"""Safe, narrow Google Sheets integration with dry-run previews."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

import gspread
import requests
import os
import uuid
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class SheetsConfigurationError(RuntimeError):
    pass


class SheetsConflictError(RuntimeError):
    pass


@dataclass(frozen=True)
class CellChange:
    sheet: str
    row: int
    column: str
    old_value: str
    new_value: str


def normalize_header(value: object) -> str:
    return " ".join(str(value or "").strip().upper().replace("_", " ").split())


class GoogleSheetsGateway:
    """Reads worksheets and updates only explicitly previewed cells."""

    def __init__(self, spreadsheet_id: str, credentials_file: str):
        if not spreadsheet_id or not credentials_file:
            raise SheetsConfigurationError(
                "Faltan GOOGLE_SHEETS_SPREADSHEET_ID o GOOGLE_APPLICATION_CREDENTIALS."
            )
        self.client = gspread.service_account(filename=credentials_file)
        self.book = self.client.open_by_key(spreadsheet_id)

    def read_records(self, worksheet_name: str) -> List[Dict[str, str]]:
        worksheet = self.book.worksheet(worksheet_name)
        return worksheet.get_all_records(default_blank="", numericise_ignore=["all"])

    def replace_local_catalog(self, worksheet_name: str, output_csv_path: str) -> int:
        import pandas as pd

        records = self.read_records(worksheet_name)
        pd.DataFrame(records).to_csv(output_csv_path, index=False, encoding="utf-8-sig")
        return len(records)

    def preview_changes(
        self,
        worksheet_name: str,
        updates: Iterable[Dict[str, str]],
        aliases: Dict[str, List[str]],
    ) -> List[CellChange]:
        worksheet = self.book.worksheet(worksheet_name)
        values = worksheet.get_all_values()
        if not values:
            raise SheetsConfigurationError(f"La hoja {worksheet_name!r} está vacía.")

        headers = values[0]
        normalized = {normalize_header(h): h for h in headers}

        def resolve(logical: str) -> Optional[str]:
            for alias in aliases.get(logical, [logical]):
                if normalize_header(alias) in normalized:
                    return normalized[normalize_header(alias)]
            return None

        sku_header = resolve("sku")
        if not sku_header:
            raise SheetsConfigurationError(
                f"No se encontró la columna SKU en {worksheet_name}. Columnas: {headers}"
            )

        positions = {h: i for i, h in enumerate(headers)}
        rows_by_sku = {
            str(row[positions[sku_header]]).strip(): (index, row)
            for index, row in enumerate(values[1:], start=2)
            if len(row) > positions[sku_header] and str(row[positions[sku_header]]).strip()
        }
        changes: List[CellChange] = []
        for update in updates:
            sku = str(update.get("SKU", "")).strip()
            if not sku or sku not in rows_by_sku:
                continue
            row_number, row = rows_by_sku[sku]
            for logical, new_value in update.items():
                if logical == "SKU" or not new_value:
                    continue
                header = resolve(logical)
                if not header:
                    raise SheetsConfigurationError(
                        f"No se encontró la columna para {logical!r} en {worksheet_name}."
                    )
                idx = positions[header]
                old_value = row[idx] if idx < len(row) else ""
                if old_value != str(new_value):
                    changes.append(
                        CellChange(worksheet_name, row_number, header, old_value, str(new_value))
                    )
        return changes

    def apply_changes(self, changes: Iterable[CellChange], allow_overwrite: bool = False) -> int:
        changes = list(changes)
        if not changes:
            return 0
        worksheet = self.book.worksheet(changes[0].sheet)
        current = worksheet.get_all_values()
        headers = current[0]
        header_positions = {header: index + 1 for index, header in enumerate(headers)}
        writes = []
        for change in changes:
            actual = ""
            if change.row <= len(current):
                row = current[change.row - 1]
                col = header_positions[change.column]
                actual = row[col - 1] if col <= len(row) else ""
            if actual != change.old_value:
                raise SheetsConflictError(
                    f"{change.sheet}!{change.column} fila {change.row} cambió desde la vista previa."
                )
            if actual and not allow_overwrite:
                raise SheetsConflictError(
                    f"{change.sheet}!{change.column} fila {change.row} ya contiene datos."
                )
            writes.append(
                {
                    "range": gspread.utils.rowcol_to_a1(
                        change.row, header_positions[change.column]
                    ),
                    "values": [[change.new_value]],
                }
            )
        worksheet.batch_update(writes, value_input_option="RAW")
        return len(writes)


def download_public_worksheet(
    spreadsheet_id: str, gid: str, output_csv_path: str
) -> int:
    """Download a link-accessible worksheet without credentials (read-only)."""
    if not spreadsheet_id or not gid:
        raise SheetsConfigurationError("Faltan el ID de la planilla o el GID de la hoja.")
    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export"
    retry = Retry(
        total=3,
        backoff_factor=0.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    response = session.get(
        url, params={"format": "csv", "gid": gid}, timeout=30
    )
    response.raise_for_status()
    content_type = response.headers.get("content-type", "").lower()
    if "csv" not in content_type and "text" not in content_type:
        raise SheetsConfigurationError(
            "Google no devolvió un CSV. Revisá el permiso 'cualquier persona con el enlace'."
        )
    # Google exports UTF-8 but often omits charset; never trust requests' fallback.
    text = response.content.decode("utf-8-sig")
    from pathlib import Path
    import csv
    import io

    rows = list(csv.reader(io.StringIO(text)))
    if not rows or "SKU" not in {normalize_header(h) for h in rows[0]}:
        raise SheetsConfigurationError("El CSV descargado no contiene una columna SKU.")
    path = Path(output_csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8-sig")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return max(0, len(rows) - 1)
