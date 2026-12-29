"""入口：autobom-windows 命令与打包后的 GUI 入口。"""
from __future__ import annotations

import sys

from .gui import main


def main_entry() -> int:
    return main(sys.argv)


def main() -> int:
    return main_entry()


if __name__ == "__main__":
    sys.exit(main())
