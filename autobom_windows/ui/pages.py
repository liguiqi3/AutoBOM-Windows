"""各页面：总览、BOM 导入与复核、物料库、匹配运行、客户与项目、导入任务、设置。"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from ..matcher import candidates_for_row, match_bom
from ..parser import export_csv_bytes, parse_workbook
from ..version import __version__
from .widgets import fill_table, make_table, selected_row_id


class DashboardPage(QWidget):
    """总览：本地工作区数字（BOM、物料库、客户与项目、导入与匹配运行）。"""

    def __init__(self, store, on_navigate=None) -> None:
        super().__init__()
        self.store = store
        self.on_navigate = on_navigate
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("离线本地工作区（不需要服务器）"))
        self.kpi = QLabel("")
        self.kpi.setStyleSheet("font-size: 16px; padding: 8px 0;")
        layout.addWidget(self.kpi)
        self.recent = make_table(["#", "BOM", "行数", "已匹配", "待复核", "未匹配", "确认", "驳回", "项目"])
        layout.addWidget(self.recent, 1)
        bar = QHBoxLayout()
        for label, page in [("去导入 BOM", "boms"), ("去物料库", "materials"), ("去复核", "review")]:
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, target=page: self.on_navigate(target) if self.on_navigate else None)
            bar.addWidget(button)
        bar.addStretch(1)
        layout.addLayout(bar)

    def refresh(self) -> None:
        store = self.store
        boms = store.boms()
        rows = []
        for bom in boms[:20]:
            summary = store.bom_summary(int(bom["id"]))
            rows.append([
                bom["id"], bom["filename"], bom["row_count"], summary.get("matched", 0), summary.get("review", 0) + summary.get("pending", 0) - 0,
                summary.get("unmatched", 0), summary.get("confirmed", 0), summary.get("rejected", 0), bom["project_id"] or "—",
            ])
        fill_table(self.recent, rows)
        self.kpi.setText(
            f"物料库 {len(store.libraries())} 个 · 物料 {store.count_materials()} 只 · 客户 {len(store.customers())} 个 · "
            f"项目 {len(store.projects())} 个 · BOM {len(boms)} 份 · 导入任务 {len(store.import_jobs())} 个 · 匹配运行 {len(store.matching_runs())} 次"
        )


class BomImportPage(QWidget):
    """BOM 导入：选择 .xlsx/.csv（可同时多份）导入本地工作区，可归属到项目。"""

    def __init__(self, store, on_changed=None) -> None:
        super().__init__()
        self.store = store
        self.on_changed = on_changed
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("导入 BOM（.xlsx / .csv，可多选；离线解析，不需要服务器）"))
        form = QFormLayout()
        self.project_combo = QComboBox()
        form.addRow("归属项目（可选）", self.project_combo)
        layout.addLayout(form)
        row = QHBoxLayout()
        self.btn_file = QPushButton("选择文件并导入…")
        self.btn_file.clicked.connect(self.choose_and_import)
        row.addWidget(self.btn_file)
        row.addStretch(1)
        layout.addLayout(row)
        self.log = QListWidget()
        layout.addWidget(self.log, 1)

    def refresh(self) -> None:
        self.project_combo.clear()
        self.project_combo.addItem("（不归属项目）", None)
        for project in self.store.projects():
            suffix = f" · {project['customer_name']}" if project["customer_name"] else ""
            self.project_combo.addItem(f"{project['name']}{suffix}", int(project["id"]))

    def import_files(self, paths: list[str]) -> int:
        project_id = self.project_combo.currentData()
        imported = 0
        for path in paths:
            try:
                rows = parse_workbook(path)
                bom_id = self.store.save_bom(Path(path).name, [row.to_dict() for row in rows], project_id)
            except Exception as exc:  # noqa: BLE001 - 单文件失败不影响其它文件
                self.log.addItem(f"✗ {Path(path).name}：{exc}")
                continue
            imported += 1
            self.log.addItem(f"✓ {Path(path).name} → BOM #{bom_id}（{len(rows)} 行）")
        if imported and self.on_changed:
            self.on_changed()
        return imported

    def choose_and_import(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "选择 BOM 文件", "", "BOM (*.xlsx *.xlsm *.csv)")
        if paths:
            self.import_files(paths)


class ReviewPage(QWidget):
    """复核：左侧本地 BOM 列表，右侧逐行表；确认 / 驳回 / 手工改绑候选、离线匹配、导出 CSV。"""

    def __init__(self, store, on_changed=None) -> None:
        super().__init__()
        self.store = store
        self.on_changed = on_changed
        self.bom_id: int | None = None
        layout = QVBoxLayout(self)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("离线本地工作区（不需要服务器）"))
        bar.addStretch(1)
        self.btn_import_bom = QPushButton("导入 BOM…")
        self.btn_import_bom.clicked.connect(self.import_bom)
        bar.addWidget(self.btn_import_bom)
        self.btn_match = QPushButton("离线匹配")
        self.btn_match.clicked.connect(self.run_match)
        bar.addWidget(self.btn_match)
        self.btn_confirm = QPushButton("确认所选")
        self.btn_confirm.clicked.connect(lambda: self.review_selected("confirm"))
        bar.addWidget(self.btn_confirm)
        self.btn_reject = QPushButton("驳回所选")
        self.btn_reject.clicked.connect(lambda: self.review_selected("reject"))
        bar.addWidget(self.btn_reject)
        self.btn_export = QPushButton("导出 CSV")
        self.btn_export.clicked.connect(self.export_csv)
        bar.addWidget(self.btn_export)
        layout.addLayout(bar)

        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.bom_list = QListWidget()
        self.bom_list.currentRowChanged.connect(self.load_rows)
        body.addWidget(self.bom_list, 1)

        right = QVBoxLayout()
        body.addLayout(right, 3)
        self.table = make_table(["行号", "位号", "描述", "制造商PN", "封装", "数量", "候选", "得分", "状态"])
        right.addWidget(self.table, 1)
        self.rebind_row = QHBoxLayout()
        self.rebind_row.addWidget(QLabel("手工改绑候选："))
        self.candidate_combo = QComboBox()
        self.candidate_combo.setMinimumWidth(220)
        self.rebind_row.addWidget(self.candidate_combo)
        self.btn_rebind = QPushButton("改绑并确认")
        self.btn_rebind.clicked.connect(self.rebind_selected)
        self.rebind_row.addWidget(self.btn_rebind)
        self.rebind_row.addStretch(1)
        right.addLayout(self.rebind_row)

    def refresh_boms(self) -> None:
        self.bom_list.blockSignals(True)
        self.bom_list.clear()
        for row in self.store.boms():
            self.bom_list.addItem(f"#{row['id']} {row['filename']}（{row['row_count']} 行）")
        self.bom_list.blockSignals(False)
        if self.bom_list.count() > 0 and self.bom_id is None:
            self.bom_list.setCurrentRow(0)
        elif self.bom_id is not None:
            self.bom_list.setCurrentRow(0)

    def import_bom(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 BOM 文件", "", "BOM (*.xlsx *.xlsm *.csv)")
        if not path:
            return
        try:
            rows = parse_workbook(path)
            self.bom_id = self.store.save_bom(Path(path).name, [row.to_dict() for row in rows])
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "导入失败", str(exc))
            return
        self.refresh_boms()
        if self.on_changed:
            self.on_changed()

    def run_match(self) -> None:
        if self.bom_id is None:
            return
        match_bom(self.store, self.bom_id)
        self.load_rows()
        if self.on_changed:
            self.on_changed()

    def export_csv(self) -> None:
        if self.bom_id is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出结果", "bom-result.csv", "CSV (*.csv)")
        if not path:
            return
        Path(path).write_bytes(export_csv_bytes(self.store.export_bom(self.bom_id)))

    def load_rows(self, *_args) -> None:
        boms = self.store.boms()
        if self.bom_list.currentRow() < 0 or self.bom_list.currentRow() >= len(boms):
            return
        bom = boms[self.bom_list.currentRow()]
        self.bom_id = int(bom["id"])
        rows = self.store.bom_rows(self.bom_id)
        fill_table(
            self.table,
            [
                [
                    row["row_no"], row["refdes"], row["description"], row["manufacturer_pn"],
                    row["package"], row["qty"], row["candidate_code"], row["score"], row["status"],
                ]
                for row in rows
            ],
        )
        # 手工改绑候选：当前行在本地物料里打分最高的前 5 个（含已选候选）
        self.candidate_combo.clear()
        current = self.table.currentRow()
        if 0 <= current < len(rows):
            materials = [dict(m) for m in self.store.materials()]
            for score, code in candidates_for_row(dict(rows[current]), materials, limit=8):
                self.candidate_combo.addItem(f"{code}（{score:.0f}）", code)
        self.candidate_combo.addItem("（直接输入编码）", None)

    def _current_row_id(self) -> int | None:
        rows = self.store.bom_rows(self.bom_id) if self.bom_id is not None else []
        index = self.table.currentRow()
        if 0 <= index < len(rows):
            return int(rows[index]["id"])
        return None

    def review_selected(self, action: str) -> None:
        row_id = self._current_row_id()
        if row_id is None:
            return
        self.store.review_row(row_id, action)
        self.load_rows()
        if self.on_changed:
            self.on_changed()

    def rebind_selected(self) -> None:
        row_id = self._current_row_id()
        if row_id is None:
            return
        code = self.candidate_combo.currentData()
        if not code:
            text = self.candidate_combo.currentText().strip()
            if not text:
                return
            code = text
        self.store.review_row(row_id, "rebind", str(code))
        self.load_rows()
        if self.on_changed:
            self.on_changed()


class MaterialsPage(QWidget):
    """物料库：选择本地物料库、搜索、新增与删除物料。"""

    def __init__(self, store) -> None:
        super().__init__()
        self.store = store
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.library_combo = QComboBox()
        self.library_combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(QLabel("物料库："))
        bar.addWidget(self.library_combo)
        self.search = QLineEdit()
        self.search.setPlaceholderText("按编码 / 名称 / 料号 / 描述搜索…")
        self.search.textChanged.connect(self.refresh)
        bar.addWidget(self.search, 1)
        bar.addWidget(QLabel("新物料库："))
        self.new_library = QLineEdit()
        self.new_library.setPlaceholderText("名称")
        self.new_library.setMaximumWidth(140)
        bar.addWidget(self.new_library)
        btn_new_lib = QPushButton("新建")
        btn_new_lib.clicked.connect(self.create_library)
        bar.addWidget(btn_new_lib)
        layout.addLayout(bar)

        form = QHBoxLayout()
        self.code = QLineEdit()
        self.code.setPlaceholderText("物料编码")
        self.name = QLineEdit()
        self.name.setPlaceholderText("名称")
        self.mpn = QLineEdit()
        self.mpn.setPlaceholderText("制造商 PN")
        self.package = QLineEdit()
        self.package.setPlaceholderText("封装")
        for field in (self.code, self.name, self.mpn, self.package):
            field.setMaximumWidth(160)
            form.addWidget(field)
        btn_add = QPushButton("添加 / 更新物料")
        btn_add.clicked.connect(self.add_material)
        form.addWidget(btn_add)
        btn_del = QPushButton("删除所选")
        btn_del.clicked.connect(self.delete_material)
        form.addWidget(btn_del)
        layout.addLayout(form)

        self.table = make_table(["ID", "编码", "名称", "制造商PN", "封装", "类别", "描述"])
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        current = self.library_combo.currentData()
        self.library_combo.blockSignals(True)
        self.library_combo.clear()
        libraries = self.store.libraries()
        for library in libraries:
            self.library_combo.addItem(f"{library['name']}（{self.store.count_materials(int(library['id']))}）", int(library["id"]))
        if current is not None:
            index = self.library_combo.findData(current)
            if index >= 0:
                self.library_combo.setCurrentIndex(index)
        self.library_combo.blockSignals(False)
        library_id = self.library_combo.currentData()
        rows = self.store.search_materials(self.search.text() if hasattr(self, "search") else "", library_id)
        fill_table(self.table, [[r["id"], r["material_code"], r["name"], r["manufacturer_pn"], r["package"], r["category"], r["description"]] for r in rows])

    def create_library(self) -> None:
        name = self.new_library.text().strip()
        if not name:
            return
        self.store.add_library(name)
        self.new_library.clear()
        self.refresh()

    def add_material(self) -> None:
        code = self.code.text().strip()
        if not code:
            return
        library_id = self.library_combo.currentData() or 1
        self.store.add_material(code, self.name.text().strip(), self.mpn.text().strip(), self.package.text().strip(), library_id=library_id)
        self.code.clear()
        self.name.clear()
        self.mpn.clear()
        self.package.clear()
        self.refresh()

    def delete_material(self) -> None:
        material_id = selected_row_id(self.table, 0)
        if material_id:
            self.store.delete_material(material_id)
            self.refresh()


class RunsPage(QWidget):
    """匹配运行：历史运行的统计摘要。"""

    def __init__(self, store) -> None:
        super().__init__()
        self.store = store
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("匹配运行记录（每次离线匹配记一条）"))
        self.table = make_table(["#", "BOM", "规则版本", "已匹配", "待复核", "未匹配", "总行数", "时间"])
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        rows = [
            [r["id"], r["filename"] or r["bom_id"], r["rule_version"], r["matched"], r["review"], r["unmatched"], r["total"], r["created_at"]]
            for r in self.store.matching_runs()
        ]
        fill_table(self.table, rows)


class CustomersProjectsPage(QWidget):
    """客户与项目。"""

    def __init__(self, store) -> None:
        super().__init__()
        self.store = store
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("客户与项目"))
        row = QHBoxLayout()
        self.customer_name = QLineEdit()
        self.customer_name.setPlaceholderText("客户名称")
        row.addWidget(self.customer_name)
        self.customer_code = QLineEdit()
        self.customer_code.setPlaceholderText("编码")
        row.addWidget(self.customer_code)
        btn_customer = QPushButton("添加客户")
        btn_customer.clicked.connect(self.add_customer)
        row.addWidget(btn_customer)
        layout.addLayout(row)
        self.customers_table = make_table(["ID", "名称", "编码", "备注"])
        layout.addWidget(self.customers_table, 1)

        row2 = QHBoxLayout()
        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("项目名称")
        row2.addWidget(self.project_name)
        self.project_customer = QComboBox()
        row2.addWidget(self.project_customer)
        btn_project = QPushButton("添加项目")
        btn_project.clicked.connect(self.add_project)
        row2.addWidget(btn_project)
        layout.addLayout(row2)
        self.projects_table = make_table(["ID", "项目", "客户", "备注"])
        layout.addWidget(self.projects_table, 1)

    def refresh(self) -> None:
        customers = self.store.customers()
        fill_table(self.customers_table, [[c["id"], c["name"], c["code"], c["note"]] for c in customers])
        self.project_customer.clear()
        self.project_customer.addItem("（不归属客户）", None)
        for customer in customers:
            self.project_customer.addItem(str(customer["name"]), int(customer["id"]))
        fill_table(self.projects_table, [[p["id"], p["name"], p["customer_name"] or "—", p["note"]] for p in self.store.projects()])

    def add_customer(self) -> None:
        name = self.customer_name.text().strip()
        if not name:
            return
        self.store.add_customer(name, self.customer_code.text().strip())
        self.customer_name.clear()
        self.customer_code.clear()
        self.refresh()

    def add_project(self) -> None:
        name = self.project_name.text().strip()
        if not name:
            return
        self.store.add_project(name, self.project_customer.currentData())
        self.project_name.clear()
        self.refresh()


class ImportJobsPage(QWidget):
    """导入任务：本地 BOM 导入的记录。"""

    def __init__(self, store) -> None:
        super().__init__()
        self.store = store
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("导入任务（离线本地解析的记录）"))
        self.table = make_table(["#", "文件名", "行数", "状态", "BOM", "时间"])
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        rows = [[j["id"], j["filename"], j["row_count"], j["status"], j["bom_id"] or "—", j["created_at"]] for j in self.store.import_jobs()]
        fill_table(self.table, rows)


class SettingsPage(QWidget):
    """关于与设置：版本、本地工作区位置、复核历史。"""

    def __init__(self, store) -> None:
        super().__init__()
        self.store = store
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"AutoBOM Windows {__version__} · 离线本地模式"))
        self.info = QLabel("")
        layout.addWidget(self.info)
        layout.addWidget(QLabel("最近复核记录（只追加）"))
        self.table = make_table(["#", "行", "动作", "备注", "时间"])
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        self.info.setText(f"本地工作区数据库：{self.store.path}")
        rows = [[r["id"], r["row_id"], r["action"], r["note"], r["created_at"]] for r in self.store.review_logs(100)]
        fill_table(self.table, rows)
