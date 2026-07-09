"""Console-safe health check. Run with: python test_app.py"""

from __future__ import annotations

import tempfile
from pathlib import Path


def run_checks() -> bool:
    from src.database import Database
    from src.google_drive import GoogleDriveGateway
    from src.google_sheets import normalize_header
    from src.image_processing import ImageProcessor
    from src.product_loader import ProductLoader
    from src.search_ddg import DDGImageSearcher
    from src.storage import StorageManager

    checks = {
        "header normalization": normalize_header(" Foto_1 ") == "FOTO 1",
        "image processor": ImageProcessor().canvas_size == 1000,
        "search provider": DDGImageSearcher(max_results=1).max_results == 1,
        "drive module": callable(GoogleDriveGateway.match_files),
    }
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        storage = StorageManager(
            str(root / "data"), str(root / "output" / "imagenes_aprobadas")
        )
        database = Database(str(root / "data" / "test.db"))
        csv_path = root / "products.csv"
        csv_path.write_text(
            "SKU,NOMBRE DEL PRODUCTO,Stock Web,Foto 1 (1200x1200)\nA,Test,1,\n",
            encoding="utf-8",
        )
        checks["storage"] = storage.load_estado() == {}
        checks["database"] = database.sync_products(
            [{"SKU": "A", "PRODUCTO": "Test"}]
        ) == 1
        checks["product loader"] = len(ProductLoader(str(csv_path)).get_work_queue()) == 1

    for name, passed in checks.items():
        print(f"[{'OK' if passed else 'FAIL'}] {name}")
    return all(checks.values())


if __name__ == "__main__":
    raise SystemExit(0 if run_checks() else 1)
