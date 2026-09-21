"""Configuration for Solutec Image Manager."""

import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

# Project root
PROJECT_ROOT = Path.cwd()

# Paths
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "output"))
PRODUCTOS_FILE = os.getenv("PRODUCTOS_FILE", "productos.csv")

CONFIG_ERRORS: list[str] = []


def _integer_setting(name: str, default: int, minimum: int, maximum: int) -> int:
    """Use defaults for empty input and collect invalid values for the UI."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
        if minimum <= value <= maximum:
            return value
    except ValueError:
        pass
    CONFIG_ERRORS.append(
        f"{name} debe ser un entero entre {minimum} y {maximum}. "
        "Corregí la configuración y reiniciá la aplicación."
    )
    return default


# Image dimensions accept 1..10000 pixels; JPEG quality accepts 1..100.
# The UI must stop before operations when CONFIG_ERRORS is not empty.
MIN_IMAGE_SIZE = _integer_setting("MIN_IMAGE_SIZE", 300, 1, 10000)
CANVAS_SIZE = _integer_setting("CANVAS_SIZE", 1000, 1, 10000)
MINI_SIZE = _integer_setting("MINI_SIZE", 300, 1, 10000)
IMAGE_QUALITY = _integer_setting("JPEG_QUALITY", 92, 1, 100)


def get_output_dir() -> Path:
    """Return the output directory path."""
    return OUTPUT_DIR if OUTPUT_DIR.is_absolute() else PROJECT_ROOT / OUTPUT_DIR


def get_data_dir() -> Path:
    """Return the data directory path."""
    return DATA_DIR if DATA_DIR.is_absolute() else PROJECT_ROOT / DATA_DIR


def get_images_dir() -> Path:
    """Return the approved images directory path."""
    return get_output_dir() / "imagenes_aprobadas"


def get_productos_path() -> Path:
    """Return the product CSV path."""
    path = Path(PRODUCTOS_FILE)
    return path if path.is_absolute() else PROJECT_ROOT / path
