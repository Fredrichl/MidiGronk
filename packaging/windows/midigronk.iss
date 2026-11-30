; Inno Setup script for MidiGronk. Built by CI:
;   iscc /DAppVersion=0.1.0 packaging\windows\midigronk.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{8C1F4B52-6E0A-4E7D-9B21-4D3A0F6C2E11}
AppName=MidiGronk
AppVersion={#AppVersion}
AppPublisher=MidiGronk
DefaultDirName={autopf}\MidiGronk
DefaultGroupName=MidiGronk
DisableProgramGroupPage=yes
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist
OutputBaseFilename=MidiGronk-{#AppVersion}-windows-setup
SetupIconFile=..\..\build\icon.ico
UninstallDisplayIcon={app}\MidiGronk.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\MidiGronk\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\MidiGronk"; Filename: "{app}\MidiGronk.exe"
Name: "{autodesktop}\MidiGronk"; Filename: "{app}\MidiGronk.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MidiGronk.exe"; Description: "{cm:LaunchProgram,MidiGronk}"; Flags: nowait postinstall skipifsilent
