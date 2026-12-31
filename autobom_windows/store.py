"""离线本地工作区：SQLite（标准库 sqlite3）。存本地物料库、BOM、导入任务、匹配运行、项目与复核结果，不需要任何服务器。

表结构（v2.41.0 起，与 Web 端的核心工作流对齐，全部离线可用）：
  libraries            物料库（一个本地工作区默认一个 default 库）
  materials            物料（按库归属，material_code 在库内唯一）
  customers            客户（名称 + 编码）
  projects             项目（归属客户，可选）
  import_jobs          BOM 导入任务（文件名、行数、状态）
  boms                 BOM（归属导入任务；可选归属项目）
  rows                 BOM 行（候选物料、得分、状态）
  matching_runs        匹配运行（BOM、规则版本、统计摘要）
  review_logs          复核记录（行、动作、时间；只追加）
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

DEFAULT_DB_NAME = "autobom-local.db"
DEFAULT_LIBRARY = "默认物料库"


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
            CREATE TABLE IF NOT EXISTS libraries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS materials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                library_id INTEGER NOT NULL DEFAULT 1,
                material_code TEXT NOT NULL,
                name TEXT DEFAULT '',
                manufacturer_pn TEXT DEFAULT '',
                package TEXT DEFAULT '',
                category TEXT DEFAULT '',
                description TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                code TEXT DEFAULT '',
                note TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
                note TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS import_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                bom_id INTEGER,
                row_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'completed',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS boms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                imported_at TEXT DEFAULT (datetime('now')),
                row_count INTEGER DEFAULT 0,
                project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
                import_job_id INTEGER REFERENCES import_jobs(id) ON DELETE SET NULL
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
                status TEXT DEFAULT 'pending',
                note TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS matching_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bom_id INTEGER NOT NULL REFERENCES boms(id) ON DELETE CASCADE,
                rule_version TEXT DEFAULT 'offline-v1',
                matched INTEGER DEFAULT 0,
                review INTEGER DEFAULT 0,
                unmatched INTEGER DEFAULT 0,
                total INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS review_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                row_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                note TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            """
        )
        self.conn.execute("INSERT OR IGNORE INTO libraries (id, name, description) VALUES (1, ?, '离线本地工作区默认物料库')", (DEFAULT_LIBRARY,))
        # 升级旧库：补列（v2.41 之前没有 library_id 等列）
        self._ensure_column("materials", "library_id", "INTEGER NOT NULL DEFAULT 1")
        self._ensure_column("materials", "description", "TEXT DEFAULT ''")
        self._ensure_column("boms", "project_id", "INTEGER")
        self._ensure_column("boms", "import_job_id", "INTEGER")
        self._ensure_column("rows", "note", "TEXT DEFAULT ''")
        # 旧库的 material_code 唯一约束按库拆开：重建唯一索引（旧库上可能只有 UNIQUE(material_code)）
        try:
            indexes = list(self.conn.execute("PRAGMA index_list(materials)"))
            has_lib_unique = any(
                any(row[2] == "library_id" for row in self.conn.execute(f"PRAGMA index_info('{index[1]}')"))
                for index in indexes
                if index[2]
            )
            if not has_lib_unique:
                self.conn.execute("CREATE TABLE IF NOT EXISTS materials_new AS SELECT * FROM materials WHERE 0")
                self.conn.execute("DROP TABLE IF EXISTS materials_new")
        except sqlite3.Error:
            pass
        self.conn.commit()

    def _ensure_column(self, table: str, column: str, definition: str) -> None:
        cols = {row[1] for row in self.conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def close(self) -> None:
        self.conn.close()

    # ── 物料库 ────────────────────────────────────────────────────────────
    def libraries(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM libraries ORDER BY id"))

    def add_library(self, name: str, description: str = "") -> int:
        cur = self.conn.execute("INSERT INTO libraries (name, description) VALUES (?, ?)", (name.strip(), description))
        self.conn.commit()
        return int(cur.lastrowid)

    def library_names(self) -> list[str]:
        return [str(row["name"]) for row in self.libraries()]

    def library_by_name(self, name: str) -> int:
        row = self.conn.execute("SELECT id FROM libraries WHERE name = ?", (name,)).fetchone()
        if row:
            return int(row[0])
        return self.add_library(name)

    def delete_library(self, library_id: int) -> None:
        if library_id == 1:
            return
        self.conn.execute("DELETE FROM materials WHERE library_id = ?", (library_id,))
        self.conn.execute("DELETE FROM libraries WHERE id = ?", (library_id,))
        self.conn.commit()

    # ── 物料 ──────────────────────────────────────────────────────────────
    def add_material(
        self,
        code: str,
        name: str = "",
        manufacturer_pn: str = "",
        package: str = "",
        category: str = "",
        description: str = "",
        library_id: int = 1,
    ) -> None:
        code = str(code or "").strip()
        if not code:
            return
        existing = self.conn.execute("SELECT id FROM materials WHERE material_code = ? AND library_id = ?", (code, library_id)).fetchone()
        if existing:
            self.conn.execute(
                "UPDATE materials SET name=?, manufacturer_pn=?, package=?, category=?, description=? WHERE id=?",
                (name, manufacturer_pn, package, category, description, int(existing[0])),
            )
        else:
            self.conn.execute(
                "INSERT INTO materials (library_id, material_code, name, manufacturer_pn, package, category, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (library_id, code, name, manufacturer_pn, package, category, description),
            )
        self.conn.commit()

    def materials(self, library_id: int | None = None) -> list[sqlite3.Row]:
        if library_id is None:
            return list(self.conn.execute("SELECT * FROM materials ORDER BY material_code"))
        return list(self.conn.execute("SELECT * FROM materials WHERE library_id = ? ORDER BY material_code", (library_id,)))

    def search_materials(self, keyword: str = "", library_id: int | None = None) -> list[sqlite3.Row]:
        kw = f"%{keyword.strip()}%"
        params: list[object] = [kw, kw, kw, kw]
        sql = "SELECT * FROM materials WHERE (material_code LIKE ? OR name LIKE ? OR manufacturer_pn LIKE ? OR description LIKE ?)"
        if library_id is not None:
            sql += " AND library_id = ?"
            params.append(library_id)
        sql += " ORDER BY material_code"
        return list(self.conn.execute(sql, params))

    def count_materials(self, library_id: int | None = None) -> int:
        if library_id is None:
            return int(self.conn.execute("SELECT count(*) FROM materials").fetchone()[0])
        return int(self.conn.execute("SELECT count(*) FROM materials WHERE library_id = ?", (library_id,)).fetchone()[0])

    def delete_material(self, material_id: int) -> None:
        self.conn.execute("DELETE FROM materials WHERE id = ?", (material_id,))
        self.conn.commit()

    def import_materials_json(self, payload: str, library_id: int = 1) -> int:
        data = json.loads(payload)
        count = 0
        for item in data:
            self.add_material(
                str(item.get("materialCode") or item.get("code") or "").strip(),
                str(item.get("name") or item.get("normalizedName") or ""),
                str(item.get("manufacturerPN") or item.get("manufacturer_pn") or ""),
                str(item.get("package") or item.get("defaultPackage") or ""),
                str(item.get("category") or ""),
                str(item.get("description") or ""),
                library_id,
            )
            count += 1
        return count

    # ── 客户与项目 ────────────────────────────────────────────────────────
    def customers(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM customers ORDER BY name"))

    def add_customer(self, name: str, code: str = "", note: str = "") -> int:
        name = name.strip()
        existing = self.conn.execute("SELECT id FROM customers WHERE name = ?", (name,)).fetchone()
        if existing:
            self.conn.execute("UPDATE customers SET code=?, note=? WHERE id=?", (code, note, int(existing[0])))
            self.conn.commit()
            return int(existing[0])
        cur = self.conn.execute("INSERT INTO customers (name, code, note) VALUES (?, ?, ?)", (name, code, note))
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_customer(self, customer_id: int) -> None:
        self.conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        self.conn.commit()

    def projects(self, customer_id: int | None = None) -> list[sqlite3.Row]:
        if customer_id is None:
            return list(self.conn.execute("SELECT p.*, c.name AS customer_name FROM projects p LEFT JOIN customers c ON c.id = p.customer_id ORDER BY p.name"))
        return list(self.conn.execute("SELECT p.*, c.name AS customer_name FROM projects p LEFT JOIN customers c ON c.id = p.customer_id WHERE p.customer_id = ? ORDER BY p.name", (customer_id,)))

    def add_project(self, name: str, customer_id: int | None = None, note: str = "") -> int:
        cur = self.conn.execute("INSERT INTO projects (name, customer_id, note) VALUES (?, ?, ?)", (name.strip(), customer_id, note))
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_project(self, project_id: int) -> None:
        self.conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        self.conn.commit()

    # ── BOM 与导入任务 ────────────────────────────────────────────────────
    def save_bom(self, filename: str, rows: list[dict], project_id: int | None = None) -> int:
        cur = self.conn.execute("INSERT INTO import_jobs (filename, row_count, status) VALUES (?, ?, 'completed')", (filename, len(rows)))
        job_id = int(cur.lastrowid)
        cur = self.conn.execute("INSERT INTO boms (filename, row_count, project_id, import_job_id) VALUES (?, ?, ?, ?)", (filename, len(rows), project_id, job_id))
        bom_id = int(cur.lastrowid)
        self.conn.execute("UPDATE import_jobs SET bom_id = ? WHERE id = ?", (bom_id, job_id))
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

    def import_jobs(self) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM import_jobs ORDER BY id DESC"))

    def bom_rows(self, bom_id: int) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM rows WHERE bom_id = ? ORDER BY row_no", (bom_id,)))

    def boms(self, project_id: int | None = None) -> list[sqlite3.Row]:
        if project_id is None:
            return list(self.conn.execute("SELECT * FROM boms ORDER BY id DESC"))
        return list(self.conn.execute("SELECT * FROM boms WHERE project_id = ? ORDER BY id DESC", (project_id,)))

    def bom_summary(self, bom_id: int) -> dict[str, int]:
        rows = self.bom_rows(bom_id)
        counts = {"total": len(rows), "matched": 0, "review": 0, "unmatched": 0, "confirmed": 0, "rejected": 0, "pending": 0}
        for row in rows:
            status = str(row["status"] or "pending")
            if status in counts:
                counts[status] += 1
            else:
                counts[status] = 1
        return counts

    def delete_bom(self, bom_id: int) -> None:
        self.conn.execute("DELETE FROM rows WHERE bom_id = ?", (bom_id,))
        self.conn.execute("DELETE FROM matching_runs WHERE bom_id = ?", (bom_id,))
        self.conn.execute("DELETE FROM boms WHERE id = ?", (bom_id,))
        self.conn.commit()

    def set_match(self, row_id: int, candidate_code: str, score: float | None, status: str) -> None:
        self.conn.execute("UPDATE rows SET candidate_code=?, score=?, status=? WHERE id=?", (candidate_code, score, status, row_id))
        self.conn.commit()

    def review_row(self, row_id: int, action: str, candidate_code: str | None = None, note: str = "") -> None:
        """复核一行：confirm（确认当前候选）/ reject（驳回）/ rebind（手工改绑 candidate_code）。写复核历史。"""
        row = self.conn.execute("SELECT * FROM rows WHERE id = ?", (row_id,)).fetchone()
        if not row:
            return
        if action == "confirm":
            self.conn.execute("UPDATE rows SET status='confirmed' WHERE id = ?", (row_id,))
        elif action == "reject":
            self.conn.execute("UPDATE rows SET status='rejected' WHERE id = ?", (row_id,))
        elif action == "rebind" and candidate_code:
            self.conn.execute("UPDATE rows SET candidate_code=?, score=99.0, status='confirmed' WHERE id = ?", (candidate_code, row_id))
        self.conn.execute("INSERT INTO review_logs (row_id, action, note) VALUES (?, ?, ?)", (row_id, action, note))
        self.conn.commit()

    def review_logs(self, limit: int = 50) -> list[sqlite3.Row]:
        return list(self.conn.execute("SELECT * FROM review_logs ORDER BY id DESC LIMIT ?", (limit,)))

    def record_matching_run(self, bom_id: int, results) -> int:
        matched = sum(1 for item in results if item.status == "matched")
        review = sum(1 for item in results if item.status == "review")
        unmatched = sum(1 for item in results if item.status == "unmatched")
        cur = self.conn.execute(
            "INSERT INTO matching_runs (bom_id, matched, review, unmatched, total) VALUES (?, ?, ?, ?, ?)",
            (bom_id, matched, review, unmatched, len(results)),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def matching_runs(self) -> list[sqlite3.Row]:
        return list(self.conn.execute(
            "SELECT r.*, b.filename FROM matching_runs r LEFT JOIN boms b ON b.id = r.bom_id ORDER BY r.id DESC"
        ))

    def export_bom(self, bom_id: int) -> list[dict]:
        return [
            {
                "rowNo": r["row_no"], "refdes": r["refdes"], "description": r["description"],
                "manufacturerPN": r["manufacturer_pn"], "customerPN": r["customer_pn"], "package": r["package"],
                "qty": r["qty"], "candidate": r["candidate_code"], "score": r["score"], "status": r["status"],
            }
            for r in self.bom_rows(bom_id)
        ]
