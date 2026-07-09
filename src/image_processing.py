"""Image processing module using Pillow with ecommerce canvas generation.

Exposes `PRODUCT_SCALE` as the default fraction of canvas occupied by the product.
This module produces RGB JPEGs on white background, with configurable scale and offsets.
"""

import io
from pathlib import Path
from typing import Optional, Tuple
from PIL import Image
import requests

# Default scale used for product area (fraction of canvas). UI provides 0.65-0.95 slider.
PRODUCT_SCALE = 0.82


class ImageProcessor:
    """Handles image downloading, preview rendering and final processing for ecommerce images."""

    def __init__(self, canvas_size: int = 1000, mini_size: int = 300, min_image_size: int = 300, product_scale: float = PRODUCT_SCALE):
        self.canvas_size = canvas_size
        self.mini_size = mini_size
        self.min_image_size = min_image_size
        self.product_scale = product_scale

    def download_image(self, url: str, timeout: int = 10) -> Optional[Image.Image]:
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, timeout=timeout, headers=headers, stream=True)
            response.raise_for_status()

            content_type = response.headers.get('content-type', '').lower()
            if not any(img_type in content_type for img_type in ['image/jpeg', 'image/jpg', 'image/png', 'image/webp']):
                return None

            img = Image.open(io.BytesIO(response.content))
            img.load()
            return img
        except Exception as e:
            print(f"Error downloading image from {url}: {e}")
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

        image = self.convert_to_rgb(image)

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
            processed.save(buf, format='JPEG', quality=95)
            return buf.getvalue()
        except Exception as e:
            print(f"Error rendering preview: {e}")
            return b''

    def process_and_save(self, image: Image.Image, output_path: Path, canvas_size: int, scale: float = None, offset_x: int = 0, offset_y: int = 0) -> bool:
        """Process image and save to `output_path` as JPEG RGB with quality=95."""
        try:
            is_valid, message = self.validate_image_size(image)
            if not is_valid:
                print(f"Image validation failed: {message}")
                return False

            processed = self.create_ecommerce_canvas(image, canvas_size, scale, offset_x, offset_y)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            processed.save(output_path, 'JPEG', quality=95)
            return True
        except Exception as e:
            print(f"Error processing image: {e}")
            return False

    def create_mini_from_main(self, main_image_path: Path, mini_path: Path, scale: float = None, offset_x: int = 0, offset_y: int = 0) -> bool:
        try:
            if not main_image_path.exists():
                print(f"Main image not found: {main_image_path}")
                return False
            img = Image.open(main_image_path)
            img = self.convert_to_rgb(img)

            # Re-use create_ecommerce_canvas but target mini_size
            processed = self.create_ecommerce_canvas(img, self.mini_size, scale or self.product_scale, offset_x, offset_y)
            mini_path.parent.mkdir(parents=True, exist_ok=True)
            processed.save(mini_path, 'JPEG', quality=95)
            return True
        except Exception as e:
            print(f"Error creating mini image: {e}")
            return False

    def load_image_for_preview(self, image_path: Path) -> Optional[Image.Image]:
        try:
            if not image_path.exists():
                return None
            return Image.open(image_path)
        except Exception as e:
            print(f"Error loading image for preview: {e}")
            return None
