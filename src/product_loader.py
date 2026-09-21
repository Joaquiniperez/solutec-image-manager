"""Product catalog loader.

The app can work with the original sample ``productos.csv`` and with a CSV
exported from the real Google Sheets ``output_csv`` tab. This module keeps the
UI insulated from column-name differences by normalizing every row to a stable
shape.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
import logging
import math

import pandas as pd

logger = logging.getLogger(__name__)


SKU_KEY = "SKU"
NAME_KEY = "PRODUCTO"
SEARCH_KEY = "BUSQUEDA"


class ProductLoader:
    """Loads product data from CSV and normalizes business columns."""

    COLUMN_ALIASES = {
        "sku": ["SKU", "CODIGO", "CODIGO SKU", "ID", "ID PRODUCTO"],
        "name": ["NOMBRE DEL PRODUCTO", "PRODUCTO", "NOMBRE", "DESCRIPCION"],
        "search": ["BUSQUEDA", "NOMBRE DEL PRODUCTO", "PRODUCTO", "NOMBRE"],
        "gtin": ["GTIN", "EAN", "CODIGO DE BARRAS", "BARCODE"],
        "stock": ["STOCK WEB", "STOCK", "STOCK DISPONIBLE", "DISPONIBLE", "CANTIDAD"],
        "thumbnail": ["MINIATURA", "MINIATURA (300X300)", "MINIATURA 300X300", "THUMBNAIL"],
        "image_1": ["IMAGEN 1", "FOTO 1", "FOTO 1 (1200X1200)", "IMAGEN PRINCIPAL"],
        "image_2": ["IMAGEN 2", "FOTO 2"],
        "image_3": ["IMAGEN 3", "FOTO 3"],
        "image_4": ["IMAGEN 4", "FOTO 4"],
    }

    def __init__(self, csv_path: str = "productos.csv"):
        self.csv_path = Path(csv_path)
        self.products: List[Dict[str, str]] = []
        self.column_map: Dict[str, Optional[str]] = {}
        self.raw_columns: List[str] = []
        self.last_error = ""
        self.load_products()

    def load_products(self) -> List[Dict[str, str]]:
        """Load and normalize products from CSV."""
        self.products = []
        self.column_map = {}
        self.raw_columns = []
        self.last_error = ""

        if not self.csv_path.exists():
            self.last_error = f"No se encontró el CSV: {self.csv_path}"
            logger.warning(self.last_error)
            return []

        try:
            try:
                df = pd.read_csv(self.csv_path, dtype=str, encoding="utf-8-sig").fillna("")
            except UnicodeDecodeError:
                df = pd.read_csv(self.csv_path, dtype=str, encoding="cp1252").fillna("")
            self.raw_columns = list(df.columns)
            self.column_map = self._detect_columns(self.raw_columns)

            if not self.column_map.get("sku"):
                # Business rule: in output_csv the SKU is the first column.
                self.column_map["sku"] = self.raw_columns[0] if self.raw_columns else None

            if not self.column_map.get("sku") or not self.column_map.get("name"):
                self.last_error = (
                    "El CSV no contiene SKU o nombre de producto. "
                    f"Columnas disponibles: {self.raw_columns}"
                )
                logger.error(self.last_error)
                return []

            seen_skus = set()
            for _, row in df.iterrows():
                product = self._normalize_row(row)
                if product[SKU_KEY]:
                    identity = product[SKU_KEY].casefold()
                    if identity in seen_skus:
                        self.products = []
                        self.last_error = (
                            f"SKU duplicado: {product[SKU_KEY]}. "
                            "Corregí las filas repetidas del catálogo y volvé a sincronizar."
                        )
                        logger.warning(self.last_error)
                        return []
                    seen_skus.add(identity)
                    self.products.append(product)

            logger.info("Loaded %s products from CSV", len(self.products))
            return self.products
        except Exception as exc:
            self.last_error = f"No se pudo leer el CSV: {exc}"
            logger.exception("Product CSV loading failed")
            return []

    def _detect_columns(self, columns: List[str]) -> Dict[str, Optional[str]]:
        normalized = {self._normalize_header(col): col for col in columns}
        detected: Dict[str, Optional[str]] = {}

        for logical_name, aliases in self.COLUMN_ALIASES.items():
            detected[logical_name] = None
            for alias in aliases:
                match = normalized.get(self._normalize_header(alias))
                if match:
                    detected[logical_name] = match
                    break

        return detected

    @staticmethod
    def _normalize_header(value: str) -> str:
        return " ".join(str(value).strip().upper().replace("_", " ").split())

    @staticmethod
    def _clean(value: object) -> str:
        return str(value or "").strip()

    def _value(self, row: pd.Series, logical_name: str) -> str:
        column = self.column_map.get(logical_name)
        if not column:
            return ""
        return self._clean(row.get(column, ""))

    def _normalize_row(self, row: pd.Series) -> Dict[str, str]:
        sku = self._value(row, "sku")
        name = self._value(row, "name")
        search = self._value(row, "search") or name

        product = {
            SKU_KEY: sku,
            NAME_KEY: name,
            SEARCH_KEY: search,
            "GTIN": self._value(row, "gtin"),
            "STOCK": self._value(row, "stock"),
            "MINIATURA_ORIG": self._value(row, "thumbnail"),
            "IMAGEN_1_ORIG": self._value(row, "image_1"),
            "IMAGEN_2_ORIG": self._value(row, "image_2"),
            "IMAGEN_3_ORIG": self._value(row, "image_3"),
            "IMAGEN_4_ORIG": self._value(row, "image_4"),
            "SOURCE_ROW": str(int(row.name) + 2 if row.name is not None else ""),
        }
        product["HAS_STOCK"] = "1" if self.has_available_stock(product) else "0"
        product["MISSING_THUMBNAIL"] = "1" if not product["MINIATURA_ORIG"] else "0"
        return product

    def has_available_stock(self, product: Dict[str, str]) -> bool:
        """Require a positive stock count or an explicit availability label."""
        stock = self._clean(product.get("STOCK", ""))
        if not stock:
            return False

        upper = stock.upper()
        if "SIN STOCK" in upper or "NO DISPONIBLE" in upper or upper in {"0", "0.0"}:
            return False
        if upper in {"STOCK DISPONIBLE", "DISPONIBLE"}:
            return True

        try:
            quantity = float(stock.replace(",", "."))
            return math.isfinite(quantity) and quantity > 0
        except ValueError:
            return False

    def get_all_products(self) -> List[Dict[str, str]]:
        return self.products

    def get_work_queue(self) -> List[Dict[str, str]]:
        """Products with Stock Web > 0 and no main photo, per the operating guide."""
        return [
            product
            for product in self.products
            if product.get("HAS_STOCK") == "1" and not product.get("IMAGEN_1_ORIG")
        ]

    def get_product_by_sku(self, sku: str) -> Optional[Dict[str, str]]:
        for product in self.products:
            if product[SKU_KEY].upper() == str(sku).upper():
                return product
        return None

    def reload(self):
        self.load_products()

    def validate_csv_structure(self) -> bool:
        return bool(self.products and self.column_map.get("sku") and self.column_map.get("name"))
