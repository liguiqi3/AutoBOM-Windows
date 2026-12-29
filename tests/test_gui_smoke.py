"""PySide6 界面冒烟：离屏（offscreen）平台下打开主窗口、显示本地 BOM 表。没有 PySide6 时跳过。"""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")


def test_main_window_offscreen(tmp_path):
    from PySide6.QtWidgets import QApplication

    from autobom_windows.gui import MainWindow
    from autobom_windows.store import LocalStore

    store = LocalStore(tmp_path / "gui.db")
    store.add_material("AB1", "电阻", "PN-1", "0603")
    bom_id = store.save_bom("demo.xlsx", [{"rowNo": 1, "refdes": "R101", "description": "电阻", "manufacturerPN": "PN-1", "package": "0603", "qty": 1}])
    app = QApplication.instance() or QApplication([])
    window = MainWindow(store)
    window.refresh_boms()
    window.load_rows()
    assert window.bom_list.count() == 1
    assert window.table.rowCount() == 1
    assert window.table.item(0, 1).text() == "R101"
    window.close()
    store.close()
    del app


def test_app_cli_entry_strips_cli_flag(tmp_path):
    from autobom_windows.app import main

    db = str(tmp_path / "cli.db")
    assert main(["AutoBOM-Windows.exe", "--cli", "--db", db, "materials-add", "--code", "M-1", "--name", "Resistor", "--mpn", "PN-1", "--package", "0603"]) == 0
    with pytest.raises(SystemExit) as excinfo:
        main(["AutoBOM-Windows.exe", "--version"])
    assert excinfo.value.code == 0
