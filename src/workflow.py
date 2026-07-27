"""Business workflow helpers for image preparation and spreadsheet exports."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import pandas as pd


IMAGE_VARIANTS = ["sku_1", "sku_2", "sku_3", "sku_4"]
WORKFLOW_STATES = [
    "pendiente",
    "sin_stock",
    "parcial",
    "imagenes_generadas",
    "listo_filezilla",
    "subido_filezilla",
    "actualizado_output_csv",
    "mapeado_data_map_1",
    "error",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def expected_filename(sku: str, variant: str) -> str:
    if variant == "mini":
        return f"{sku}_mini.jpg"
    return f"{sku}_{variant[-1]}.jpg"


def file_inventory(sku: str, images_dir: Path) -> Dict[str, Optional[str]]:
    images_dir.mkdir(parents=True, exist_ok=True)
    inventory: Dict[str, Optional[str]] = {"mini": None}
    for variant in IMAGE_VARIANTS:
        inventory[variant] = None

    for variant in ["mini", *IMAGE_VARIANTS]:
        filename = expected_filename(sku, variant)
        if (images_dir / filename).exists():
            inventory[variant] = filename
    return inventory


def image_status(inventory: Dict[str, Optional[str]]) -> str:
    has_any = any(inventory.values())
    if inventory.get("sku_1") and inventory.get("mini"):
        return "imagenes_generadas"
    if has_any:
        return "parcial"
    return "pendiente"


def assigned_inventory(product: Dict[str, str]) -> Dict[str, Optional[str]]:
    """Return image inventory already assigned in the source catalog/Sheets row."""
    return {
        "mini": product.get("MINIATURA_ORIG") or None,
        "sku_1": product.get("IMAGEN_1_ORIG") or None,
        "sku_2": product.get("IMAGEN_2_ORIG") or None,
        "sku_3": product.get("IMAGEN_3_ORIG") or None,
        "sku_4": product.get("IMAGEN_4_ORIG") or None,
    }


def combined_image_status(
    local_inventory: Dict[str, Optional[str]], product: Dict[str, str]
) -> str:
    """
    Return product image status considering local generated files first, then
    images already assigned in the source Sheets/catalog row.
    """
    local_status = image_status(local_inventory)
    if local_status != "pendiente":
        return local_status
    return image_status(assigned_inventory(product))


def effective_status(image_state: str, workflow_state: str = "") -> str:
    """Return the product state shown to operators."""
    if workflow_state in {
        "listo_filezilla",
        "subido_filezilla",
        "actualizado_output_csv",
        "mapeado_data_map_1",
        "error",
    }:
        return workflow_state
    return image_state


def build_default_estado() -> Dict[str, object]:
    return {
        "sku_1": None,
        "sku_2": None,
        "sku_3": None,
        "sku_4": None,
        "mini": None,
        "status": "pendiente",
        "workflow_status": "",
        "filezilla_uploaded": False,
        "output_csv_updated": False,
        "data_map_1_mapped": False,
        "source_images": [],
        "notas": "",
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }


def export_output_csv_updates(products: Iterable[Dict[str, str]], estados: Dict[str, Dict], output_path: Path) -> pd.DataFrame:
    rows = []
    for product in products:
        sku = product["SKU"]
        estado = estados.get(sku, {})
        rows.append(
            {
                "SKU": sku,
                "Miniatura": estado.get("mini") or "",
                "Imagen 1": estado.get("sku_1") or "",
                "Imagen 2": estado.get("sku_2") or "",
                "Imagen 3": estado.get("sku_3") or "",
                "Imagen 4": estado.get("sku_4") or "",
                "Nombre del producto": product.get("PRODUCTO", ""),
            }
        )

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return df


def export_data_map_1(products: Iterable[Dict[str, str]], estados: Dict[str, Dict], output_path: Path) -> pd.DataFrame:
    rows = []
    for product in products:
        sku = product["SKU"]
        estado = estados.get(sku, {})
        rows.append(
            {
                "SKU": sku,
                "GTIN": product.get("GTIN", ""),
                "Miniatura (300X300)": estado.get("mini") or "",
                "Foto 1 (1200x1200)": estado.get("sku_1") or "",
                "Foto 2": estado.get("sku_2") or "",
                "Foto 3": estado.get("sku_3") or "",
                "Foto 4": estado.get("sku_4") or "",
                "Nombre del producto": product.get("PRODUCTO", ""),
            }
        )

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return df
