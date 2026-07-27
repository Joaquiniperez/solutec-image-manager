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

# Image processing
MIN_IMAGE_SIZE = int(os.getenv("MIN_IMAGE_SIZE", "300"))
CANVAS_SIZE = int(os.getenv("CANVAS_SIZE", "1000"))
MINI_SIZE = int(os.getenv("MINI_SIZE", "300"))
IMAGE_QUALITY = int(os.getenv("JPEG_QUALITY", "92"))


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
