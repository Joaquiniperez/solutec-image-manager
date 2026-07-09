"""Offline smoke test for catalog -> image -> state -> exports."""

from __future__ import annotations

import tempfile
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.image_processing import ImageProcessor
from src.product_loader import ProductLoader
from src.storage import StorageManager
from src.workflow import export_data_map_1, export_output_csv_updates


def main() -> None:
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        csv_path = root / "products.csv"
        csv_path.write_text(
            "SKU,NOMBRE DEL PRODUCTO,Stock Web,Foto 1 (1200x1200),GTIN\n"
            "TEST01,Producto de prueba,5,,7790000000001\n",
            encoding="utf-8",
        )
        loader = ProductLoader(str(csv_path))
        product = loader.get_work_queue()[0]
        images = root / "output" / "imagenes_aprobadas"
        processor = ImageProcessor(min_image_size=10)
        source = Image.new("RGB", (800, 600), "white")
        main_path = images / "TEST01_1.jpg"
        mini_path = images / "TEST01_mini.jpg"
        assert processor.process_and_save(source, main_path, 1000)
        assert processor.create_mini_from_main(main_path, mini_path)

        storage = StorageManager(str(root / "data"), str(images))
        state = storage.sync_estado_with_files(["TEST01"])
        assert state["TEST01"]["status"] == "imagenes_generadas"
        output = export_output_csv_updates(
            [product], state, root / "output" / "output_csv_updates.csv"
        )
        data_map = export_data_map_1(
            [product], state, root / "output" / "data_map_1_ready.csv"
        )
        assert output.iloc[0]["Imagen 1"] == "TEST01_1.jpg"
        assert data_map.iloc[0]["Miniatura (300X300)"] == "TEST01_mini.jpg"
        print("SMOKE PIPELINE: OK")


if __name__ == "__main__":
    main()
