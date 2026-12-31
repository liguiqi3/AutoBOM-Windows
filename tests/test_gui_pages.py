"""离屏冒烟：多页面工作台的导航、物料库新增与客户项目页面（没有 PySide6 时跳过）。"""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")


def test_workbench_pages_navigation(tmp_path):
    from PySide6.QtWidgets import QApplication

    from autobom_windows.gui import MainWindow, NAV_ITEMS
    from autobom_windows.store import LocalStore

    store = LocalStore(tmp_path / "pages.db")
    store.add_material("AB-1", "电阻", "PN-1", "0603")
    app = QApplication.instance() or QApplication([])
    window = MainWindow(store)
    window.refresh_all()
    assert window.nav.count() == len(NAV_ITEMS) == 8
    assert window.pages.count() == 8
    # 逐页切换不报错
    for index in range(window.nav.count()):
        window.nav.setCurrentRow(index)
        assert window.pages.currentIndex() == index
    # 物料库页：新增一条物料与一个物料库
    window.navigate("materials")
    window.page_materials.code.setText("AB-2")
    window.page_materials.name.setText("电容")
    window.page_materials.add_material()
    assert store.count_materials() == 2
    window.page_materials.new_library.setText("项目库")
    window.page_materials.create_library()
    assert "项目库" in store.library_names()
    # 客户与项目页：新增客户和项目
    window.navigate("customers")
    window.page_customers.customer_name.setText("示例客户")
    window.page_customers.add_customer()
    window.page_customers.refresh()
    window.page_customers.project_name.setText("示例项目")
    window.page_customers.add_project()
    window.page_customers.refresh()
    assert len(store.customers()) == 1 and len(store.projects()) == 1
    # BOM 导入页：导入一份临时 CSV 并归属项目
    window.navigate("boms")
    bom = tmp_path / "demo.csv"
    bom.write_text("位号,描述,制造商PN,封装,数量\nR1,电阻,PN-1,0603,1\n", encoding="utf-8")
    window.page_boms.refresh()
    assert window.page_boms.import_files([str(bom)]) == 1
    assert len(store.boms()) == 1
    window.close()
    store.close()
    del app
