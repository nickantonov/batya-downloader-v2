; Batya Downloader v2.0 — Inno Setup Script
; Copyright (c) 2026 Borodachamba Studio by Nick Antonov.
; Licensed under the GNU General Public License v3. See LICENSE.

#define AppName "Батя Downloader"
#define AppVersion "2.0"
#define AppPublisher "Borodachamba Studio by Nick Antonov"
#define AppExeName "BatyaDownloader.exe"
#define AppRepoURL "https://github.com/nickantonov/batya-downloader-v2"

[Setup]
AppId={{8F2C1E54-6B7A-4D3B-9A41-BATYAV2APPDIR}}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
VersionInfoVersion=2.0.0.0
AppPublisher={#AppPublisher}
AppPublisherURL={#AppRepoURL}
AppSupportURL={#AppRepoURL}/issues
AppUpdatesURL={#AppRepoURL}/releases
VersionInfoCompany=Borodachamba Studio
VersionInfoDescription=Батя Downloader — установщик
VersionInfoCopyright=© 2026 Borodachamba Studio by Nick Antonov
DefaultDirName={autopf}\BatyaDownloader
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UsePreviousAppDir=no
DefaultGroupName={#AppName}
AllowNoIcons=yes
OutputDir=..\dist
OutputBaseFilename=BatyaDownloader_Setup_v2.0
SetupIconFile=..\logo.ico
WizardImageFile=installer_banner.bmp
WizardSmallImageFile=installer_small.bmp
WizardImageStretch=yes
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName} {#AppVersion}
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные задачи:"; Flags: unchecked

[Files]
Source: "..\dist\BatyaDownloader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\{#AppExeName}"
Name: "{group}\Удалить программу"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon; IconFilename: "{app}\{#AppExeName}"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Запустить {#AppName}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
