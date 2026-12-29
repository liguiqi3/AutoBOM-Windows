"""BOM 表格的本地解析与归一化（离线模式核心，零第三方依赖）。"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass

# 客户表头 → 标准字段（与 Web 端导入器认的常见写法一致）
HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "refdes": ("位号", "位号/refdes", "refdes", "designator", "designators", "reference", "references", "part reference"),
    "description": ("描述", "物料描述", "名称", "description", "comment", "value", "物料名称"),
    "manufacturer_pn": ("制造商pn", "制造商料号", "mfr pn", "manufacturer pn", "manufacturer part number", "mpn", "料号", "part number", "partnumber", "pn"),
    "customer_pn": ("客户编码", "客户料号", "customer pn", "customer part number", "customer pn no", "cust pn", "客户编号"),
    "package": ("封装", "原始封装", "package", "footprint", "case"),
    "qty": ("数量", "用量", "qty", "quantity", "count"),
    "manufacturer": ("制造商", "品牌", "manufacturer", "mfr", "brand", "供应商"),
}


@dataclass
class BomRow:
    row_no: int
    refdes: str = ""
    description: str = ""
    manufacturer_pn: str = ""
    customer_pn: str = ""
    package: str = ""
    qty: float | None = None
    manufacturer: str = ""

    def to_dict(self) -> dict:
        return {
            "rowNo": self.row_no,
            "refdes": self.refdes,
            "description": self.description,
            "manufacturerPN": self.manufacturer_pn,
            "customerPN": self.customer_pn,
            "package": self.package,
            "qty": self.qty,
            "manufacturer": self.manufacturer,
        }


def _norm_header(value: str) -> str:
    return re.sub(r"[\s_\-()（）]+", " ", str(value or "").strip().lower())


def detect_header(row: list[str]) -> dict[str, int] | None:
    """认出表头行：至少能对上三列（位号 / 描述 / 料号之一加数量或封装），返回 标准字段 → 列号。"""
    normalized = [_norm_header(cell) for cell in row]
    mapping: dict[str, int] = {}
    for field, aliases in HEADER_ALIASES.items():
        for index, cell in enumerate(normalized):
            if index in mapping.values() or not cell:
                continue
            if cell in aliases or any(alias in cell for alias in aliases if len(alias) > 2):
                mapping[field] = index
                break
    identifiable = {"refdes", "description", "manufacturer_pn", "customer_pn"} & set(mapping)
    return mapping if len(mapping) >= 3 and identifiable else None


def _parse_qty(text: str) -> float | None:
    value = str(text or "").strip().replace(",", "")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def parse_rows(grid: list[list[str]]) -> list[BomRow]:
    """把二维表格解析成 BOM 行（跳过空行与表头以下的合计 / 备注行）。"""
    rows: list[BomRow] = []
    header: dict[str, int] | None = None
    for line in grid:
        cells = [str(cell or "").strip() for cell in line]
        if not any(cells):
            continue
        if header is None:
            header = detect_header(cells)
            continue

        def cell_of(field: str) -> str:
            index = header.get(field)
            return cells[index] if index is not None and index < len(cells) else ""

        refdes = cell_of("refdes")
        description = cell_of("description")
        manufacturer_pn = cell_of("manufacturer_pn")
        customer_pn = cell_of("customer_pn")
        if not any((refdes, description, manufacturer_pn, customer_pn)):
            continue
        if refdes and re.fullmatch(r"(合计|总计|total|subtotal|小计)", refdes, re.I):
            continue
        rows.append(
            BomRow(
                row_no=len(rows) + 1,
                refdes=refdes,
                description=description,
                manufacturer_pn=manufacturer_pn,
                customer_pn=customer_pn,
                package=cell_of("package"),
                qty=_parse_qty(cell_of("qty")),
                manufacturer=cell_of("manufacturer"),
            )
        )
    if header is None and grid:
        raise ValueError("没有找到可识别的表头行（需要位号 / 描述 / 料号 / 数量或封装等列）")
    return rows


def parse_xlsx_bytes(data: bytes) -> list[BomRow]:
    """读 .xlsx 的第一个工作表（zip + 共享字符串 + 内联字符串，标准库实现）。"""
    import zipfile
    from xml.etree import ElementTree as ET

    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in item.iter("{%s}t" % ns["m"])))
        sheets = sorted(name for name in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name))
        if not sheets:
            raise ValueError("工作簿里没有工作表")
        root = ET.fromstring(archive.read(sheets[0]))
        grid: list[list[str]] = []
        for row in root.findall(".//m:sheetData/m:row", ns):
            cells: list[str] = []
            for cell in row.findall("m:c", ns):
                kind = cell.get("t")
                if kind == "s":
                    value = cell.findtext("m:v", default="", namespaces=ns)
                    cells.append(shared[int(value)] if value.isdigit() and int(value) < len(shared) else "")
                elif kind == "inlineStr":
                    cells.append("".join(t.text or "" for t in cell.iter("{%s}t" % ns["m"])))
                else:
                    cells.append(cell.findtext("m:v", default="", namespaces=ns))
            grid.append(cells)
    return parse_rows(grid)


def parse_csv_bytes(data: bytes) -> list[BomRow]:
    text = data.decode("utf-8-sig", errors="replace")
    grid = [row for row in csv.reader(io.StringIO(text))]
    return parse_rows(grid)


def parse_workbook(path: str) -> list[BomRow]:
    with open(path, "rb") as handle:
        data = handle.read()
    if path.lower().endswith((".xlsx", ".xlsm")):
        return parse_xlsx_bytes(data)
    if path.lower().endswith(".csv"):
        return parse_csv_bytes(data)
    raise ValueError("只支持 .xlsx / .csv")


def export_csv_bytes(rows: list[dict]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["行号", "位号", "描述", "制造商PN", "客户PN", "封装", "数量", "候选物料", "得分", "状态"])
    for row in rows:
        writer.writerow([
            row.get("rowNo", ""), row.get("refdes", ""), row.get("description", ""), row.get("manufacturerPN", ""),
            row.get("customerPN", ""), row.get("package", ""), row.get("qty", ""), row.get("candidate", ""),
            row.get("score", ""), row.get("status", ""),
        ])
    return out.getvalue().encode("utf-8-sig")
