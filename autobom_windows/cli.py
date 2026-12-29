"""离线本地命令行（与 GUI 共用核心）：不需要服务器即可导入物料、导入 BOM、匹配、复核与导出。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .matcher import match_bom
from .parser import export_csv_bytes, parse_workbook
from .store import LocalStore
from .version import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autobom-windows", description="AutoBOM Windows 客户端（离线本地模式）")
    parser.add_argument("--db", default=str(Path.home() / ".autobom" / "autobom-local.db"), help="本地工作区数据库路径")
    parser.add_argument("--version", action="version", version=f"AutoBOM Windows {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("materials-list", help="列出本地物料库")
    add = sub.add_parser("materials-add", help="往本地物料库添加一只物料")
    add.add_argument("--code", required=True)
    add.add_argument("--name", default="")
    add.add_argument("--mpn", default="")
    add.add_argument("--package", default="")
    imp = sub.add_parser("materials-import", help="从 JSON 导入本地物料库")
    imp.add_argument("file")

    bom = sub.add_parser("bom-import", help="导入一份 BOM（.xlsx / .csv）到本地工作区")
    bom.add_argument("file")

    sub.add_parser("boms", help="列出本地 BOM")

    match = sub.add_parser("match", help="对一份本地 BOM 运行离线匹配")
    match.add_argument("bom_id", type=int)

    review = sub.add_parser("review", help="复核一行：确认或驳回")
    review.add_argument("row_id", type=int)
    review.add_argument("action", choices=["confirm", "reject"])

    export = sub.add_parser("export", help="导出本地 BOM 结果为 CSV")
    export.add_argument("bom_id", type=int)
    export.add_argument("output")
    return parser


def run(argv: list[str] | None = None, store: LocalStore | None = None) -> int:
    args = build_parser().parse_args(argv)
    local = store or LocalStore(args.db)
    try:
        if args.command == "materials-list":
            for row in local.materials():
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "materials-add":
            local.add_material(args.code, args.name, args.mpn, args.package)
            print(f"已添加物料 {args.code}")
            return 0
        if args.command == "materials-import":
            count = local.import_materials_json(Path(args.file).read_text(encoding="utf-8"))
            print(f"已导入 {count} 只物料，本地物料库共 {local.count_materials()} 只")
            return 0
        if args.command == "bom-import":
            rows = parse_workbook(args.file)
            bom_id = local.save_bom(Path(args.file).name, [row.to_dict() for row in rows])
            print(f"已导入 BOM #{bom_id}：{len(rows)} 行")
            return 0
        if args.command == "boms":
            for row in local.boms():
                print(json.dumps(dict(row), ensure_ascii=False))
            return 0
        if args.command == "match":
            results = match_bom(local, args.bom_id)
            matched = sum(1 for item in results if item.status == "matched")
            review = sum(1 for item in results if item.status == "review")
            unmatched = sum(1 for item in results if item.status == "unmatched")
            print(f"匹配完成：已匹配 {matched}、待复核 {review}、未匹配 {unmatched}")
            return 0
        if args.command == "review":
            status = "confirmed" if args.action == "confirm" else "rejected"
            local.conn.execute("UPDATE rows SET status=? WHERE id=?", (status, args.row_id))
            local.conn.commit()
            print(f"第 {args.row_id} 行已{('确认' if args.action == 'confirm' else '驳回')}")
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
