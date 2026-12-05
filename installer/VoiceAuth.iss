; installer/VoiceAuth.iss - Single-Click Windows 11 Installer Script (Issue 37)
; Builds VoiceAuth-Setup.exe with Start Menu & Desktop shortcuts and auto-launches VoiceAuth.exe.

#define MyAppName "Voice Authentication for Windows 11"
#define MyAppShortName "VoiceAuth"
#define MyAppVersion "3.0.0"
#define MyAppPublisher "Voice Authentication Contributors"
#define MyAppURL "https://github.com/ithyaash3090/Voice-Authentication"
#define MyAppExeName "VoiceAuth.exe"

[Setup]
AppId={{B8A4620A-82E5-4C3D-88F4-44F4E25518D0}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName={autopf}\Voice Authentication
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=VoiceAuth-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &Desktop shortcut for VoiceAuth"; GroupDescription: "Additional icons:"; Flags: checkedonce

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist
Source: "..\service\VoiceAuthService.exe"; DestDir: "{app}\service"; Flags: ignoreversion
Source: "..\service\VaultTestRunner.exe"; DestDir: "{app}\service"; Flags: ignoreversion skipifsourcedoesntexist
Source: "..\credential_provider\VoiceCredentialProvider.dll"; DestDir: "{app}\credential_provider"; Flags: ignoreversion
Source: "..\core_engine\*"; DestDir: "{app}\core_engine"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\enrollment_app\*"; DestDir: "{app}\enrollment_app"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\scripts\*"; DestDir: "{app}\scripts"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\download_models.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\install_win11.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppShortName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppShortName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppShortName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
