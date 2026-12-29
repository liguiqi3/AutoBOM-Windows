# AutoBOM Windows 客户端安装器：从官网静态目录下载并安装（Inno Setup 的在线安装模式，行业主流做法）。
#   1. 读 {BaseUrl}/latest.json（失败则退回按 Version 猜文件名）
#   2. 下载 AutoBOM-Windows-portable-<Version>.zip 到临时目录，核对 SHA-256
#   3. 解压到 TargetDir（不需要管理员权限）
#   4. 写 install.key（安装标记，离线模式校验用）
param(
  [Parameter(Mandatory=$true)][string]$Version,
  [Parameter(Mandatory=$true)][string]$TargetDir,
  [Parameter(Mandatory=$true)][string]$BaseUrl
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
function Fail([string]$msg) { Write-Host "download-client: $msg" -ForegroundColor Red; exit 1 }

try {
  $manifest = $null
  try {
    $manifest = Invoke-RestMethod -Uri "$BaseUrl/latest.json" -UseBasicParsing -TimeoutSec 30
  } catch {
    Write-Host ("latest.json 没有取到：" + $_.Exception.Message); Write-Host "改用按版本号拼接的文件名"
  }
  $portable = "AutoBOM-Windows-portable-$Version.zip"
  $expectedHash = $null
  if ($manifest -and $manifest.files) {
    $entry = $manifest.files | Where-Object { $_.name -like '*portable-*.zip' } | Select-Object -First 1
    if ($entry) {
      if ($manifest.version -ne $Version) { Write-Host "官网最新版本是 $($manifest.version)（安装器要求 $Version），按安装器版本取同名文件" }
      $portable = $entry.name
      $expectedHash = $entry.sha256
    }
  }
  $tmp = Join-Path $env:TEMP ("autobom-win-" + [Guid]::NewGuid().ToString("N") + ".zip")
  $url = "$BaseUrl/$portable"
  Write-Host "下载 $url"
  Invoke-WebRequest -Uri $url -UseBasicParsing -OutFile $tmp -TimeoutSec 300
  if ($expectedHash) {
    $actual = (Get-FileHash -Algorithm SHA256 -Path $tmp).Hash.ToLower()
    if ($actual -ne $expectedHash.ToLower()) { Fail "SHA-256 校验不一致：期望 $expectedHash，实际 $actual" }
  }
  if (Test-Path $TargetDir) { Remove-Item -Recurse -Force $TargetDir }
  New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
  Expand-Archive -Path $tmp -DestinationPath $TargetDir -Force
  Remove-Item -Force $tmp -ErrorAction SilentlyContinue
  # 解压后可能多一层 AutoBOM-Windows 目录（便携包目录结构如此）：把里面的内容复制到安装目录根，
  # 再删掉内层目录。不用「目录移动/重命名」是因为解压出来的目录在这台机器上移动会报拒绝访问（权限继承问题）
  $exe = Get-ChildItem -Path $TargetDir -Recurse -Filter "AutoBOM-Windows.exe" | Select-Object -First 1
  if (-not $exe) { Fail "解压后没有找到 AutoBOM-Windows.exe" }
  $inner = $exe.Directory
  $rootPath = (Resolve-Path $TargetDir).Path
  if ($inner.FullName -ne $rootPath) {
    $nestedRoot = $rootPath.TrimEnd('\') + '\'
    Get-ChildItem -Path $inner.FullName -Force | ForEach-Object {
      $dest = Join-Path $rootPath $_.Name
      if ($nestedRoot.StartsWith($dest + '\')) { return }
      Copy-Item -LiteralPath $_.FullName -Destination $dest -Recurse -Force
    }
    Remove-Item -Recurse -Force $inner.FullName -ErrorAction SilentlyContinue
  }
  "AUTOBOM-WIN-INSTALLED-$Version" | Set-Content -Path (Join-Path $TargetDir "install.key") -Encoding ASCII
  Write-Host "安装完成：$TargetDir"
  exit 0
} catch {
  Fail $_.Exception.Message
}
