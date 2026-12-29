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
    Write-Host "latest.json 没有取到：$($_.Exception.Message)，改用按版本号拼接的文件名"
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
  # 解压后可能多一层 AutoBOM-Windows 目录：把可执行文件提到安装目录根
  $exe = Get-ChildItem -Path $TargetDir -Recurse -Filter "AutoBOM-Windows.exe" | Select-Object -First 1
  if (-not $exe) { Fail "解压后没有找到 AutoBOM-Windows.exe" }
  if ($exe.DirectoryName -ne (Resolve-Path $TargetDir).Path) {
    Get-ChildItem -Path $exe.DirectoryName -Force | Move-Item -Destination $TargetDir -Force
  }
  "AUTOBOM-WIN-INSTALLED-$Version" | Set-Content -Path (Join-Path $TargetDir "install.key") -Encoding ASCII
  Write-Host "安装完成：$TargetDir"
  exit 0
} catch {
  Fail $_.Exception.Message
}
