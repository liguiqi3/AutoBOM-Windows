#!/usr/bin/env python3
"""校验安装授权密钥的格式（Setup.exe 内部自带；离线模式启动时校验，不联网）。"""
from __future__ import annotations

import sys
from pathlib import Path

KEY_PREFIX = "AUTOBOM-WIN-"


def check_key(value: str) -> bool:
    value = (value or "").strip()
    return value.startswith(KEY_PREFIX) and len(value) >= 12 and " " not in value


def main() -> int:
    key = sys.argv[1] if len(sys.argv) > 1 else (Path(__file__).resolve().parent.parent / "packaging" / "windows" / "INSTALL_KEY.default").read_text(encoding="utf-8").strip()
    if not check_key(key):
        print("✗ 安装授权密钥格式不对（要以 AUTOBOM-WIN- 开头、至少 12 位且不含空格）", file=sys.stderr)
        return 1
    print(f"✓ 安装授权密钥格式通过（前缀 {KEY_PREFIX}，长度 {len(key)}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
