// semantic-release 配置（与 AutoBOM Web 同版本号：两边都打 v<版本号> 标签）。
// 版本号完全由合并进 main 的提交信息决定（Conventional Commits：feat → 次版本，fix → 修订号，BREAKING CHANGE → 主版本）。
// 与 Web 仓库的关联：Release 正文回链公开的 AutoBOM Web 对应版本的 Release（liguiqi3/AutoBOM/releases/tag/v<版本号>）。
module.exports = {
  branches: ['main'],
  plugins: [
    ['@semantic-release/commit-analyzer', { preset: 'conventionalcommits' }],
    ['@semantic-release/release-notes-generator', { preset: 'conventionalcommits' }],
    [
      '@semantic-release/exec',
      {
        // 版本号由 Web 仓库主导：客户端发布时先取 Web 同版本（git 标签一致），并同步本仓库版本号
        prepareCmd:
          "node scripts/sync-version.cjs ${nextRelease.version} && python -m pytest -q && python scripts/install_key_check.py",
      },
    ],
    ['@semantic-release/git', { assets: ['CHANGELOG.md', 'pyproject.toml', 'autobom_windows/version.py'] }],
    [
      '@semantic-release/github',
      {
        // Release 正文回链 Web 仓库同版本 Release；构建产物（免安装 ZIP + 在线 Setup.exe）由 windows-build 作业构建后上传
        assets: [{ path: 'dist/AutoBOM-Windows-portable-*.zip' }, { path: 'dist/AutoBOM-Windows-Setup-*.exe' }, { path: 'dist/latest.json' }],
      },
    ],
  ],
};
