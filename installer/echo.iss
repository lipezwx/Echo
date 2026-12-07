; Inno Setup script for Echo. Built by .github/workflows/release.yml
#define AppVersion GetEnv("ECHO_VERSION")

[Setup]
AppId={{6B0D3C2E-5E1A-4F0B-9C77-EC0A5E1A1100}
AppName=Echo
AppVersion={#AppVersion}
AppPublisher=lipezwx
AppPublisherURL=https://github.com/lipezwx/echo
DefaultDirName={localappdata}\Programs\Echo
DefaultGroupName=Echo
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=echo-installer-windows
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\Echo.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\Echo\*"; DestDir: "{app}"; Excludes: "*.gguf"; Flags: ignoreversion recursesubdirs createallsubdirs
; the AI model is already compressed; packing it again only slows the build down
Source: "..\dist\Echo\*.gguf"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs nocompression

[Icons]
Name: "{group}\Echo"; Filename: "{app}\Echo.exe"
Name: "{autodesktop}\Echo"; Filename: "{app}\Echo.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Echo.exe"; Description: "Open Echo"; Flags: nowait postinstall skipifsilent
