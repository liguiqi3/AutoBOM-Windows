; AutoBOM Windows 客户端：Setup.exe 向导安装（Inno Setup 6）。
; 安装包内置下载授权密钥（InstallKey），从 HK-VPS 静态目录 /assets/autobom/windows/ 拉取客户端安装包直装。
; 编译：iscc /DMyAppVersion=2.37.0 /DInstallKey=<授权密钥> autobom-windows.iss

#define MyAppName "AutoBOM Windows"
#ifndef MyAppVersion
  #define MyAppVersion "2.37.0"
#endif
#ifndef InstallKey
  #define InstallKey "AUTOBOM-WIN-OFFLINE-2026"
#endif

[Setup]
AppId={{8E4C2B55-3C73-4B07-9A6C-A1B0B0F7A001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=AutoBOM
DefaultDirName={autopf}\AutoBOM-Windows
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\..\dist
OutputBaseFilename=AutoBOM-Windows-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; 内置的下载授权密钥：安装时写入安装目录，离线也可校验；不要求管理员权限（公司职员可直接安装）
UninstallDisplayName={#MyAppName}

[Files]
Source: "..\..\dist\AutoBOM-Windows\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\AutoBOM-Windows.exe"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\AutoBOM-Windows.exe"; Description: "启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  // 安装授权密钥已由打包脚本写入免安装目录的 install.key，随安装复制到安装目录（离线模式启动时校验）
  Result := True;
end;
