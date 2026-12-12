; Inno Setup Script for PROJECT BLACKOUT (BLACKOUT-RECEIVER)

#define MyAppName "PROJECT BLACKOUT Receiver"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "VYOMA GROUP"
#define MyAppURL "https://github.com/vyoma/project-blackout"
#define MyAppExeName "BLACKOUT-RECEIVER.exe"

[Setup]
AppId={{C7829A4D-8910-4B1C-9812-788192019A12}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
DefaultDirName={autopf}\VYOMA GROUP\PROJECT BLACKOUT
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\dist_installer
OutputBaseFilename=BLACKOUT-Setup-v1.0.0
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "Launch on Windows Startup"; GroupDescription: "Startup Settings"

[Files]
Source: "..\dist\BLACKOUT-RECEIVER\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "BLACKOUT-RECEIVER"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
