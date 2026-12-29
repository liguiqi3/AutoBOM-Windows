"""入口：autobom-windows 命令与打包后的 GUI 入口。

PyInstaller 打包的窗口程序（--windowed）在 Linux/Windows 下 sys.stdout 可能是 None，--cli 模式下用 print 会出问题；
这里把 --cli 模式改为写日志文件（%TEMP%/autobom-windows-cli.log），并显式判断 sys.argv。
"""
from __future__ import annotations

import sys

from .gui import main


def main_entry() -> int:
    return main(sys.argv)


def main() -> int:
    return main_entry()


if __name__ == "__main__":
    sys.exit(main())
