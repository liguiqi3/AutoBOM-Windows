#!/usr/bin/env python3
"""构建 Windows 客户端的两种分发产物（在 Windows 上运行；Linux 上只做参数校验与清单生成）。

  1. portable zip   dist/AutoBOM-Windows-portable-<version>.zip   解压即用（非管理员可运行）
  2. Setup.exe      dist/AutoBOM-Windows-Setup-<version>.exe       Inno Setup 向导安装（内置下载授权密钥）

免安装包用 PyInstaller --onedir 打成一个目录，再压成 zip；Setup.exe 用 Inno Setup（ISCC）编译
packaging/windows/autobom-windows.iss，把免安装目录与内置授权密钥文件带进安装包。
授权密钥只从环境变量 AUTOBOM_INSTALL_KEY 读（默认值见 packaging/windows/INSTALL_KEY.default），
发布时由 CI 来自仓库 Secrets，不写死在源码里。
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from autobom_windows.version import __version__  # noqa: E402

DEFAULT_KEY = (ROOT / "packaging" / "windows" / "INSTALL_KEY.default").read_text(encoding="utf-8").strip()


def build_portable(out_dir: Path, version: str) -> Path:
    if os.name != "nt":
        raise SystemExit("免安装包需要用 PyInstaller 在 Windows 上构建（CI 的 windows-latest 作业）")
    target = out_dir / "AutoBOM-Windows"
    # PySide6 6.8+ 的 Qt6Core 依赖 icuuc.dll / icudt.dll 等 ICU 运行库（在 PySide6 安装目录里），
    # PyInstaller 的钩子没有带齐：显式把 PySide6 目录下的 icu*.dll 加进打包目录，否则运行时导入 QtCore 报
    # 「DLL load failed while importing QtCore」
    extra_args: list[str] = []
    try:
        import PySide6 as _pyside

        pyside_dir = Path(_pyside.__file__).resolve().parent
        for icu in sorted(pyside_dir.glob("icu*.dll")):
            extra_args += ["--add-binary", f"{icu};PySide6"]
    except Exception:
        pass
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", "AutoBOM-Windows",
            "--distpath", str(out_dir), "--workpath", str(out_dir / "build"), "--specpath", str(out_dir),
            "--paths", str(ROOT),
            "--collect-submodules", "PySide6",
            "--hidden-import", "PySide6.QtWidgets",
            "--hidden-import", "PySide6.QtCore",
            "--hidden-import", "PySide6.QtGui",
            "--exclude-module", "PySide6.QtQml",
            "--exclude-module", "PySide6.QtQuick",
            "--exclude-module", "PySide6.Qt3DCore",
            "--exclude-module", "PySide6.QtMultimedia",
            "--exclude-module", "PySide6.QtWebEngineCore",
            *extra_args,
            str(ROOT / "autobom_windows" / "app.py"),
        ],
        check=True,
    )
    if not target.exists():
        raise SystemExit(f"PyInstaller 没有产出 {target}")
    key_file = target / "install.key"
    key_file.write_text(os.environ.get("AUTOBOM_INSTALL_KEY", DEFAULT_KEY), encoding="utf-8")
    zip_path = out_dir / f"AutoBOM-Windows-portable-{version}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(target.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(out_dir))
    return zip_path


def build_setup(out_dir: Path, version: str) -> Path:
    if os.name != "nt":
        raise SystemExit("Setup.exe 需要 Inno Setup（ISCC）在 Windows 上编译（CI 的 windows-latest 作业）")
    iss = ROOT / "packaging" / "windows" / "autobom-windows.iss"
    subprocess.run(
        ["iscc", f"/DMyAppVersion={version}", f"/DInstallKey={os.environ.get('AUTOBOM_INSTALL_KEY', DEFAULT_KEY)}", str(iss)],
        check=True,
    )
    exe = out_dir / f"AutoBOM-Windows-Setup-{version}.exe"
    if not exe.exists():
        raise SystemExit(f"Inno Setup 没有产出 {exe}")
    return exe


def write_manifest(out_dir: Path, version: str, artifacts: list[Path]) -> Path:
    manifest = out_dir / "latest.json"
    import hashlib
    import json

    rows = []
    for path in artifacts:
        rows.append({"name": path.name, "size": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest.write_text(json.dumps({"version": version, "channel": "windows", "downloadDir": "windows", "files": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="构建 AutoBOM Windows 客户端分发产物")
    parser.add_argument("--out", default=str(ROOT / "dist"))
    parser.add_argument("--version", default=__version__)
    parser.add_argument("--only", choices=["portable", "setup", "manifest"], default=None)
    parser.add_argument("--dry-run", action="store_true", help="只打印将要产出的文件（不构建）")
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    expected = [out_dir / f"AutoBOM-Windows-portable-{args.version}.zip", out_dir / f"AutoBOM-Windows-Setup-{args.version}.exe"]
    if args.dry_run:
        print("plan:", *[p.name for p in expected], f"latest.json (version {args.version})", sep="\n  ")
        return 0
    built: list[Path] = []
    if args.only in (None, "portable"):
        built.append(build_portable(out_dir, args.version))
    if args.only in (None, "setup"):
        built.append(build_setup(out_dir, args.version))
    if args.only in (None, "manifest") and built:
        write_manifest(out_dir, args.version, [p for p in expected if p.exists()])
    print("built:", *[p.name for p in built])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
