"""SQLite workflow persistence with separate JSON caches and candidates."""

import json
import os
import threading
import uuid
from pathlib import Path
from typing import Dict, List, Any

from src.workflow import build_default_estado, file_inventory, image_status, now_iso
from src.database import Database


class StorageManager:
    """Keep workflow in SQLite; JSON stores only caches, candidates and legacy input."""
    
    def __init__(self, data_dir: str = "data", approved_images_dir: str = "output/imagenes_aprobadas", database: Database | None = None):
        """
        Initialize storage manager.
        
        Args:
            data_dir: Directory path for data files
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.approved_images_dir = Path(approved_images_dir)
        
        self.estado_file = self.data_dir / "estado_imagenes.json"
        self.cache_file = self.data_dir / "cache_busquedas.json"
        self.candidatos_file = self.data_dir / "candidatos.json"
        self._lock = threading.RLock()
        self.database = database or Database(str(self.data_dir / "solutec.db"))
        
        # Asegurar que los archivos existan
        self._ensure_files_exist()
        self.database.migrate_legacy_json(self.estado_file)
    
    def _ensure_files_exist(self):
        """Create auxiliary stores; the legacy workflow file is read-only input."""
        if not self.cache_file.exists():
            self._write_json(self.cache_file, {})
        if not self.candidatos_file.exists():
            self._write_json(self.candidatos_file, {})
    
    def _read_json(self, filepath: Path) -> Dict[str, Any]:
        """Safely read JSON file."""
        try:
            with self._lock, open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            corrupt = filepath.with_name(
                f"{filepath.name}.corrupt.{now_iso().replace(':', '-')}"
            )
            try:
                filepath.replace(corrupt)
            except OSError:
                pass
            return {}
        except FileNotFoundError:
            return {}
    
    def _write_json(self, filepath: Path, data: Dict[str, Any]):
        """Safely write JSON file."""
        filepath.parent.mkdir(parents=True, exist_ok=True)
        temporary = filepath.with_name(f".{filepath.name}.{uuid.uuid4().hex}.tmp")
        with self._lock:
            try:
                with open(temporary, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(temporary, filepath)
            finally:
                temporary.unlink(missing_ok=True)
    
    # ============ Estado de Imágenes ============
    def load_estado(self) -> Dict[str, Any]:
        """Load workflow state from SQLite, the single source of truth."""
        return self.database.load_workflow()
    
    def _default_product_estado(self) -> Dict[str, Any]:
        """Default state for a product."""
        return build_default_estado()

    def _physical_estado_for_sku(self, sku: str) -> Dict[str, Any]:
        """Calculate product image state from files on disk."""
        estado = self._default_product_estado()
        self.approved_images_dir.mkdir(parents=True, exist_ok=True)

        inventory = file_inventory(sku, self.approved_images_dir)
        for key, value in inventory.items():
            estado[key] = value
        estado["status"] = image_status(inventory)

        return estado

    def sync_estado_with_files(self, skus: List[str]) -> Dict[str, Any]:
        """
        Reconcile SQLite's image inventory with approved files on disk.

        Workflow flags and non-image metadata stay in SQLite. Unchanged
        inventories do not trigger writes or update timestamps.
        """
        estado = self.load_estado()
        changed_skus: List[str] = []

        for sku in skus:
            current = estado.get(sku, self._default_product_estado())
            physical = self._physical_estado_for_sku(sku)
            merged = {**self._default_product_estado(), **current}

            image_keys = ["sku_1", "sku_2", "sku_3", "sku_4", "mini"]
            for key in image_keys:
                merged[key] = physical[key]
            merged["status"] = current.get("workflow_status") or physical["status"]

            if sku not in estado or any(
                current.get(key) != merged[key] for key in [*image_keys, "status"]
            ):
                merged["updated_at"] = now_iso()
                estado[sku] = merged
                changed_skus.append(sku)

        for sku in changed_skus:
            self.database.upsert_workflow(sku, estado[sku])

        return estado

    def get_product_estado(self, sku: str) -> Dict[str, Any]:
        """Get state for a specific SKU."""
        return {
            **self._default_product_estado(),
            **self.database.get_workflow(sku),
        }
    
    def update_product_estado(self, sku: str, estado_data: Dict[str, Any]):
        """Update state for a specific SKU."""
        estado_data["updated_at"] = now_iso()
        estado_data.setdefault("created_at", now_iso())
        self.database.upsert_workflow(sku, estado_data)
    
    def mark_image_approved(self, sku: str, variant: str, filename: str):
        """Mark an image as approved (sku_1, sku_2, or sku_3)."""
        estado = self.get_product_estado(sku)
        estado[variant] = filename
        physical = self._physical_estado_for_sku(sku)
        for key in ["sku_1", "sku_2", "sku_3", "sku_4", "mini", "status"]:
            estado[key] = physical[key]
        self.update_product_estado(sku, estado)
    
    # ============ Cache de Búsquedas ============
    def load_cache_busquedas(self) -> Dict[str, List[Dict[str, str]]]:
        """Load search cache."""
        return self._read_json(self.cache_file)
    
    def save_cache_busquedas(self, cache: Dict[str, List[Dict[str, str]]]):
        """Save search cache."""
        self._write_json(self.cache_file, cache)
    
    def get_cached_images(self, search_term: str) -> List[Dict[str, str]]:
        """Get cached search results for a term."""
        cache = self.load_cache_busquedas()
        return cache.get(search_term, [])
    
    def cache_search_results(self, search_term: str, images: List[Dict[str, str]]):
        """Cache search results for a term."""
        cache = self.load_cache_busquedas()
        cache[search_term] = images
        self.save_cache_busquedas(cache)

    def clear_search_cache(self):
        self.save_cache_busquedas({})

    def ensure_search_cache_version(self, version: str) -> None:
        cache = self.load_cache_busquedas()
        if cache.get("_version") != version:
            self.save_cache_busquedas({"_version": version})
    
    # ============ Candidatos ============
    def load_candidatos(self) -> Dict[str, Any]:
        """Load candidate images data."""
        return self._read_json(self.candidatos_file)
    
    def save_candidatos(self, candidatos: Dict[str, Any]):
        """Save candidate images data."""
        self._write_json(self.candidatos_file, candidatos)
    
    def get_candidatos_for_sku(self, sku: str) -> List[Dict[str, str]]:
        """Get candidate images for a SKU."""
        candidatos = self.load_candidatos()
        return candidatos.get(sku, [])
    
    def save_candidatos_for_sku(self, sku: str, candidatos: List[Dict[str, str]]):
        """Save candidate images for a SKU."""
        data = self.load_candidatos()
        data[sku] = candidatos
        self.save_candidatos(data)
    
    def clear_candidatos_for_sku(self, sku: str):
        """Clear candidate images for a SKU."""
        data = self.load_candidatos()
        if sku in data:
            del data[sku]
        self.save_candidatos(data)
