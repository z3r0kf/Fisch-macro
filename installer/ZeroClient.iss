; Zero Client Windows installer (Inno Setup 6)
; Built from the CI-produced PyInstaller executable.
#define MyAppName "Zero Client"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "Zero Client"
#define MyAppExeName "ZeroClient.exe"

[Setup]
AppId={{A7E0D94B-6B77-4C61-9F0D-2A4F7B91D311}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Zero Client
DefaultGroupName=Zero Client
DisableProgramGroupPage=yes
OutputDir=..\dist\installer
OutputBaseFilename=ZeroClient-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\ZeroClient.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Zero Client"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Zero Client"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Zero Client"; Flags: postinstall nowait skipifsilent

[UninstallDelete]
; User settings, captures, profiles and logs are intentionally kept in the user's profile.
; The installer must never erase %USERPROFILE%\.zero-client.
