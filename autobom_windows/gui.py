"""PySide6 桌面界面（Qt 官方 LGPL 绑定，不用 PyQt）：左侧导航 + 多页面工作台。
无显示环境时 main() 会退回命令行（--cli / --version 不加载 PySide6）。"""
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
            try:
                os.add_dll_directory(_pyside_root)
                os.add_dll_directory(_internal)
                os.add_dll_directory(os.path.join(_internal, "shiboken6"))
            except (AttributeError, OSError):
                pass
    from PySide6.QtWidgets import (
        QApplication,
        QHBoxLayout,
        QLabel,
        QListWidget,
        QMainWindow,
        QStackedWidget,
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


NAV_ITEMS = [
    ("dashboard", "总览"),
    ("review", "复核工作台"),
    ("boms", "BOM 导入"),
    ("materials", "物料库"),
    ("runs", "匹配运行"),
    ("customers", "客户与项目"),
    ("jobs", "导入任务"),
    ("settings", "设置与关于"),
]


class MainWindow(QMainWindow):  # type: ignore[misc]
    def __init__(self, store) -> None:
        super().__init__()
        from .ui.pages import (
            BomImportPage,
            CustomersProjectsPage,
            DashboardPage,
            ImportJobsPage,
            MaterialsPage,
            ReviewPage,
            RunsPage,
            SettingsPage,
        )

        self.store = store
        self.bom_id: int | None = None
        self.setWindowTitle("AutoBOM Windows · 离线本地模式")
        self.resize(1240, 780)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)

        self.nav = QListWidget()
        self.nav.setFixedWidth(160)
        for key, label in NAV_ITEMS:
            self.nav.addItem(label)
        layout.addWidget(self.nav)

        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)

        self.page_dashboard = DashboardPage(store, on_navigate=self.navigate)
        self.page_review = ReviewPage(store, on_changed=self.refresh_all)
        self.page_boms = BomImportPage(store, on_changed=self.refresh_all)
        self.page_materials = MaterialsPage(store)
        self.page_runs = RunsPage(store)
        self.page_customers = CustomersProjectsPage(store)
        self.page_jobs = ImportJobsPage(store)
        self.page_settings = SettingsPage(store)
        self.page_order = [
            self.page_dashboard,
            self.page_review,
            self.page_boms,
            self.page_materials,
            self.page_runs,
            self.page_customers,
            self.page_jobs,
            self.page_settings,
        ]
        for page in self.page_order:
            self.pages.addWidget(page)
        self.nav.currentRowChanged.connect(self.show_page)
        self.nav.setCurrentRow(0)

        # 兼容旧属性（冒烟用例与外部脚本用）：当前复核页的 BOM 列表与行表
        self.bom_list = self.page_review.bom_list
        self.table = self.page_review.table

    def show_page(self, index: int) -> None:
        if 0 <= index < len(self.page_order):
            self.pages.setCurrentIndex(index)
            self.refresh_current()

    def navigate(self, page_key: str) -> None:
        for index, (key, _label) in enumerate(NAV_ITEMS):
            if key == page_key:
                self.nav.setCurrentRow(index)
                return

    def refresh_current(self) -> None:
        page = self.pages.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()
        elif hasattr(page, "refresh_boms"):
            page.refresh_boms()
            page.load_rows()

    def refresh_all(self) -> None:
        for page in [self.page_dashboard, self.page_review, self.page_boms, self.page_materials, self.page_runs, self.page_customers, self.page_jobs, self.page_settings]:
            if hasattr(page, "refresh"):
                page.refresh()
            if hasattr(page, "refresh_boms"):
                page.refresh_boms()
                page.load_rows()

    def refresh_boms(self) -> None:
        self.page_review.refresh_boms()
        self.refresh_all()

    def load_rows(self) -> None:
        self.page_review.load_rows()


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
