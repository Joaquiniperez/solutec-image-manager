"""Image processing module using Pillow with ecommerce canvas generation.

Exposes `PRODUCT_SCALE` as the default fraction of canvas occupied by the product.
This module produces RGB JPEGs on white background, with configurable scale and offsets.
"""

import io
from pathlib import Path
from typing import Optional, Tuple
from PIL import Image, ImageOps
import requests
import logging
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Default scale used for product area (fraction of canvas). UI provides 0.65-0.95 slider.
PRODUCT_SCALE = 0.82
Image.MAX_IMAGE_PIXELS = 80_000_000
logger = logging.getLogger(__name__)


class ImageProcessor:
    """Handles image downloading, preview rendering and final processing for ecommerce images."""

    def __init__(self, canvas_size: int = 1000, mini_size: int = 300, min_image_size: int = 300, product_scale: float = PRODUCT_SCALE, max_download_bytes: int = 20_000_000, image_quality: int = 92):
        self.canvas_size = canvas_size
        self.mini_size = mini_size
        self.min_image_size = min_image_size
        self.product_scale = product_scale
        self.max_download_bytes = max_download_bytes
        self.image_quality = max(1, min(100, int(image_quality)))
        retry = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
        )
        self.session = requests.Session()
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def download_image(self, url: str, timeout: int = 10) -> Optional[Image.Image]:
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            if not str(url).lower().startswith(("http://", "https://")):
                return None
            response = self.session.get(url, timeout=(5, timeout), headers=headers, stream=True)
            response.raise_for_status()

            content_type = response.headers.get('content-type', '').lower()
            if not any(img_type in content_type for img_type in ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']):
                return None

            declared = int(response.headers.get("content-length") or 0)
            if declared > self.max_download_bytes:
                return None
            payload = bytearray()
            for chunk in response.iter_content(64 * 1024):
                payload.extend(chunk)
                if len(payload) > self.max_download_bytes:
                    return None
            img = Image.open(io.BytesIO(payload))
            img.load()
            return ImageOps.exif_transpose(img)
        except Exception as e:
            logger.warning("Image download failed for %s: %s", url, e)
            return None

    def validate_image_size(self, image: Image.Image) -> Tuple[bool, str]:
        width, height = image.size
        if width < self.min_image_size or height < self.min_image_size:
            return False, f"Imagen muy pequeña: {width}x{height}px (mínimo: {self.min_image_size}x{self.min_image_size}px)"
        return True, "Tamaño válido"

    def convert_to_rgb(self, image: Image.Image) -> Image.Image:
        if image.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', image.size, (255, 255, 255))
            if image.mode == 'P':
                image = image.convert('RGBA')
            background.paste(image, mask=image.split()[-1] if image.mode in ('RGBA', 'LA') else None)
            return background
        elif image.mode != 'RGB':
            return image.convert('RGB')
        return image

    def create_ecommerce_canvas(self, image: Image.Image, canvas_size: int, scale: float = None, offset_x: int = 0, offset_y: int = 0) -> Image.Image:
        """Create a white square canvas and paste the resized product image centered with scale and offsets.

        Args:
            image: PIL Image
            canvas_size: final canvas size (1000 or 300)
            scale: fraction of canvas occupied by product (0..1). If None use self.product_scale
            offset_x, offset_y: pixels to move image after centering (positive moves right/down)
        """
        if scale is None:
            scale = self.product_scale

        # Clamp scale to UI-supported sensible bounds to avoid extreme results
        min_scale = 0.65
        max_scale = 0.95
        try:
            scale = float(scale)
        except Exception:
            scale = self.product_scale
        if scale < min_scale:
            scale = min_scale
        if scale > max_scale:
            scale = max_scale

        image = self.convert_to_rgb(ImageOps.exif_transpose(image))

        # Determine target area size
        target_side = int(canvas_size * scale)

        # Resize preserving aspect ratio to fit within target_side
        img_copy = image.copy()
        img_copy.thumbnail((target_side, target_side), Image.Resampling.LANCZOS)

        # Create white canvas
        canvas = Image.new('RGB', (canvas_size, canvas_size), (255, 255, 255))

        # Compute centered position
        left = (canvas_size - img_copy.width) // 2 + int(offset_x)
        top = (canvas_size - img_copy.height) // 2 + int(offset_y)

        canvas.paste(img_copy, (left, top))
        return canvas

    def render_preview_bytes(self, image: Image.Image, canvas_size: int, scale: float = None, offset_x: int = 0, offset_y: int = 0) -> bytes:
        """Return JPEG bytes for preview (not saved to disk)."""
        try:
            processed = self.create_ecommerce_canvas(image, canvas_size, scale, offset_x, offset_y)
            buf = io.BytesIO()
            processed.save(buf, format='JPEG', quality=self.image_quality)
            return buf.getvalue()
        except Exception as e:
            logger.exception("Preview rendering failed")
            return b''

    def download_thumbnail_bytes(
        self, url: str, max_side: int = 520, timeout: int = 10
    ) -> Optional[bytes]:
        """Download server-side and return safe local JPEG preview bytes."""
        image = self.download_image(url, timeout=timeout)
        if image is None:
            return None
        return self.thumbnail_bytes_from_image(image, max_side=max_side)

    def thumbnail_bytes_from_image(
        self, image: Image.Image, max_side: int = 520
    ) -> Optional[bytes]:
        """Return local JPEG thumbnail bytes for an already downloaded image."""
        try:
            image = self.convert_to_rgb(ImageOps.exif_transpose(image))
            image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=82, optimize=True)
            return buffer.getvalue()
        except Exception:
            logger.exception("Candidate thumbnail generation failed for %s", url)
            return None

    def process_and_save(self, image: Image.Image, output_path: Path, canvas_size: int, scale: float = None, offset_x: int = 0, offset_y: int = 0) -> bool:
        """Process image and save to `output_path` as JPEG RGB with quality=95."""
        try:
            is_valid, message = self.validate_image_size(image)
            if not is_valid:
                logger.warning("Image validation failed: %s", message)
                return False

            processed = self.create_ecommerce_canvas(image, canvas_size, scale, offset_x, offset_y)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = output_path.with_suffix(".tmp")
            processed.save(temporary, 'JPEG', quality=self.image_quality)
            temporary.replace(output_path)
            return True
        except Exception as e:
            logger.exception("Image processing failed")
            return False

    def create_mini_from_main(self, main_image_path: Path, mini_path: Path, scale: float = None, offset_x: int = 0, offset_y: int = 0) -> bool:
        try:
            if not main_image_path.exists():
                logger.warning("Main image not found: %s", main_image_path)
                return False
            img = ImageOps.exif_transpose(Image.open(main_image_path))
            img = self.convert_to_rgb(img)
            # The main file already contains the final composition and white
            # margins. Resize it directly to avoid applying the scale twice.
            processed = img.resize(
                (self.mini_size, self.mini_size), Image.Resampling.LANCZOS
            )
            mini_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = mini_path.with_suffix(".tmp")
            processed.save(temporary, 'JPEG', quality=self.image_quality)
            temporary.replace(mini_path)
            return True
        except Exception as e:
            logger.exception("Thumbnail creation failed")
            return False

    def load_image_for_preview(self, image_path: Path) -> Optional[Image.Image]:
        try:
            if not image_path.exists():
                return None
            return ImageOps.exif_transpose(Image.open(image_path))
        except Exception as e:
            logger.warning("Image preview load failed for %s: %s", image_path, e)
            return None
