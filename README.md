# AutoBOM Windows 桌面客户端

PySide6 / Qt（官方 LGPL 绑定，**不使用 PyQt**）实现的 AutoBOM Windows 桌面客户端：**离线本地工作区**，不需要连服务器即可导入 BOM、匹配本地物料库、复核与导出；与 [AutoBOM Web](https://github.com/liguiqi3/AutoBOM) 同步功能、**版本号一致**（与 Web 同号，当前 `v2.37.0`）。

## 功能（v2.41 工作台）

- **离线本地模式**：内置 SQLite 本地工作区（`~/.autobom/autobom-local.db`），不需要服务器。
- **多页面工作台**（左侧导航）：总览（工作区数字与最近 BOM）、复核工作台（BOM 列表 + 逐行表：离线匹配、确认 / 驳回、手工改绑候选、导出 CSV）、BOM 导入（可多选文件、归属项目）、物料库（多个本地物料库、搜索、新增 / 删除物料）、匹配运行（每次匹配的运行记录）、客户与项目、导入任务（本地解析记录）、设置与关于（版本、数据库位置、复核历史）。
- **对齐 Web 端的离线子集**：物料库是 Web 端「我的物料库」的离线版；复核工作台对应 Web 的复核台；匹配运行记录对应 Web 的匹配运行；导入任务对应 Web 的上传记录。仍在 Web 端线上能力（账号与登录、规则中心与版本发布、项目解析配置、报价、焊接、开放 API）不在本版离线客户端里。
- **命令行与图形界面共用核心**：没有显示环境或加 `--cli` 时走命令行；Windows 桌面下打开 PySide6 主窗口。
- **两种分发形式**：
  1. **解压免安装**：`AutoBOM-Windows-portable-<版本>.zip`，非管理员权限可直接解压运行（`AutoBOM-Windows.exe`）；
  2. **Setup.exe 向导安装**：`AutoBOM-Windows-Setup-<版本>.exe`（Inno Setup），安装包内置下载授权密钥（`AUTOBOM_INSTALL_KEY`），从官网的静态目录 `https://autobom.cn/assets/autobom/windows/` 取包直装，不要求管理员权限。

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

- 客户端版本号完全跟随 Web 仓库（`liguiqi3/AutoBOM`）：Web 发布 `vX.Y.Z` 后，GitHub Actions 的 `sync-web-release` 作业（`repository_dispatch` 事件 `web-release`，或 `workflow_dispatch` 指定 `version`）把版本号写进 `pyproject.toml` / `autobom_windows/version.py` / `package.json`，提交 `chore(release): vX.Y.Z [skip ci]`、打同名 tag、建 Release 并上传免安装 ZIP、在线 Setup.exe 与 `latest.json`。
- Windows 产物在 GitHub Actions `windows-latest` 上构建（`scripts/build_windows_bundle.py`）；本机（Linux 开发机）只做离线核心测试与脚本校验。
- 与 AutoBOM Web 的 Release 互相链接（`https://github.com/liguiqi3/AutoBOM/releases/tag/v<版本号>`）；官网「发版计划」页 `/devplan` 的 Windows 条目链接本仓库与下载目录 `https://autobom.cn/assets/autobom/windows/`。
