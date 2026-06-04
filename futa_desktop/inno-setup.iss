; Inno Setup script cho FUTA Voice Studio
; Build: ISCC futa_desktop\inno-setup.iss
; Yêu cầu: Inno Setup 6 — https://jrsoftware.org/isdl.php
;
; Output: dist\FUTA-Voice-Studio-Setup-0.1.0.exe (wizard installer)

#define MyAppName        "FUTA Voice Studio"
#define MyAppVersion     "0.1.0"
#define MyAppPublisher   "FUTA Land"
#define MyAppURL         "https://futaland.vn"
#define MyAppExeName     "FUTA Voice Studio.exe"
#define MyAppId          "{{C6E0F7C0-FUTA-LAND-VOICE-STUDIO-2026}}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
AppCopyright=© 2026 FUTA Land. Powered by OmniVoice (Apache-2.0).
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
AllowNoIcons=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=FUTA-Voice-Studio-Setup-{#MyAppVersion}
SetupIconFile=ui\assets\futa_voice_studio.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
WizardStyle=modern
Compression=lzma2/ultra
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763   ; Windows 10 1809+
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "vi"; MessagesFile: "compiler:Languages\Vietnamese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Tạo shortcut trên Desktop"; GroupDescription: "Tuỳ chọn:"; Flags: unchecked
Name: "quicklaunchicon"; Description: "Pin vào thanh Taskbar"; GroupDescription: "Tuỳ chọn:"; Flags: unchecked

[Files]
; Toàn bộ folder PyInstaller output
Source: "..\dist\FUTA Voice Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; LICENSE file
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Gỡ cài đặt {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Cho user tuỳ chọn chạy app ngay sau khi cài
Filename: "{app}\{#MyAppExeName}"; Description: "Mở {#MyAppName} ngay"; Flags: nowait postinstall skipifsilent

[Code]
// Check Microsoft Edge WebView2 Runtime — pywebview cần để render UI HTML
function IsWebView2Installed(): Boolean;
var
  Version: String;
begin
  Result := RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version)
         or RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version);
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if not IsWebView2Installed() then begin
    if MsgBox('FUTA Voice Studio cần Microsoft Edge WebView2 Runtime (chưa cài trên máy).'#13#10#13#10
              + 'Bấm OK để tiếp tục — installer sẽ tự tải về khi cần.'#13#10
              + 'Bấm Cancel để huỷ và cài WebView2 thủ công trước.',
              mbInformation, MB_OKCANCEL) = IDCANCEL then
      Result := False;
  end;
end;
