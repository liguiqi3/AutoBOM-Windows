# AutoBOM Windows 桌面客户端

PySide6 / Qt（官方 LGPL 绑定，**不使用 PyQt**）实现的 AutoBOM Windows 桌面客户端：**离线本地工作区**，不需要连服务器即可导入 BOM、匹配本地物料库、复核与导出；与 [AutoBOM Web](https://github.com/liguiqi3/AutoBOM) 同步功能、**版本号一致**（与 Web 同号，当前 `v2.37.0`）。

## 功能（首版范围）

- **离线本地模式**：内置 SQLite 本地工作区（`~/.autobom/autobom-local.db`），本地物料库、BOM 导入解析（`.xlsx` / `.csv`）、离线匹配（制造商 PN / 客户 PN / 描述 / 封装打分）、逐行确认或驳回、导出 CSV。
- **命令行与图形界面共用核心**：没有显示环境或加 `--cli` 时走命令行；Windows 桌面下打开 PySide6 主窗口。
- **两种分发形式**：
  1. **解压免安装**：`AutoBOM-Windows-portable-<版本>.zip`，非管理员权限可直接解压运行（`AutoBOM-Windows.exe`）；
  2. **Setup.exe 向导安装**：`AutoBOM-Windows-Setup-<版本>.exe`（Inno Setup），安装包内置下载授权密钥（`AUTOBOM_INSTALL_KEY`），从 HK-VPS 的静态目录 `https://autobom.cn/assets/autobom/windows/` 取包直装，不要求管理员权限。

## 本地运行

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m autobom_windows.cli --version
python -m autobom_windows.cli materials-add --code AB00000000290 --name "贴片电阻 10k 1% 0603" --mpn RC0603FR-0710KL --package 0603
python -m autobom_windows.cli bom-import samples/demo-bom.csv
python -m autobom_windows.cli match 1
python -m autobom_windows.cli export 1 out.csv
```

## 发布

- semantic-release（`release.config.cjs`）：`feat` 升次版本、`fix` 升修订号、`BREAKING CHANGE` 升主版本；发布时同步 `pyproject.toml` 与 `autobom_windows/version.py`，上传免安装 ZIP 与 Setup.exe 到 GitHub Release。
- 与 AutoBOM Web 的关联：两边版本号一致，Release 正文回链 `https://github.com/liguiqi3/AutoBOM/releases/tag/v<版本号>`；官网「发版计划」页 `/devplan` 的 Windows 条目链接本仓库与客户端下载目录。
- Windows 产物在 GitHub Actions `windows-latest` 上构建（`scripts/build_windows_bundle.py`）；本机（Linux 开发机）只做离线核心测试与脚本校验。
