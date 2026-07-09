"""SQLite persistence for products, workflow state and append-only audit."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: str = "data/solutec.db"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")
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
                """
            )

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

