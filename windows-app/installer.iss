; ═══════════════════════════════════════════════════════════
;  IAA Server Manager — Inno Setup Installer Script
;  Creates a professional Windows installer (.exe)
;
;  Developed By - Mr. Suhas Devmane, COMSC, Cardiff University, UK
; ═══════════════════════════════════════════════════════════

#define MyAppName "IAA Server Manager"
#define MyAppVersion "3.1.0"
#define MyAppPublisher "Mr. Suhas Devmane, COMSC, Cardiff University, UK"
#define MyAppURL "https://talk2futurebuildings.systems"
#define MyAppExeName "IAA Server Manager.exe"
#define MyAppIcon "IAA.ico"

; Paths relative to this .iss file
#define SourceBase "."
#define PyInstallerOut "dist\IAA-Server-Manager"
#define PostInstallOut "dist\post_install"
#define ServerSide "..\Server Side"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=output
OutputBaseFilename=IAA-v{#MyAppVersion}
SetupIconFile={#MyAppIcon}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
DisableDirPage=no
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startupicon"; Description: "Start automatically with Windows"; GroupDescription: "Startup:"

[Files]
; ── PyInstaller output (launcher.exe + _internal/) ──
Source: "{#PyInstallerOut}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Post-install executable + its _internal/ ──
Source: "{#PostInstallOut}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Environment config ──
Source: "{#SourceBase}\.env"; DestDir: "{app}"; Flags: ignoreversion confirmoverwrite uninsneveruninstall

; ── Backend code (editable FastAPI) ──
Source: "{#ServerSide}\backend\*"; DestDir: "{app}\backend"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Frontend static files ──
Source: "{#ServerSide}\mobile-app\static\*"; DestDir: "{app}\frontends\mobile-app\static"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#ServerSide}\owner-frontend\static\*"; DestDir: "{app}\frontends\owner-frontend\static"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Mosquitto config ──
Source: "{#ServerSide}\mosquitto\config\*"; DestDir: "{app}\mosquitto\config"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── MySQL schema ──
Source: "{#ServerSide}\mysql\init\*"; DestDir: "{app}\mysql\init"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Runtime: MariaDB portable ──
Source: "{#SourceBase}\runtime\mariadb\*"; DestDir: "{app}\runtime\mariadb"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Runtime: Mosquitto portable ──
Source: "{#SourceBase}\runtime\mosquitto\*"; DestDir: "{app}\runtime\mosquitto"; Flags: ignoreversion recursesubdirs createallsubdirs

; ── Backend Python requirements ──
Source: "{#ServerSide}\backend\requirements.txt"; DestDir: "{app}\backend"; Flags: ignoreversion

[Dirs]
; Create writable directories
Name: "{app}\data\mysql"; Permissions: users-full
Name: "{app}\data\mosquitto"; Permissions: users-full
Name: "{app}\logs"; Permissions: users-full

[Icons]
; Start Menu
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "Launch IAA Server Manager"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

; Desktop shortcut (optional)
Name: "{commondesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; IconFilename: "{app}\{#MyAppExeName}"

; Startup shortcut (optional)
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
; Post-install: init MariaDB + firewall (wait for completion)
Filename: "{app}\post_install.exe"; Description: "Initialize database and firewall rules"; Flags: waituntilterminated; StatusMsg: "Setting up MariaDB and firewall rules..."

; Launch the app after install
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent; StatusMsg: "Launching {#MyAppName}..."

[UninstallRun]
; Remove firewall rules on uninstall
Filename: "{app}\post_install.exe"; Parameters: "--uninstall"; Flags: waituntilterminated runhidden; RunOnceId: "RemoveFirewall"

[UninstallDelete]
; Clean up log files on uninstall
Type: filesandordirs; Name: "{app}\logs"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    Exec('taskkill', '/F /IM "IAA Server Manager.exe"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Exec('taskkill', '/F /IM "mariadbd.exe"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Exec('taskkill', '/F /IM "mosquitto.exe"', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
    Sleep(2000);
  end;
end;
