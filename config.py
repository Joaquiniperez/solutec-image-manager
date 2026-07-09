"""Configuration file for Solutec Image Manager."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ============ Proyecto Root ============
PROJECT_ROOT = Path.cwd()

# ============ Rutas ============
DATA_DIR = Path(os.getenv('DATA_DIR', 'data'))
OUTPUT_DIR = Path(os.getenv('OUTPUT_DIR', 'output'))
PRODUCTOS_FILE = os.getenv('PRODUCTOS_FILE', 'productos.csv')

# ============ Imágenes ============
MIN_IMAGE_SIZE = int(os.getenv('MIN_IMAGE_SIZE', '300'))
CANVAS_SIZE = int(os.getenv('CANVAS_SIZE', '1000'))
MINI_SIZE = int(os.getenv('MINI_SIZE', '300'))
IMAGE_QUALITY = int(os.getenv('JPEG_QUALITY', '92'))

# ============ Búsqueda ============
DDG_MAX_RESULTS = 20
DDG_TIMEOUT = 10
SEARCH_CACHE_ENABLED = True

# ============ API Keys (Futuro) ============
SERPAPI_KEY = os.getenv('SERPAPI_KEY', None)

# ============ Streamlit Config ============
STREAMLIT_CONFIG = {
    'theme': {
        'primaryColor': '#1f77b4',
        'backgroundColor': '#ffffff',
        'secondaryBackgroundColor': '#f0f2f6',
        'textColor': '#262730',
    }
}

# ============ UI Messages ============
MESSAGES = {
    'success_download': '✅ Imagen guardada: {}',
    'error_download': '❌ No se pudo descargar la imagen.',
    'error_size': '❌ {}',
    'error_process': '❌ Error al procesar la imagen.',
    'info_no_product': '👈 Selecciona un producto de la lista lateral',
    'info_no_results': '📦 Resultados del caché ({})',
    'success_find': '✅ Encontradas {} imágenes',
    'warning_no_find': 'No se encontraron imágenes',
}

# ============ Validaciones ============
ALLOWED_IMAGE_FORMATS = ['jpg', 'jpeg', 'png', 'webp']
ALLOWED_MIME_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']

# ============ CSV Columns ============
CSV_REQUIRED_COLUMNS = ['SKU', 'PRODUCTO', 'BUSQUEDA']

# ============ Product Status ============
STATUS_PENDIENTE = 'pendiente'
STATUS_APROBADO = 'aprobado'
STATUS_ERROR = 'error'

VARIANTS = ['sku_1', 'sku_2', 'sku_3']

# ============ Funciones Auxiliares ============
def get_output_dir():
    """Get output directory path."""
    return OUTPUT_DIR if OUTPUT_DIR.is_absolute() else PROJECT_ROOT / OUTPUT_DIR


def get_data_dir():
    """Get data directory path."""
    return DATA_DIR if DATA_DIR.is_absolute() else PROJECT_ROOT / DATA_DIR


def get_images_dir():
    """Get approved images directory path."""
    return get_output_dir() / 'imagenes_aprobadas'


def get_productos_path():
    """Get productos.csv path."""
    path = Path(PRODUCTOS_FILE)
    return path if path.is_absolute() else PROJECT_ROOT / path
