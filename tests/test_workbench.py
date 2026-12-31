"""离线工作台核心（v2.41）：多物料库、客户与项目、导入任务、匹配运行、复核历史与改绑。"""
import json

from autobom_windows.cli import run
from autobom_windows.matcher import candidates_for_row, match_bom
from autobom_windows.store import LocalStore


def test_libraries_and_materials_are_isolated(tmp_path):
    store = LocalStore(tmp_path / "lib.db")
    store.add_material("AB-1", "电阻 10k", "RC0603FR-0710KL", "0603")
    lib2 = store.add_library("自建库")
    store.add_material("AB-1", "电阻 10k（自建）", "RC0603FR-0710KL", "0603", library_id=lib2)
    store.add_material("AB-2", "电容 100nF", "GRM188R71C104KA01", "0603", library_id=lib2)
    assert store.count_materials() == 3
    assert store.count_materials(lib2) == 2
    assert [m["name"] for m in store.materials(lib2)] == ["电阻 10k（自建）", "电容 100nF"]
    assert len(store.search_materials("电容", lib2)) == 1
    assert len(store.search_materials("电容", 1)) == 0
    store.close()


def test_customers_projects_and_bom_job_link(tmp_path):
    store = LocalStore(tmp_path / "p.db")
    customer_id = store.add_customer("示例客户", "C-001")
    project_id = store.add_project("示例项目", customer_id)
    rows = [{"rowNo": 1, "refdes": "R1", "description": "电阻", "manufacturerPN": "PN-1", "package": "0603", "qty": 1}]
    bom_id = store.save_bom("demo.xlsx", rows, project_id)
    boms = store.boms(project_id)
    assert [b["id"] for b in boms] == [bom_id]
    jobs = store.import_jobs()
    assert len(jobs) == 1 and jobs[0]["bom_id"] == bom_id and jobs[0]["status"] == "completed"
    assert store.projects(customer_id)[0]["customer_name"] == "示例客户"
    store.close()


def test_match_records_run_and_review_history(tmp_path):
    store = LocalStore(tmp_path / "run.db")
    store.add_material("AB-1", "电阻 10k", "RC0603FR-0710KL", "0603")
    store.add_material("AB-2", "电容 100nF", "GRM188R71C104KA01", "0603")
    bom_id = store.save_bom("demo.csv", [
        {"rowNo": 1, "refdes": "R1", "description": "电阻 10k", "manufacturerPN": "RC0603FR-0710KL", "package": "0603", "qty": 1},
        {"rowNo": 2, "refdes": "U1", "description": "未知", "manufacturerPN": "NOPE", "package": "QFN", "qty": 1},
    ])
    results = match_bom(store, bom_id)
    assert results[0].status == "matched"
    runs = store.matching_runs()
    assert len(runs) == 1 and runs[0]["matched"] == 1 and runs[0]["unmatched"] == 1
    row_id = int(store.bom_rows(bom_id)[0]["id"])
    store.review_row(row_id, "rebind", "AB-2", note="手工改绑")
    row = store.bom_rows(bom_id)[0]
    assert row["candidate_code"] == "AB-2" and row["status"] == "confirmed"
    logs = store.review_logs()
    assert logs[0]["action"] == "rebind" and logs[0]["note"] == "手工改绑"
    materials = [dict(m) for m in store.materials()]
    assert candidates_for_row({"manufacturerPN": "RC0603FR-0710KL", "description": "电阻 10k", "package": "0603"}, materials)[0][1] == "AB-1"
    store.close()


def test_cli_v241_commands(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert run(["--db", db, "library-add", "项目库"]) == 0
    assert run(["--db", db, "materials-add", "--library", "项目库", "--code", "AB-9", "--name", "电阻 10k", "--mpn", "PN-9", "--package", "0603"]) == 0
    assert run(["--db", db, "customers", "add", "示例客户", "--code", "C1"]) == 0
    assert run(["--db", db, "projects", "add", "示例项目", "--customer", "示例客户"]) == 0
    bom = tmp_path / "bom.csv"
    bom.write_text("位号,描述,制造商PN,封装,数量\nR1,电阻 10k,PN-9,0603,1\n", encoding="utf-8")
    assert run(["--db", db, "bom-import", str(bom), "--project", "示例项目"]) == 0
    capsys.readouterr()
    assert run(["--db", db, "match", "1", "--library", "项目库"]) == 0
    assert "已匹配 1" in capsys.readouterr().out
    assert run(["--db", db, "runs"]) == 0
    assert '"matched": 1' in capsys.readouterr().out
    assert run(["--db", db, "summary"]) == 0
    summary = json.loads(capsys.readouterr().out.strip())
    assert summary["libraries"] == 2 and summary["materials"] == 1 and summary["customers"] == 1 and summary["boms"] == 1 and summary["matchingRuns"] == 1
    assert run(["--db", db, "review", "1", "rebind", "--candidate", "AB-9", "--note", "确认"]) == 0
    assert "手工改绑" in capsys.readouterr().out
