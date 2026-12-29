"""PySide6 桌面界面（Qt 官方 LGPL 绑定，不用 PyQt）。无显示环境时 main() 会退回命令行。"""
from __future__ import annotations

import sys
from pathlib import Path

_GUI_IMPORT_ERROR = ""
try:
    # 打包后的 exe 里 Qt 的插件在 PySide6/plugins（platforms/qwindows.dll 等），必须显式指给 Qt 查找路径；
    # 否则即使 QtCore 能导入，QApplication 也会找不到平台插件
    import os
    import sys as _sys

    if getattr(_sys, "frozen", False):
        _base = os.path.dirname(_sys.executable)
        _internal = os.path.join(_base, "_internal")
        _pyside_root = os.path.join(_internal, "PySide6")
        if os.path.isdir(_pyside_root):
            if _pyside_root not in _sys.path:
                _sys.path.insert(0, _pyside_root)
            if _internal not in _sys.path:
                _sys.path.insert(0, _internal)
            os.environ.setdefault("QT_PLUGIN_PATH", os.path.join(_pyside_root, "plugins"))
            os.environ.setdefault("QML_IMPORT_PATH", os.path.join(_pyside_root, "qml"))
            # 无控制台的窗口程序里 os.add_dll_directory 才能让 Windows 在 _internal 与 PySide6 目录里找 DLL
            try:
                os.add_dll_directory(_pyside_root)
                os.add_dll_directory(_internal)
                os.add_dll_directory(os.path.join(_internal, "shiboken6"))
            except (AttributeError, OSError):
                pass
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (
        QApplication,
        QFileDialog,
        QHBoxLayout,
        QLabel,
        QListWidget,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QTableWidget,
        QTableWidgetItem,
        QVBoxLayout,
        QWidget,
    )
except Exception as _exc:  # pragma: no cover - 未安装 PySide6 时由 main() 退回命令行
    import traceback as _traceback

    _GUI_IMPORT_ERROR = _traceback.format_exc()
    QApplication = None  # type: ignore

    class QMainWindow:  # type: ignore  # 占位基类：PySide6 导入失败时模块仍可加载（--cli / --version 不受影响）
        def __init__(self, *args, **kwargs) -> None:
            raise ImportError(f"PySide6 不可用：{_GUI_IMPORT_ERROR.strip().splitlines()[-1]}")


class MainWindow(QMainWindow):  # type: ignore[misc]
    def __init__(self, store) -> None:
        super().__init__()
        self.store = store
        self.bom_id: int | None = None
        self.setWindowTitle("AutoBOM Windows · 离线本地模式")
        self.resize(1100, 720)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        bar = QHBoxLayout()
        layout.addLayout(bar)
        self.title = QLabel("离线本地工作区（不需要服务器）")
        bar.addWidget(self.title)
        bar.addStretch(1)
        self.btn_import_bom = QPushButton("导入 BOM…")
        self.btn_import_bom.clicked.connect(self.import_bom)
        bar.addWidget(self.btn_import_bom)
        self.btn_match = QPushButton("离线匹配")
        self.btn_match.clicked.connect(self.run_match)
        bar.addWidget(self.btn_match)
        self.btn_export = QPushButton("导出 CSV")
        self.btn_export.clicked.connect(self.export_csv)
        bar.addWidget(self.btn_export)

        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.bom_list = QListWidget()
        self.bom_list.currentRowChanged.connect(self.load_rows)
        body.addWidget(self.bom_list, 1)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["行号", "位号", "描述", "制造商PN", "封装", "数量", "候选", "状态"])
        body.addWidget(self.table, 3)

    def refresh_boms(self) -> None:
        self.bom_list.clear()
        for row in self.store.boms():
            self.bom_list.addItem(f"#{row['id']} {row['filename']}（{row['row_count']} 行）")
        if self.bom_list.count() > 0 and self.bom_id is None:
            self.bom_list.setCurrentRow(0)

    def import_bom(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择 BOM 文件", "", "BOM (*.xlsx *.csv)")
        if not path:
            return
        from .parser import parse_workbook

        try:
            rows = parse_workbook(path)
            self.bom_id = self.store.save_bom(Path(path).name, [row.to_dict() for row in rows])
        except Exception as exc:
            QMessageBox.warning(self, "导入失败", str(exc))
            return
        self.refresh_boms()

    def run_match(self) -> None:
        if self.bom_id is None:
            return
        from .matcher import match_bom

        match_bom(self.store, self.bom_id)
        self.load_rows()

    def export_csv(self) -> None:
        if self.bom_id is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出结果", "bom-result.csv", "CSV (*.csv)")
        if not path:
            return
        from .parser import export_csv_bytes

        Path(path).write_bytes(export_csv_bytes(self.store.export_bom(self.bom_id)))

    def load_rows(self, *_args) -> None:
        if self.bom_list.currentRow() < 0:
            return
        bom = self.store.boms()[self.bom_list.currentRow()]
        self.bom_id = int(bom["id"])
        rows = self.store.bom_rows(self.bom_id)
        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            for col, value in enumerate([
                row["row_no"], row["refdes"], row["description"], row["manufacturer_pn"],
                row["package"], row["qty"], row["candidate_code"], row["status"],
            ]):
                self.table.setItem(index, col, QTableWidgetItem("" if value is None else str(value)))


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    os = __import__("os")
    has_display = bool(os.environ.get("QT_QPA_PLATFORM")) or sys.platform.startswith("win") or sys.platform == "darwin" or bool(os.environ.get("DISPLAY"))
    if "--cli" in argv or "--version" in argv or "-h" in argv or "--help" in argv:
        from .cli import run

        try:
            return run([a for a in argv[1:] if a != "--cli"])
        except SystemExit:
            raise
        except Exception as exc:  # 窗口程序没有控制台：把失败写进日志文件，方便排查
            import traceback

            log_path = os.path.join(os.environ.get("TEMP", "."), "autobom-windows-cli.log")
            with open(log_path, "w", encoding="utf-8") as handle:
                handle.write(traceback.format_exc())
            print(f"CLI 失败：{exc}（详见 {log_path}）", file=sys.stderr)
            return 1
    if QApplication is None or not has_display:
        if QApplication is None:
            raise ImportError(_GUI_IMPORT_ERROR.strip().splitlines()[-1] if _GUI_IMPORT_ERROR else "PySide6 不可用")
        raise RuntimeError("没有可用的显示环境（DISPLAY 未设置，也没有 QT_QPA_PLATFORM）：窗口模式无法启动")
    from .cli import build_parser
    from .store import LocalStore

    args = build_parser().parse_args(argv[1:]) if len(argv) > 1 else None
    db = args.db if args else str(Path.home() / ".autobom" / "autobom-local.db")
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(LocalStore(db))
    window.refresh_boms()
    window.show()
    return app.exec()
