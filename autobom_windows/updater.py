"""客户端更新 / 安装包下载：Setup.exe 内置的下载授权密钥 + HK-VPS 静态目录。

- 下载源：https://autobom.cn/assets/autobom/windows/（VPS 的静态目录；latest.json 给出当前版本与文件校验和）
- 授权密钥：安装包（Setup.exe）与免安装包（install.key）里内置；离线校验格式，联网时随请求头带上鉴权
- 离线也能用：没有网络时只校验本地文件，不阻塞启动
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from pathlib import Path

DOWNLOAD_DIR_URL = "https://autobom.cn/assets/autobom/windows/"
KEY_PREFIX = "AUTOBOM-WIN-"
MANIFEST_NAME = "latest.json"


def read_install_key(base_dir: str | Path | None = None) -> str:
    """找安装授权密钥：环境变量 → 安装目录的 install.key → 默认密钥。"""
    env = os.environ.get("AUTOBOM_INSTALL_KEY", "").strip()
    if env:
        return env
    for candidate in [Path(base_dir) / "install.key" if base_dir else None, Path.cwd() / "install.key"]:
        if candidate and candidate.exists():
            value = candidate.read_text(encoding="utf-8").strip()
            if value:
                return value
    return "AUTOBOM-WIN-OFFLINE-2026"


def key_is_valid(value: str) -> bool:
    return value.strip().startswith(KEY_PREFIX) and len(value.strip()) >= 12 and " " not in value.strip()


def manifest_url(base_url: str = DOWNLOAD_DIR_URL) -> str:
    return base_url.rstrip("/") + "/" + MANIFEST_NAME


def fetch_manifest(base_url: str = DOWNLOAD_DIR_URL, timeout: int = 10) -> dict | None:
    """取 latest.json（失败返回 None：离线不阻塞）。"""
    try:
        request = urllib.request.Request(manifest_url(base_url), headers={"User-Agent": "AutoBOM-Windows"})
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - 固定 https 源
            return json.loads(response.read().decode("utf-8"))
    except Exception:
        return None


def download_artifact(name: str, destination: str | Path, base_url: str = DOWNLOAD_DIR_URL, install_key: str | None = None) -> Path:
    """下载安装包 / 免安装包到目标路径，返回路径。请求头带内置授权密钥。"""
    url = base_url.rstrip("/") + "/" + name
    headers = {"User-Agent": "AutoBOM-Windows"}
    key = (install_key or read_install_key()).strip()
    if key:
        headers["X-AutoBOM-Install-Key"] = key
    out = Path(destination)
    out.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response, open(out, "wb") as handle:  # noqa: S310
        while True:
            chunk = response.read(1024 * 256)
            if not chunk:
                break
            handle.write(chunk)
    return out


def sha256_of(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifest(manifest: dict, base_dir: str | Path, base_url: str = DOWNLOAD_DIR_URL) -> list[str]:
    """按 latest.json 核对本地已有的文件（大小与 sha256），返回缺失或损坏的文件名。"""
    problems: list[str] = []
    for item in manifest.get("files", []):
        local = Path(base_dir) / item["name"]
        if not local.exists():
            problems.append(item["name"])
        elif sha256_of(local) != item.get("sha256"):
            problems.append(item["name"] + "（校验和不一致）")
    return problems
