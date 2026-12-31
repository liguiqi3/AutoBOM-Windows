"""页面共用的小部件与辅助函数。"""
from __future__ import annotations

from PySide6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView


def make_table(headers: list[str]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    return table


def fill_table(table: QTableWidget, rows: list[list[object]]) -> None:
    table.setRowCount(len(rows))
    for index, values in enumerate(rows):
        for col, value in enumerate(values):
            text = "" if value is None else str(value)
            table.setItem(index, col, QTableWidgetItem(text))


def selected_row_id(table: QTableWidget, id_column: int = 0) -> int | None:
    row = table.currentRow()
    if row < 0:
        return None
    item = table.item(row, id_column)
    if item is None:
        return None
    try:
        return int(item.text())
    except ValueError:
        return None
