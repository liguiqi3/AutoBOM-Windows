#!/usr/bin/env node
// 把 semantic-release 算出的版本号写进 pyproject.toml 与 autobom_windows/version.py（Web 仓库同号）
const fs = require('node:fs')
const path = require('node:path')
const version = process.argv[2]
if (!/^\d+\.\d+\.\d+$/.test(version || '')) {
  console.error('用法：sync-version.cjs <version>')
  process.exit(2)
}
const root = path.resolve(__dirname, '..')
const pyproject = path.join(root, 'pyproject.toml')
fs.writeFileSync(pyproject, fs.readFileSync(pyproject, 'utf8').replace(/^version = ".*"$/m, `version = "${version}"`))
const pkg = path.join(root, 'package.json')
const pkgJson = JSON.parse(fs.readFileSync(pkg, 'utf8'))
pkgJson.version = version
fs.writeFileSync(pkg, JSON.stringify(pkgJson, null, 2) + '\n')
const versionPy = path.join(root, 'autobom_windows', 'version.py')
fs.writeFileSync(versionPy, `"""客户端版本号：与 AutoBOM Web 同版本的单一来源（发布时由 semantic-release 写入）。"""\n\n__version__ = "${version}"\n`)
console.log('版本号已同步到', version)
