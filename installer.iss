[Setup]
SetupIconFile=rmg_desktop\rmg.ico
VersionInfoVersion=1.0.0.0
AppId=RMGDesktop.FritzWolfram
AppName=RMG Desktop
AppVersion=1.0.0
AppPublisher=Fritz Wolfram
DefaultDirName={localappdata}\Programs\RMG Desktop
DefaultGroupName=RMG Desktop
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=RMG-Desktop-Setup-1.0.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\RMG Desktop.exe
[Files]
Source: "dist\RMG Desktop\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\RMG Desktop"; Filename: "{app}\RMG Desktop.exe"; AppUserModelID: "RMGDesktop.FritzWolfram"
Name: "{userdesktop}\RMG Desktop"; Filename: "{app}\RMG Desktop.exe"; AppUserModelID: "RMGDesktop.FritzWolfram"; Tasks: desktopicon
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Run]
Filename: "{app}\RMG Desktop.exe"; Description: "Launch RMG Desktop"; Flags: nowait postinstall skipifsilent
