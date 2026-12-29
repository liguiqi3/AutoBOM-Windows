"""离线本地工作区：SQLite（标准库 sqlite3）。存本地物料库、BOM 与复核结果，不需要任何服务器。"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DEFAULT_DB_NAME = "autobom-local.db"


class LocalStore:
    def __init__(self, db_path: str | Path) -> None:
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self._migrate()

    def _migrate(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                material_code TEXT NOT NULL UNIQUE,
                name TEXT DEFAULT '',
                manufacturer_pn TEXT DEFAULT '',
                package TEXT DEFAULT '',
                category TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS boms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                imported_at TEXT DEFAULT (datetime('now')),
                row_count INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS rows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bom_id INTEGER NOT NULL REFERENCES boms(id) ON DELETE CASCADE,
                row_no INTEGER NOT NULL,
                refdes TEXT DEFAULT '',
                description TEXT DEFAULT '',
                manufacturer_pn TEXT DEFAULT '',
                customer_pn TEXT DEFAULT '',
                package TEXT DEFAULT '',
                qty REAL,
                candidate_code TEXT DEFAULT '',
                score REAL,
                status TEXT DEFAULT 'pending'
            );
            """
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def add_material(self, code: str, name: str = "", manufacturer_pn: str = "", package: str = "", category: str = "") -> None:
        self.conn.execute(
            "INSERT INTO materials (material_code, name, manufacturer_pn, package, category) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(material_code) DO UPDATE SET name=excluded.name, manufacturer_pn=excluded.manufacturer_pn, "
            "package=excluded.package, category=excluded.category",
            (code, name, manufacturer_pn, package, category),
        )
        self.conn.commit()

    def materials(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM materials ORDER BY material_code"))

    def count_materials(self) -> int:
        return int(self.conn.execute("SELECT count(*) FROM materials").fetchone()[0])

    def save_bom(self, filename: str, rows: list[dict]) -> int:
        cur = self.conn.execute("INSERT INTO boms (filename, row_count) VALUES (?, ?)", (filename, len(rows)))
        bom_id = int(cur.lastrowid)
        self.conn.executemany(
            "INSERT INTO rows (bom_id, row_no, refdes, description, manufacturer_pn, customer_pn, package, qty) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (bom_id, r["rowNo"], r.get("refdes", ""), r.get("description", ""), r.get("manufacturerPN", ""), r.get("customerPN", ""), r.get("package", ""), r.get("qty"))
                for r in rows
            ],
        )
        self.conn.commit()
        return bom_id

    def bom_rows(self, bom_id: int) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM rows WHERE bom_id = ? ORDER BY row_no", (bom_id,)))

    def boms(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM boms ORDER BY id DESC"))

    def set_match(self, row_id: int, candidate_code: str, score: float | None, status: str) -> None:
        self.conn.execute("UPDATE rows SET candidate_code=?, score=?, status=? WHERE id=?", (candidate_code, score, status, row_id))
        self.conn.commit()

    def export_bom(self, bom_id: int) -> list[dict]:
        return [
            {
                "rowNo": r["row_no"], "refdes": r["refdes"], "description": r["description"],
                "manufacturerPN": r["manufacturer_pn"], "customerPN": r["customer_pn"], "package": r["package"],
                "qty": r["qty"], "candidate": r["candidate_code"], "score": r["score"], "status": r["status"],
            }
            for r in self.bom_rows(bom_id)
        ]

    def import_materials_json(self, payload: str) -> int:
        data = json.loads(payload)
        count = 0
        for item in data:
            self.add_material(
                str(item.get("materialCode") or item.get("code") or "").strip(),
                str(item.get("name") or item.get("normalizedName") or ""),
                str(item.get("manufacturerPN") or ""),
                str(item.get("package") or item.get("defaultPackage") or ""),
                str(item.get("category") or ""),
            )
            count += 1
        return count
