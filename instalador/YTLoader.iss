; Instalador de YTLoader (Inno Setup 6). Un solo script para 64 y 32 bits:
;   ISCC /DArch=x64 /DExeDir=<carpeta con YTLoader.exe de 64 bits> YTLoader.iss
;   ISCC /DArch=x86 /DExeDir=<carpeta con YTLoader.exe de 32 bits> YTLoader.iss
; Lo más cómodo es usar ..\construir_parche.ps1, que compila los dos .exe y los dos instaladores.
; Se instala por usuario (sin administrador) porque YTLoader escribe config.json y temp junto al ejecutable.
;
; Dependencias (carpeta ..\deps, la llena construir_parche.ps1):
;   deps\x64: yt-dlp.exe, ffmpeg.exe, ffprobe.exe (ffmpeg 9.1), deno.exe, HandBrake\ (GUI + CLI)
;   deps\x86: yt-dlp.exe (yt-dlp_x86), ffmpeg.exe, ffprobe.exe (build win32), node.exe (node 22 x86)
;   deps\<arch>\whisper: whisper-cli.exe + whisper.dll + ggml*.dll (whisper.cpp, github.com/ggml-org/whisper.cpp) y ggml-small-q5_1.bin
; HandBrake y deno solo existen para 64 bits. En 32 bits YouTube usa node.exe como runtime de JavaScript.
; GetCompress es de pago y su licencia prohíbe redistribuirlo: el instalador solo ofrece descargarlo
; de getcompress.com (casilla opcional, desmarcada).

#ifndef Arch
  #define Arch "x64"
#endif
#ifndef AppVersion
  #define AppVersion "1.4.0"
#endif
; Nombre visible de la arquitectura (archivo del instalador y panel de programas): x64 / x32
#if Arch == "x86"
  #define ArchName "x32"
#else
  #define ArchName Arch
#endif
#define Raiz AddBackslash(SourcePath) + ".."
#ifndef ExeDir
  #define ExeDir Raiz + "\dist\" + Arch + "\YTLoader"
#endif
#define Deps64 Raiz + "\deps\x64"
#define Deps86 Raiz + "\deps\x86"
#ifndef SoundsDir
  #define SoundsDir Raiz + "\dist"
#endif

