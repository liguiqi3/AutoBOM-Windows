"""PyInstaller 打包入口（作为脚本运行，不能用相对导入）。

打包后的 exe 是 --windowed（无控制台）：先处理 --cli / --version 这类命令行参数，
这类情况不导入 PySide6（打包目录里也带齐了 Qt 库，但无控制台时不必加载）；其余情况才打开窗口。
"""
from __future__ import annotations

import sys


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    try:
        import os

        with open(os.path.join(os.environ.get("TEMP", "."), "autobom-windows-start.log"), "a", encoding="utf-8") as handle:
            handle.write(f"start argv={args!r} frozen={getattr(sys, 'frozen', False)}\n")
    except OSError:
        pass
    if "--cli" in args or "--version" in args or "-h" in args or "--help" in args:
        from autobom_windows.cli import run

        rest = [item for item in args[1:] if item != "--cli"]
        return run(rest)
    try:
        from autobom_windows.gui import main as gui_main
    except Exception:  # 没有 PySide6：退回命令行；没有子命令时静默退出
        if len(args) <= 1:
            return 1
        from autobom_windows.cli import run

        return run(args[1:])
    try:
        return gui_main(args)
    except Exception:  # 窗口起不来（导入或初始化失败）：写日志后退出，不弹命令行用法
        import os, traceback

        log_path = os.path.join(os.environ.get("TEMP", "."), "autobom-windows-gui.log")
        try:
            with open(log_path, "w", encoding="utf-8") as handle:
                handle.write(traceback.format_exc())
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
