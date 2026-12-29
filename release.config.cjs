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
        prepareCmd:
          "node scripts/sync-version.cjs ${nextRelease.version} && python -m pytest -q && python scripts/install_key_check.py",
      },
    ],
    ['@semantic-release/git', { assets: ['CHANGELOG.md', 'pyproject.toml', 'autobom_windows/version.py'] }],
    [
      '@semantic-release/github',
      {
        assets: [{ path: 'dist/AutoBOM-Windows-portable-*.zip' }, { path: 'dist/AutoBOM-Windows-Setup-*.exe' }],
      },
    ],
  ],
};
