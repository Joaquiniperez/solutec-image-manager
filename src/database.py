"""SQLite persistence for products, workflow state and append-only audit."""

from __future__ import annotations

import json
import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List

logger = logging.getLogger(__name__)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str = "data/solutec.db"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def migrate(self) -> None:
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS products (
                    sku TEXT PRIMARY KEY, name TEXT NOT NULL, gtin TEXT DEFAULT '',
                    stock TEXT DEFAULT '', source_row INTEGER, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workflow (
                    sku TEXT PRIMARY KEY REFERENCES products(sku) ON DELETE CASCADE,
                    status TEXT NOT NULL DEFAULT 'pendiente',
                    mini TEXT, image_1 TEXT, image_2 TEXT, image_3 TEXT, image_4 TEXT,
                    filezilla_uploaded INTEGER NOT NULL DEFAULT 0,
                    output_csv_updated INTEGER NOT NULL DEFAULT 0,
                    data_map_mapped INTEGER NOT NULL DEFAULT 0,
                    sources_json TEXT NOT NULL DEFAULT '[]', notes TEXT NOT NULL DEFAULT '',
                    error TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL,
                    sku TEXT, action TEXT NOT NULL, details_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                """
            )
            columns = {row["name"] for row in db.execute("PRAGMA table_info(workflow)")}
            if "search_term" not in columns:
                db.execute("ALTER TABLE workflow ADD COLUMN search_term TEXT")

    def sync_products(self, products: Iterable[Dict[str, str]]) -> int:
        count = 0
        with self.connect() as db:
            for product in products:
                sku = product["SKU"].strip()
                if not sku:
                    continue
                now = utc_now()
                db.execute(
                    """INSERT INTO products(sku,name,gtin,stock,source_row,updated_at)
                       VALUES(?,?,?,?,?,?)
                       ON CONFLICT(sku) DO UPDATE SET name=excluded.name, gtin=excluded.gtin,
                       stock=excluded.stock, source_row=excluded.source_row,
                       updated_at=excluded.updated_at""",
                    (
                        sku, product.get("PRODUCTO", ""), product.get("GTIN", ""),
                        product.get("STOCK", ""), product.get("SOURCE_ROW") or None, now,
                    ),
                )
                db.execute(
                    """INSERT OR IGNORE INTO workflow(sku,created_at,updated_at)
                       VALUES(?,?,?)""",
                    (sku, now, now),
                )
                count += 1
        return count

    def audit(self, action: str, sku: str = "", details: Dict | None = None) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT INTO audit(occurred_at,sku,action,details_json) VALUES(?,?,?,?)",
                (utc_now(), sku, action, json.dumps(details or {}, ensure_ascii=False)),
            )

    def recent_audit(self, limit: int = 100) -> List[Dict]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def record(self, action: str, sku: str = "", details: Dict | None = None) -> None:
        self.audit(action, sku, details)

    def tail(self, limit: int = 50) -> List[Dict]:
        rows = self.recent_audit(limit)
        return [
            {
                "timestamp": row["occurred_at"],
                "action": row["action"],
                "sku": row["sku"] or "",
                "details": json.loads(row["details_json"]),
            }
            for row in rows
        ]

    @staticmethod
    def _workflow_row_to_state(row: sqlite3.Row) -> Dict:
        values = dict(row)
        return {
                **({"BUSQUEDA": values["search_term"]} if values.get("search_term") is not None else {}),
                "status": values["status"],
                "mini": values["mini"],
                "sku_1": values["image_1"],
                "sku_2": values["image_2"],
                "sku_3": values["image_3"],
                "sku_4": values["image_4"],
                "filezilla_uploaded": bool(values["filezilla_uploaded"]),
                "output_csv_updated": bool(values["output_csv_updated"]),
                "data_map_1_mapped": bool(values["data_map_mapped"]),
                "source_images": json.loads(values["sources_json"] or "[]"),
                "notas": values["notes"],
                "error": values["error"],
                "workflow_status": values["status"]
                if values["status"] in {
                    "listo_filezilla",
                    "subido_filezilla",
                    "actualizado_output_csv",
                    "mapeado_data_map_1",
                    "error",
                }
                else "",
                "created_at": values["created_at"],
                "updated_at": values["updated_at"],
            }
    def load_workflow(self) -> Dict[str, Dict]:
        with self.connect() as db:
            rows = db.execute("SELECT * FROM workflow").fetchall()
        states: Dict[str, Dict] = {}
        for row in rows:
            states[row["sku"]] = self._workflow_row_to_state(row)
        return states

    def get_workflow(self, sku: str) -> Dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM workflow WHERE sku=?", (sku,)).fetchone()
        return self._workflow_row_to_state(row) if row else {}

    def upsert_workflow(self, sku: str, state: Dict) -> None:
        with self.connect() as db:
            self._upsert_workflow(db, sku, state)

    @staticmethod
    def _upsert_workflow(db: sqlite3.Connection, sku: str, state: Dict) -> None:
        """Write a state using the caller's transaction."""
        now = utc_now()
        workflow_status = state.get("workflow_status") or state.get("status") or "pendiente"
        db.execute(
            """INSERT OR IGNORE INTO products(sku,name,updated_at)
               VALUES(?,?,?)""",
            (sku, sku, now),
        )
        db.execute(
            """INSERT INTO workflow(
                sku,status,mini,image_1,image_2,image_3,image_4,
                filezilla_uploaded,output_csv_updated,data_map_mapped,
                sources_json,notes,error,created_at,updated_at,search_term
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(sku) DO UPDATE SET
                status=excluded.status, mini=excluded.mini,
                image_1=excluded.image_1, image_2=excluded.image_2,
                image_3=excluded.image_3, image_4=excluded.image_4,
                filezilla_uploaded=excluded.filezilla_uploaded,
                output_csv_updated=excluded.output_csv_updated,
                data_map_mapped=excluded.data_map_mapped,
                sources_json=excluded.sources_json, notes=excluded.notes,
                error=excluded.error, updated_at=excluded.updated_at,
                search_term=COALESCE(excluded.search_term, workflow.search_term)""",
            (
                sku,
                workflow_status,
                state.get("mini"),
                state.get("sku_1"),
                state.get("sku_2"),
                state.get("sku_3"),
                state.get("sku_4"),
                int(bool(state.get("filezilla_uploaded"))),
                int(bool(state.get("output_csv_updated"))),
                int(bool(state.get("data_map_1_mapped"))),
                json.dumps(state.get("source_images", []), ensure_ascii=False),
                state.get("notas", ""),
                state.get("error", ""),
                state.get("created_at") or now,
                now,
                state.get("BUSQUEDA"),
            ),
        )

    def migrate_legacy_json(self, json_path: Path) -> int:
        """Import absent workflow rows once, without modifying the legacy source.

        SQLite is authoritative for every existing SKU. The marker and all
        imported rows are committed together, so interrupted imports can retry.
        """
        marker = "legacy_estado_imagenes_migrated"
        with self.connect() as db:
            if db.execute("SELECT 1 FROM metadata WHERE key=?", (marker,)).fetchone():
                return 0
        try:
            payload = json.loads(json_path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return 0
        except (OSError, UnicodeError, json.JSONDecodeError):
            logger.warning("Legacy workflow JSON could not be read; source preserved for retry")
            return 0
        if not isinstance(payload, dict) or any(
            not sku.strip() or not isinstance(state, dict)
            for sku, state in payload.items()
        ):
            logger.warning("Invalid legacy workflow JSON; source preserved for retry")
            return 0

        imported = 0
        with self.connect() as db:
            # Prevent another importer/writer inserting a SKU between checking
            # its presence and writing the legacy state.
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM metadata WHERE key=?", (marker,)).fetchone():
                return 0
            for sku, state in payload.items():
                if db.execute("SELECT 1 FROM workflow WHERE sku=?", (sku,)).fetchone():
                    continue
                self._upsert_workflow(db, sku, state)
                imported += 1
            db.execute(
                "INSERT INTO metadata(key,value) VALUES(?,?)",
                (marker, utc_now()),
            )
        return imported

    def prune_audit(self, keep_latest: int = 50_000) -> int:
        with self.connect() as db:
            cursor = db.execute(
                """DELETE FROM audit WHERE id NOT IN (
                    SELECT id FROM audit ORDER BY id DESC LIMIT ?
                )""",
                (keep_latest,),
            )
            return cursor.rowcount
