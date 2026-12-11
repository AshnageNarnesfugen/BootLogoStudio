; Instalador de Windows (Inno Setup 6). Se compila desde el workflow:
;   iscc /DAppVersion=0.1.0 packaging\windows.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6B2E4C1A-3F7D-4E8B-9C51-7A0D1F2E3B4C}
AppName=Boot Logo Studio
AppVersion={#AppVersion}
AppPublisher=AshnageNarnesfugen
DefaultDirName={autopf}\Boot Logo Studio
DefaultGroupName=Boot Logo Studio
DisableProgramGroupPage=yes
OutputDir=..\out
OutputBaseFilename=BootLogoStudio-{#AppVersion}-Setup
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\BootLogoStudio.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\BootLogoStudio\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\Boot Logo Studio"; Filename: "{app}\BootLogoStudio.exe"
Name: "{autodesktop}\Boot Logo Studio"; Filename: "{app}\BootLogoStudio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BootLogoStudio.exe"; Description: "{cm:LaunchProgram,Boot Logo Studio}"; Flags: nowait postinstall skipifsilent
