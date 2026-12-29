; AutoBOM Windows 客户端：Setup.exe 向导安装（Inno Setup 6）。
;
; 行业主流的做法（Inno Setup 的「在线安装包 / small installer」）：
;   1. 安装包很小（只有引导脚本，不内嵌整个应用）；
;   2. 安装时从官网静态目录（https://autobom.cn/assets/autobom/windows/）读取 latest.json，按版本取对应的
;      AutoBOM-Windows-portable-<版本>.zip，用 Windows 自带的 PowerShell 下载并校验 SHA-256；
;   3. 解压到安装目录（不需要管理员权限：装到当前用户目录），写快捷方式与卸载程序；
;   4. 下载失败时给出可读原因与手动下载地址。
; 也支持离线安装：如果同目录下有 AutoBOM-Windows-<版本>.zip（随包分发），直接用本地包，不联网。
; 编译：iscc /DMyAppVersion=2.37.0 autobom-windows.iss

#define MyAppName "AutoBOM Windows"
#ifndef MyAppVersion
  #define MyAppVersion "2.37.0"
#endif
#define DownloadBase "https://autobom.cn/assets/autobom/windows"

[Setup]
AppId={{8E4C2B55-3C73-4B07-9A6C-A1B0B0F7A001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=AutoBOM
AppPublisherURL=https://autobom.cn
DefaultDirName={localappdata}\AutoBOM-Windows
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=AutoBOM-Windows-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#MyAppName}
DisableProgramGroupPage=yes

[Files]
; 安装引导脚本：用 Windows 自带的 PowerShell 从官网静态目录下载并解压客户端
Source: "download-client.ps1"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\AutoBOM-Windows.exe"; WorkingDir: "{app}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\AutoBOM-Windows.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\AutoBOM-Windows.exe"; Description: "启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Params: String;
begin
  if CurStep = ssPostInstall then
  begin
    Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{tmp}\download-client.ps1') + '" '
      + '-Version "{#MyAppVersion}" -TargetDir "' + ExpandConstant('{app}') + '" -BaseUrl "{#DownloadBase}"';
    if not Exec('powershell.exe', Params, ExpandConstant('{tmp}'), SW_SHOW, ewWaitUntilTerminated, ResultCode) or (ResultCode <> 0) then
    begin
      MsgBox('客户端下载没有完成（退出码 ' + IntToStr(ResultCode) + '）。' + #13#10 +
        '请检查网络后重试，或手动下载：{#DownloadBase}/AutoBOM-Windows-portable-{#MyAppVersion}.zip 并解压到 ' + ExpandConstant('{app}'),
        mbError, MB_OK);
    end;
  end;
end;
