"""PyInstaller 打包入口（作为脚本运行，不能用相对导入）。"""
from __future__ import annotations

import sys

from autobom_windows.gui import main


if __name__ == "__main__":
    sys.exit(main(sys.argv))
