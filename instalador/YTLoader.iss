; Instalador de YTLoader (Inno Setup 6). Un solo script para 64 y 32 bits:
;   ISCC /DArch=x64 /DExeDir=<carpeta con YTLoader.exe de 64 bits> /DYtdlpDir=<carpeta con yt-dlp.exe de 64 bits> YTLoader.iss
;   ISCC /DArch=x86 /DExeDir=<carpeta con YTLoader.exe de 32 bits> /DYtdlpDir=<carpeta con yt-dlp.exe de 32 bits> YTLoader.iss
; Se instala por usuario (sin administrador) porque YTLoader escribe config.json y temp junto al ejecutable.

#ifndef Arch
  #define Arch "x64"
#endif
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#define Raiz AddBackslash(SourcePath) + ".."
#ifndef ExeDir
  #define ExeDir Raiz + "\dist"
#endif
#ifndef YtdlpDir
  #define YtdlpDir Raiz
#endif
#ifndef SoundsDir
  #define SoundsDir Raiz + "\dist"
#endif

[Setup]
AppId={{AEA8E100-FF71-4955-BFDE-C09181A4F767}
AppName=YTLoader
AppVersion={#AppVersion}
AppVerName=YTLoader {#AppVersion} ({#Arch})
AppPublisher=Tender1227 not inc
AppPublisherURL=https://github.com/eltender1227/YTLoader-elTender1227
AppSupportURL=https://github.com/eltender1227/YTLoader-elTender1227/issues
AppUpdatesURL=https://github.com/eltender1227/YTLoader-elTender1227/releases
DefaultDirName={autopf}\YTLoader
DefaultGroupName=YTLoader
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#Raiz}\instalador\salida
OutputBaseFilename=YTLoader-{#AppVersion}-setup-{#Arch}
SetupIconFile={#Raiz}\icon.ico
UninstallDisplayIcon={app}\YTLoader.exe
UninstallDisplayName=YTLoader {#AppVersion} ({#Arch})
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
#if Arch == "x64"
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#endif

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#ExeDir}\YTLoader.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#YtdlpDir}\yt-dlp.exe"; DestDir: "{app}"; Flags: ignoreversion
; ffmpeg, ffprobe y deno solo existen en 64 bits: en un Windows de 32 bits no se instalan
; (YTLoader avisa al arrancar y sigue funcionando sin conversiones y sin YouTube)
#if Arch == "x64"
Source: "{#Raiz}\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Raiz}\deno.exe"; DestDir: "{app}"; Flags: ignoreversion
#else
Source: "{#Raiz}\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: IsWin64
Source: "{#Raiz}\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: IsWin64
Source: "{#Raiz}\deno.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: IsWin64
#endif
Source: "{#Raiz}\icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SoundsDir}\*.wav"; DestDir: "{app}\sounds"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{autoprograms}\YTLoader"; Filename: "{app}\YTLoader.exe"
Name: "{autodesktop}\YTLoader"; Filename: "{app}\YTLoader.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\YTLoader.exe"; Description: "{cm:LaunchProgram,YTLoader}"; Flags: nowait postinstall skipifsilent
