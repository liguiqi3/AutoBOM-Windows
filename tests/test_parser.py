from autobom_windows.parser import detect_header, export_csv_bytes, parse_rows, parse_workbook


def test_parse_chinese_bom():
    grid = [
        ["BOM 表", "", "", "", ""],
        ["位号", "描述", "制造商料号", "封装", "数量"],
        ["R101", "贴片电阻 10k 1% 0603", "RC0603FR-0710KL", "0603", "4"],
        ["", "", "", "", ""],
        ["合计", "", "", "", ""],
        ["C204", "贴片电容 100nF 50V", "GRM188R71C104KA01", "0603", "2"],
    ]
    rows = parse_rows(grid)
    assert len(rows) == 2
    assert rows[0].refdes == "R101" and rows[0].qty == 4 and rows[0].manufacturer_pn == "RC0603FR-0710KL"
    assert rows[1].refdes == "C204"


def test_parse_english_header_and_csv(tmp_path):
    csv_file = tmp_path / "bom.csv"
    csv_file.write_text("RefDes,Description,Manufacturer PN,Footprint,Qty\nR1,Resistor 10k,PN-1,0603,1\n", encoding="utf-8")
    rows = parse_workbook(str(csv_file))
    assert len(rows) == 1 and rows[0].refdes == "R1"


def test_reject_unknown_header():
    import pytest

    with pytest.raises(ValueError):
        parse_rows([["a", "b"], ["1", "2"]])


def test_export_csv_has_headers():
    data = export_csv_bytes([{"rowNo": 1, "refdes": "R101", "candidate": "AB1", "score": 90, "status": "matched"}])
    text = data.decode("utf-8-sig")
    assert "位号" in text and "AB1" in text and "R101" in text
    assert detect_header(["RefDes", "Description", "Part Number", "Qty"]) is not None
