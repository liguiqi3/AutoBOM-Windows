// 客户端版本号完全跟随 Web 仓库（liguiqi3/AutoBOM），客户端不单独用 semantic-release 自己算版本。
// 发布由 .github/workflows/ci.yml 的 sync-web-release 作业完成：Web 发布 vX.Y.Z 后（repository_dispatch web-release 或手动 workflow_dispatch 指定 version），
// 把版本号写进 pyproject.toml / autobom_windows/version.py / package.json，提交 chore(release)、打同名 tag、建 Release 并上传 ZIP/Setup.exe。
module.exports = { branches: ['main'], plugins: [] };