[Setup]
AppId={{AEA8E100-FF71-4955-BFDE-C09181A4F767}
AppName=YTLoader
AppVersion={#AppVersion}
AppVerName=YTLoader {#AppVersion} ({#ArchName})
AppPublisher=Tender1227 not inc
AppPublisherURL=https://github.com/eltender1227/YTLoader
AppSupportURL=https://github.com/eltender1227/YTLoader/issues
AppUpdatesURL=https://github.com/eltender1227/YTLoader/releases
DefaultDirName={autopf}\YTLoader
; Mostrar SIEMPRE la página «Carpeta de destino» (por defecto Inno la oculta si ya hay una versión instalada),
; con la carpeta anterior ya escrita. Así se puede instalar en otra ruta, p. ej. una carpeta o USB «portable».
DisableDirPage=no
UsePreviousAppDir=yes
DefaultGroupName=YTLoader
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#Raiz}\instalador\salida
OutputBaseFilename=YTLoader-{#AppVersion}-setup-{#ArchName}
SetupIconFile={#Raiz}\instalador\icono_instalador.ico
; Imágenes del asistente (lateral y cabecera), en tamaño normal y para pantallas al 200 %
WizardImageFile={#Raiz}\instalador\imagen_grande.bmp,{#Raiz}\instalador\imagen_grande_200.bmp
WizardSmallImageFile={#Raiz}\instalador\imagen_pequena.bmp,{#Raiz}\instalador\imagen_pequena_200.bmp
UninstallDisplayIcon={app}\YTLoader.exe
UninstallDisplayName=YTLoader {#AppVersion} ({#ArchName})
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
CloseApplications=yes
ChangesAssociations=yes
#if Arch == "x64"
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
#endif

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "ia"; Description: "Chat con IA (Gemma 3, se descarga al usarlo). Sin marcar, YTLBOT y YTLBETTY solo dan consejos"; GroupDescription: "Compañero:"
Name: "subsia"; Description: "Subtítulos con IA (Whisper): escribe los subtítulos cuando el video no trae"; GroupDescription: "Subtítulos:"
Name: "handbrakeicon"; Description: "Acceso directo a HandBrake en el menú Inicio"; GroupDescription: "{cm:AdditionalIcons}"; Check: IsWin64
Name: "getcompress"; Description: "Descargar e instalar GetCompress desde getcompress.com (aplicación de pago, requiere licencia propia)"; GroupDescription: "Herramientas opcionales:"; Flags: unchecked; Check: PuedeGetCompress

[Files]
Source: "{#ExeDir}\YTLoader.exe"; DestDir: "{app}"; Flags: ignoreversion
; Desde la 1.3.6.1 YTLoader va en carpeta: sus bibliotecas en _internal (ya no se desempaqueta en Temp)
Source: "{#ExeDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Raiz}\icon.ico"; DestDir: "{app}"; Flags: ignoreversion
; Extensión «Enviar a YTLoader» para Chrome/Edge (se carga con «Cargar descomprimida»)
Source: "{#Raiz}\extension_chromium\*"; DestDir: "{app}\extension_chromium"; Flags: ignoreversion recursesubdirs createallsubdirs
; Juego YTLBOT: Anticlickfix (se ofrece cuando una descarga va lenta)
Source: "{#Raiz}\juego\*"; DestDir: "{app}\juego"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SoundsDir}\*.wav"; DestDir: "{app}\sounds"; Flags: ignoreversion skipifsourcedoesntexist
; Temas y listas de ejemplo (el usuario puede añadir los suyos en estas carpetas)
Source: "{#Raiz}\temas\*"; DestDir: "{app}\temas"; Flags: onlyifdoesntexist skipifsourcedoesntexist
Source: "{#Raiz}\listas\*"; DestDir: "{app}\listas"; Flags: onlyifdoesntexist skipifsourcedoesntexist
#if Arch == "x64"
Source: "{#Deps64}\yt-dlp.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Deps64}\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Deps64}\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Deps64}\deno.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Deps64}\HandBrake\*"; DestDir: "{app}\HandBrake"; Flags: ignoreversion recursesubdirs createallsubdirs
; Subtítulos con IA: whisper.cpp (sin internet) y su modelo «small»
Source: "{#Deps64}\whisper\*"; DestDir: "{app}\whisper"; Flags: ignoreversion; Tasks: subsia
#else
Source: "{#Deps86}\yt-dlp.exe"; DestDir: "{app}"; Flags: ignoreversion
; Runtime de JavaScript para YouTube en 32 bits (deno y bun no tienen versión de 32 bits)
Source: "{#Deps86}\node.exe"; DestDir: "{app}"; Flags: ignoreversion
; Subtítulos con IA: whisper.cpp de 32 bits y su modelo (sin traductor: ctranslate2 no existe en 32 bits)
Source: "{#Deps86}\whisper\*"; DestDir: "{app}\whisper"; Flags: ignoreversion; Tasks: subsia
; ffmpeg: en Windows de 64 bits se instala el 9.1 de 64 bits; en Windows de 32 bits, el build win32
Source: "{#Deps64}\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: IsWin64
Source: "{#Deps64}\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: IsWin64
Source: "{#Deps86}\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: not IsWin64
Source: "{#Deps86}\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion; Check: not IsWin64
; HandBrake solo existe para 64 bits
Source: "{#Deps64}\HandBrake\*"; DestDir: "{app}\HandBrake"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: IsWin64
#endif

[InstallDelete]
; si ahora se desmarcan los subtítulos con IA, se quita el Whisper que instaló una vez anterior
Type: filesandordirs; Name: "{app}\whisper"; Check: not WizardIsTaskSelected('subsia')

[Icons]
Name: "{autoprograms}\YTLoader"; Filename: "{app}\YTLoader.exe"
Name: "{autodesktop}\YTLoader"; Filename: "{app}\YTLoader.exe"; Tasks: desktopicon
Name: "{autoprograms}\HandBrake (YTLoader)"; Filename: "{app}\HandBrake\HandBrake.exe"; Tasks: handbrakeicon

[UninstallDelete]
; icono elegido en «Ver → Icono de la aplicación…» (lo crea el programa, no el instalador)
Type: files; Name: "{app}\icono_elegido.ico"
Type: files; Name: "{app}\icono_fondo.png"
Type: files; Name: "{app}\sin_ia.txt"
Type: files; Name: "{app}\sin_subs_ia.txt"

[Registry]
; Doble clic en un .ytl (lista de descargas) → se abre en YTLoader (solo para este usuario)
Root: HKCU; Subkey: "Software\Classes\.ytl"; ValueType: string; ValueName: ""; ValueData: "YTLoader.Lista"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\YTLoader.Lista"; ValueType: string; ValueName: ""; ValueData: "Lista de descargas de YTLoader"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\YTLoader.Lista\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\YTLoader.exe,0"
Root: HKCU; Subkey: "Software\Classes\YTLoader.Lista\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\YTLoader.exe"" ""%1"""
; Enlaces ytloader:// (la web los usa el 28 de diciembre para «activar YTLoader PRO» y apagar la broma del Día de los Inocentes)
Root: HKCU; Subkey: "Software\Classes\ytloader"; ValueType: string; ValueName: ""; ValueData: "URL:YTLoader"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\ytloader"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\ytloader\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\YTLoader.exe,0"
Root: HKCU; Subkey: "Software\Classes\ytloader\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\YTLoader.exe"" ""%1"""
; Sonidos de YTLoader en Panel de control > Sonido (los crea la app al abrirse): se borran al desinstalar
Root: HKCU; Subkey: "AppEvents\Schemes\Apps\YTLoader"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_AvisoInfo"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_AvisoAtencion"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_AvisoError"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_AvisoPregunta"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_Inicio"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_DescargaInicio"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_DescargaFin"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_DirectoFin"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_DescargaError"; Flags: uninsdeletekey dontcreatekey
Root: HKCU; Subkey: "AppEvents\EventLabels\YTLoader_Cancelar"; Flags: uninsdeletekey dontcreatekey

[Run]
Filename: "{tmp}\GetCompress-setup.exe"; StatusMsg: "Instalando GetCompress…"; Tasks: getcompress; Flags: skipifdoesntexist waituntilterminated
Filename: "{app}\YTLoader.exe"; Description: "{cm:LaunchProgram,YTLoader}"; Flags: nowait postinstall skipifsilent

[Code]
var
  DownloadPage: TDownloadWizardPage;
  CasillasIA: Boolean;

function PuedeGetCompress: Boolean;
begin
  { GetCompress solo publica instaladores para Windows 10+ x64/ARM }
  Result := IsWin64 and (GetWindowsVersion >= $0A000000);
end;

procedure InitializeWizard;
begin
  DownloadPage := CreateDownloadPage(SetupMessage(msgWizardPreparing), SetupMessage(msgPreparingDesc), nil);
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  { Al actualizar, las casillas salen como se dejaron dentro de YTLoader (Ver > Funciones con IA) }
  if (CurPageID = wpSelectTasks) and not CasillasIA and FileExists(WizardDirValue + '\YTLoader.exe') then
  begin
    CasillasIA := True;
    if FileExists(WizardDirValue + '\sin_ia.txt') then WizardSelectTasks('!ia') else WizardSelectTasks('ia');
    if FileExists(WizardDirValue + '\sin_subs_ia.txt') then WizardSelectTasks('!subsia') else WizardSelectTasks('subsia');
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  { Casilla «Chat con IA»: YTLoader mira si existe sin_ia.txt }
  if CurStep = ssPostInstall then
  begin
    if WizardIsTaskSelected('ia') then
      DeleteFile(ExpandConstant('{app}\sin_ia.txt'))
    else
      SaveStringToFile(ExpandConstant('{app}\sin_ia.txt'), 'Instalado sin el chat con IA.', False);
    if WizardIsTaskSelected('subsia') then
      DeleteFile(ExpandConstant('{app}\sin_subs_ia.txt'))
    else
      SaveStringToFile(ExpandConstant('{app}\sin_subs_ia.txt'), 'Instalado sin subtitulos con IA.', False);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { «Iniciar YTLoader con Windows» (lo activa la app): se quita al desinstalar }
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'YTLoader');
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpReady) and WizardIsTaskSelected('getcompress') then
  begin
    DownloadPage.Clear;
    DownloadPage.Add('https://getcompress.com/download/windows-x64', 'GetCompress-setup.exe', '');
    DownloadPage.Show;
    try
      try
        DownloadPage.Download;
      except
        if not DownloadPage.AbortedByUser then
          SuppressibleMsgBox('No se pudo descargar GetCompress: ' + AddPeriod(GetExceptionMessage) + #13#10 +
            'YTLoader se instalará igual; puedes bajarlo después desde Herramientas > Comprimir con GetCompress.',
            mbError, MB_OK, IDOK);
      end;
    finally
      DownloadPage.Hide;
    end;
  end;
end;
