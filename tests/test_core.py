from pathlib import Path

from PIL import Image

from src.database import Database
from src.google_sheets import normalize_header
from src.image_processing import ImageProcessor
from src.product_loader import ProductLoader
from src.workflow import (
    assigned_inventory,
    combined_image_status,
    expected_filename,
    image_status,
)


def test_expected_filenames():
    assert expected_filename("ABC-1", "mini") == "ABC-1_mini.jpg"
    assert expected_filename("ABC-1", "sku_4") == "ABC-1_4.jpg"


def test_image_processing_keeps_square_and_jpeg(tmp_path: Path):
    processor = ImageProcessor(canvas_size=1000, mini_size=300, min_image_size=10)
    source = Image.new("RGBA", (700, 400), (255, 0, 0, 128))
    main = tmp_path / "SKU_1.jpg"
    mini = tmp_path / "SKU_mini.jpg"
    assert processor.process_and_save(source, main, 1000)
    assert processor.create_mini_from_main(main, mini)
    assert Image.open(main).size == (1000, 1000)
    assert Image.open(mini).size == (300, 300)
    assert Image.open(main).format == "JPEG"


def test_large_source_can_be_scaled_down_on_canvas(tmp_path: Path):
    processor = ImageProcessor(canvas_size=1000, mini_size=300, min_image_size=10)
    source = Image.new("RGB", (5000, 3000), "green")
    main = tmp_path / "LARGE_1.jpg"
    assert processor.process_and_save(source, main, 1000, scale=0.35)
    assert Image.open(main).size == (1000, 1000)


def test_mini_is_direct_resize_of_composed_main(tmp_path: Path):
    processor = ImageProcessor(canvas_size=1000, mini_size=300, min_image_size=10)
    source = Image.new("RGB", (600, 400), "red")
    main = tmp_path / "SKU_1.jpg"
    mini = tmp_path / "SKU_mini.jpg"
    assert processor.process_and_save(source, main, 1000, scale=0.8)
    assert processor.create_mini_from_main(main, mini)
    main_small = Image.open(main).resize((300, 300), Image.Resampling.LANCZOS)
    actual = Image.open(mini)
    # Center and margin remain effectively identical; JPEG recompression allows
    # a small channel difference.
    assert all(
        abs(a - b) <= 8
        for a, b in zip(main_small.getpixel((150, 150)), actual.getpixel((150, 150)))
    )
    assert all(
        abs(a - b) <= 8
        for a, b in zip(main_small.getpixel((10, 10)), actual.getpixel((10, 10)))
    )


def test_candidate_thumbnail_is_generated_as_local_jpeg(monkeypatch):
    processor = ImageProcessor(min_image_size=10)
    monkeypatch.setattr(
        processor,
        "download_image",
        lambda url, timeout=10: Image.new("RGB", (1200, 800), "blue"),
    )
    payload = processor.download_thumbnail_bytes("https://protected.example/image")
    assert payload is not None
    thumbnail = Image.open(__import__("io").BytesIO(payload))
    assert thumbnail.format == "JPEG"
    assert max(thumbnail.size) == 520


def test_network_download_error_is_handled_without_crashing():
    class BrokenSession:
        def get(self, *args, **kwargs):
            raise TimeoutError("simulated network timeout")

    processor = ImageProcessor()
    processor.session = BrokenSession()
    assert processor.download_image("https://example.test/image.jpg") is None


def test_queue_uses_stock_web_and_missing_main(tmp_path: Path):
    csv = tmp_path / "products.csv"
    csv.write_text(
        "SKU,NOMBRE DEL PRODUCTO,Stock Web,Foto 1 (1200x1200)\n"
        "A,Disponible,2,\nB,Sin stock,0,\nC,Con foto,3,C_1.jpg\n",
        encoding="utf-8",
    )
    loader = ProductLoader(str(csv))
    assert [p["SKU"] for p in loader.get_work_queue()] == ["A"]


def test_catalog_assigned_images_keep_stock_products_out_of_pending(tmp_path: Path):
    csv = tmp_path / "products.csv"
    csv.write_text(
        "SKU,NOMBRE DEL PRODUCTO,Stock Web,Miniatura (300X300),Foto 1 (1200x1200)\n"
        "A,Con imagen asignada,2,A_mini.jpg,A_1.jpg\n"
        "B,Sin imagen asignada,2,,\n"
        "C,Sin stock ni imagen,0,,\n",
        encoding="utf-8",
    )
    loader = ProductLoader(str(csv))
    products = {product["SKU"]: product for product in loader.get_all_products()}
    empty_local = {
        "mini": None,
        "sku_1": None,
        "sku_2": None,
        "sku_3": None,
        "sku_4": None,
    }

    assert image_status(assigned_inventory(products["A"])) == "imagenes_generadas"
    assert combined_image_status(empty_local, products["A"]) == "imagenes_generadas"
    assert combined_image_status(empty_local, products["B"]) == "pendiente"
    assert [product["SKU"] for product in loader.get_work_queue()] == ["B"]


def test_database_sync_and_audit(tmp_path: Path):
    db = Database(str(tmp_path / "test.db"))
    assert db.sync_products([{"SKU": "A", "PRODUCTO": "Producto"}]) == 1
    db.audit("sync", "A", {"rows": 1})
    assert db.recent_audit(1)[0]["action"] == "sync"


def test_database_audit_aliases_remain_compatible(tmp_path: Path):
    db = Database(str(tmp_path / "aliases.db"))
    db.audit("direct", details={"source": "audit"})
    db.record("alias", "SKU-1", {"source": "record"})
    assert db.recent_audit(2)[0]["action"] == "alias"
    visible = db.tail(2)
    assert visible[0]["action"] == "alias"
    assert visible[0]["sku"] == "SKU-1"
    assert visible[0]["details"] == {"source": "record"}


def test_header_normalization():
    assert normalize_header(" Foto_1 (1200x1200) ") == "FOTO 1 (1200X1200)"
