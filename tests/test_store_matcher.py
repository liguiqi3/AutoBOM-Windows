from autobom_windows.cli import run
from autobom_windows.matcher import match_bom
from autobom_windows.store import LocalStore


def test_offline_store_match_and_review(tmp_path):
    store = LocalStore(tmp_path / "local.db")
    store.add_material("AB00000000290", "贴片电阻 10k 1% 0603", "RC0603FR-0710KL", "0603")
    store.add_material("AB00000010044", "贴片电容 100nF 50V 0603", "GRM188R71C104KA01", "0603")
    rows = [
        {"rowNo": 1, "refdes": "R101", "description": "贴片电阻 10k 1% 0603", "manufacturerPN": "RC0603FR-0710KL", "package": "0603", "qty": 4},
        {"rowNo": 2, "refdes": "C204", "description": "贴片电容 100nF 50V 0603", "manufacturerPN": "GRM188R71C104KA01", "package": "0603", "qty": 2},
        {"rowNo": 3, "refdes": "U9", "description": "未知芯片", "manufacturerPN": "NOPE-XYZ", "package": "QFN", "qty": 1},
    ]
    bom_id = store.save_bom("demo.xlsx", rows)
    results = match_bom(store, bom_id)
    assert [r.status for r in results] == ["matched", "matched", "unmatched"]
    assert results[0].candidate_code == "AB00000000290"
    assert results[2].candidate_code == ""
    # 复核：确认 / 驳回
    assert run(["review", "1", "confirm"], store=store) == 0
    assert store.bom_rows(bom_id)[0]["status"] == "confirmed"
    assert run(["review", "3", "reject"], store=store) == 0
    assert store.bom_rows(bom_id)[2]["status"] == "rejected"
    store.close()


def test_cli_offline_flow_without_server(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert run(["--db", db, "materials-add", "--code", "AB00000000290", "--name", "贴片电阻 10k 1% 0603", "--mpn", "RC0603FR-0710KL", "--package", "0603"]) == 0
    bom = tmp_path / "bom.csv"
    bom.write_text("位号,描述,制造商PN,封装,数量\nR101,贴片电阻 10k 1% 0603,RC0603FR-0710KL,0603,4\n", encoding="utf-8")
    assert run(["--db", db, "bom-import", str(bom)]) == 0
    out = capsys.readouterr().out
    assert "1 行" in out
    assert run(["--db", db, "match", "1"]) == 0
    assert "已匹配 1" in capsys.readouterr().out
    export = tmp_path / "out.csv"
    assert run(["--db", db, "export", "1", str(export)]) == 0
    assert "AB00000000290" in export.read_text(encoding="utf-8-sig")
