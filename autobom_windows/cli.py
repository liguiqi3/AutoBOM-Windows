"""离线本地命令行（与 GUI 共用核心）：不需要服务器即可管理物料库、导入 BOM、匹配、复核、查看运行与导出。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .matcher import candidates_for_row, match_bom
from .parser import export_csv_bytes, parse_workbook
from .store import LocalStore
from .version import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autobom-windows", description="AutoBOM Windows 客户端（离线本地模式）")
    parser.add_argument("--db", default=str(Path.home() / ".autobom" / "autobom-local.db"), help="本地工作区数据库路径")
    parser.add_argument("--version", action="version", version=f"AutoBOM Windows {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("libraries", help="列出本地物料库")
    lib_add = sub.add_parser("library-add", help="新建本地物料库")
    lib_add.add_argument("name")
    lib_add.add_argument("--description", default="")

    ml = sub.add_parser("materials-list", help="列出本地物料库")
    ml.add_argument("--library", help="物料库名称（默认默认物料库）")
    ml.add_argument("--keyword", default="", help="按编码 / 名称 / 料号 / 描述模糊搜索")
    add = sub.add_parser("materials-add", help="往本地物料库添加一只物料")
    add.add_argument("--code", required=True)
    add.add_argument("--name", default="")
    add.add_argument("--mpn", default="")
    add.add_argument("--package", default="")
    add.add_argument("--category", default="")
    add.add_argument("--description", default="")
    add.add_argument("--library", help="物料库名称（默认默认物料库）")
    imp = sub.add_parser("materials-import", help="从 JSON 导入本地物料库")
    imp.add_argument("file")
    imp.add_argument("--library", help="物料库名称（默认默认物料库）")

    cust = sub.add_parser("customers", help="列出客户")
    cust.add_argument("action", nargs="?", default="list", choices=["list", "add"])
    cust.add_argument("value", nargs="?")
    cust.add_argument("--code", default="")
    cust.add_argument("--note", default="")

    proj = sub.add_parser("projects", help="列出项目")
    proj.add_argument("action", nargs="?", default="list", choices=["list", "add"])
    proj.add_argument("value", nargs="?")
    proj.add_argument("--customer", default="")
    proj.add_argument("--note", default="")

    bom = sub.add_parser("bom-import", help="导入一份 BOM（.xlsx / .csv）到本地工作区")
    bom.add_argument("file")
    bom.add_argument("--project", help="归属项目名称（可选）")

    sub.add_parser("boms", help="列出本地 BOM")
    sub.add_parser("import-jobs", help="列出导入任务")

    match = sub.add_parser("match", help="对一份本地 BOM 运行离线匹配")
    match.add_argument("bom_id", type=int)
    match.add_argument("--library", help="只从这个物料库取候选（默认全部本地物料）")

    review = sub.add_parser("review", help="复核一行：确认、驳回或手工改绑")
    review.add_argument("row_id", type=int)
    review.add_argument("action", choices=["confirm", "reject", "rebind"])
    review.add_argument("--candidate", help="手工改绑的物料编码（rebind 必填）")
    review.add_argument("--note", default="")

    sub.add_parser("runs", help="列出匹配运行")
    sub.add_parser("summary", help="本地工作区统计（BOM、行、物料、复核）")

    export = sub.add_parser("export", help="导出本地 BOM 结果为 CSV")
    export.add_argument("bom_id", type=int)
    export.add_argument("output")
    return parser


def run(argv: list[str] | None = None, store: LocalStore | None = None) -> int:
    args = build_parser().parse_args(argv)
    local = store or LocalStore(args.db)
    library_id = None
    if getattr(args, "library", None):
        library_id = local.library_by_name(args.library)
    try:
        if args.command == "libraries":
            for row in local.libraries():
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "library-add":
            print(f"已新建物料库：{args.name}（#{local.add_library(args.name, args.description)}）")
            return 0
        if args.command == "materials-list":
            for row in local.search_materials(getattr(args, "keyword", ""), library_id):
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "materials-add":
            local.add_material(args.code, args.name, args.mpn, args.package, getattr(args, "category", ""), getattr(args, "description", ""), library_id or 1)
            print(f"已添加物料 {args.code}")
            return 0
        if args.command == "materials-import":
            count = local.import_materials_json(Path(args.file).read_text(encoding="utf-8"), library_id or 1)
            print(f"已导入 {count} 只物料，本地物料库共 {local.count_materials(library_id)} 只")
            return 0
        if args.command == "customers":
            if args.action == "add":
                if not args.value:
                    raise SystemExit("customers add 需要客户名称")
                print(f"已保存客户 {args.value}（#{local.add_customer(args.value, args.code, args.note)}）")
            else:
                for row in local.customers():
                    print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "projects":
            if args.action == "add":
                if not args.value:
                    raise SystemExit("projects add 需要项目名称")
                customer_id = None
                if args.customer:
                    customer_id = local.add_customer(args.customer)
                print(f"已保存项目 {args.value}（#{local.add_project(args.value, customer_id, args.note)}）")
            else:
                for row in local.projects():
                    print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "bom-import":
            rows = parse_workbook(args.file)
            project_id = None
            if getattr(args, "project", None):
                for project in local.projects():
                    if project["name"] == args.project:
                        project_id = int(project["id"])
                        break
            bom_id = local.save_bom(Path(args.file).name, [row.to_dict() for row in rows], project_id)
            print(f"已导入 BOM #{bom_id}：{len(rows)} 行")
            return 0
        if args.command == "boms":
            for row in local.boms():
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "import-jobs":
            for row in local.import_jobs():
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "match":
            results = match_bom(local, args.bom_id, library_id)
            matched = sum(1 for item in results if item.status == "matched")
            review = sum(1 for item in results if item.status == "review")
            unmatched = sum(1 for item in results if item.status == "unmatched")
            print(f"匹配完成：已匹配 {matched}、待复核 {review}、未匹配 {unmatched}")
            return 0
        if args.command == "review":
            local.review_row(args.row_id, args.action, getattr(args, "candidate", None), getattr(args, "note", ""))
            action_text = {"confirm": "确认", "reject": "驳回", "rebind": "手工改绑"}[args.action]
            print(f"第 {args.row_id} 行已{action_text}")
            return 0
        if args.command == "runs":
            for row in local.matching_runs():
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "summary":
            items = local.import_jobs()
            boms = local.boms()
            print(json.dumps({
                "libraries": len(local.libraries()),
                "materials": local.count_materials(),
                "customers": len(local.customers()),
                "projects": len(local.projects()),
                "boms": len(boms),
                "importJobs": len(items),
                "matchingRuns": len(local.matching_runs()),
                "reviewLogs": len(local.review_logs(100000)),
            }, ensure_ascii=False))
            return 0
        if args.command == "export":
            Path(args.output).write_bytes(export_csv_bytes(local.export_bom(args.bom_id)))
            print(f"已导出到 {args.output}")
            return 0
    finally:
        if store is None:
            local.close()
    return 2


if __name__ == "__main__":
    sys.exit(run())
