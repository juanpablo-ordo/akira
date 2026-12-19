#define AppName "AKIRA"
#define AppVersion GetEnv("AKIRA_RELEASE_VERSION")
#if AppVersion == ""
  #error AKIRA_RELEASE_VERSION must match akira_version.RELEASE_VERSION.
#endif
#define LocalAIModelPath GetEnv("AKIRA_MODEL_PATH")
#define LocalAIModelSHA256 "740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8"
#if LocalAIModelPath == ""
  #error AKIRA_MODEL_PATH must point to the verified GGUF before compiling the complete installer.
#endif

[Setup]
AppId={{82CE3E25-3E61-4978-9E4F-83524975B9AA}
AppName={#AppName}
#if Copy(AppVersion, 1, 4) == "1.0."
AppVerName=Akira 1
#endif
AppVersion={#AppVersion}
AppPublisher=AKIRA
DefaultDirName={localappdata}\Programs\AKIRA
DefaultGroupName=AKIRA
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist_installer
#if Copy(AppVersion, 1, 4) == "1.0."
OutputBaseFilename=Akira_1_Windows_x64_IA_INCLUIDA
#else
OutputBaseFilename=AKIRA_{#AppVersion}_Windows_x64_IA_INCLUIDA
#endif
UninstallDisplayIcon={app}\AKIRA.exe
SetupIconFile=..\assets\akira.ico
WizardImageFile=..\assets\installer_left.bmp
WizardSmallImageFile=..\assets\installer_small.bmp
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
DiskSpanning=no
DisableProgramGroupPage=yes
DisableReadyMemo=yes
DisableWelcomePage=no
UsePreviousAppDir=no
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
VersionInfoVersion={#AppVersion}.0
VersionInfoDescription=AKIRA - Instalador de Windows

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Files]
Source: "..\native\AKIRA\*"; DestDir: "{app}"; Excludes: "local_ai\models\*"; Flags: ignoreversion recursesubdirs createallsubdirs
; The compiler verifies and embeds the same model that passed the Windows chat test.
; Keep the installed model: deleteafterinstall would remove the AI immediately.
Source: "{#LocalAIModelPath}"; DestDir: "{app}\local_ai\models"; DestName: "gemma-4-E2B-it-Q4_K_M.gguf"; Flags: ignoreversion nocompression; Hash: "{#LocalAIModelSHA256}"

#if Copy(AppVersion, 1, 4) == "1.0."
Source: "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf"; DestName: "qwen2.5-1.5b-instruct-q4_k_m.gguf"; DestDir: "{app}\local_ai"; Hash: "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"; ExternalSize: 1117320736; Flags: external download ignoreversion; Tasks: qwen
#endif

[Icons]
Name: "{autoprograms}\AKIRA"; Filename: "{app}\AKIRA.exe"; Parameters: "{code:GetUserDataArguments}"; IconFilename: "{app}\AKIRA.exe"
Name: "{autodesktop}\AKIRA"; Filename: "{app}\AKIRA.exe"; Parameters: "{code:GetUserDataArguments}"; Check: ShouldWriteDesktopShortcut

[Tasks]
#if Copy(AppVersion, 1, 4) == "1.0."
Name: "qwen"; Description: "Descargar Qwen 1.5B para combinarlo con Gemma en chat, llamadas y revisión de mercado (1.12 GB, opcional)"; GroupDescription: "Modelos de IA"; Check: not WizardSilent
#endif
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos"; Flags: checkedonce

[Run]
Filename: "{app}\AKIRA.exe"; Parameters: "{code:GetUserDataArguments}"; Description: "Iniciar AKIRA"; Flags: postinstall nowait skipifsilent

[Code]
const
  LocalAIModelSHA256 = '{#LocalAIModelSHA256}';

var
  EraseUserData: Boolean;
  UninstallCloseCode: Integer;
  UserDataArguments: String;

function ValidUserDataArguments(Arguments: String): String;
var
  DataRoot: String;
begin
  Result := '';
  Arguments := Trim(Arguments);
  if (Length(Arguments) > 13) and (Copy(Arguments, 1, 12) = '--app-root "') and (Copy(Arguments, Length(Arguments), 1) = '"') then
  begin
    DataRoot := Copy(Arguments, 13, Length(Arguments) - 13);
    if (Pos('"', DataRoot) = 0) and FileExists(DataRoot + '\akira_config.json') then
      Result := Arguments;
  end;
end;

procedure InitializeWizard();
var
  Shell, Link: Variant;
  LinkName, Arguments: String;
begin
  UserDataArguments := ValidUserDataArguments(GetPreviousData('UserDataArguments', ''));
  LinkName := ExpandConstant('{autodesktop}\AKIRA.lnk');
  if not FileExists(LinkName) then
    LinkName := ExpandConstant('{autoprograms}\AKIRA.lnk');
  if FileExists(LinkName) then
  begin
    try
      Shell := CreateOleObject('WScript.Shell');
      Link := Shell.CreateShortcut(LinkName);
      Arguments := Link.Arguments;
      if ValidUserDataArguments(Arguments) <> '' then
        UserDataArguments := ValidUserDataArguments(Arguments);
    except
      RaiseException('No se pudo leer el acceso anterior de AKIRA. Cierra AKIRA y vuelve a intentar la actualización. Los ajustes anteriores se conservan.');
    end;
  end;
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'UserDataArguments', UserDataArguments);
end;

function GetUserDataArguments(Param: String): String;
begin
  Result := UserDataArguments;
end;

function ShouldWriteDesktopShortcut(): Boolean;
begin
  Result := WizardIsTaskSelected('desktopicon') or FileExists(ExpandConstant('{autodesktop}\AKIRA.lnk'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if not FileExists(ExpandConstant('{app}\bin\deno.exe')) then
      RaiseException('No se encontró el componente YouTube de AKIRA.');
    if not FileExists(ExpandConstant('{app}\AKIRA.exe')) then
      RaiseException('No se encontró AKIRA.exe después de instalar.');
    if not FileExists(ExpandConstant('{app}\local_ai\bin\llama-server.exe')) then
      RaiseException('No se encontró el motor de IA local de AKIRA.');
    if not FileExists(ExpandConstant('{app}\local_ai\cpu\llama-server.exe')) then
      RaiseException('No se encontró el motor de IA para CPU de AKIRA.');
    if not FileExists(ExpandConstant('{app}\local_ai\models\gemma-4-E2B-it-Q4_K_M.gguf')) then
      RaiseException('No se encontró la inteligencia artificial incluida en el instalador.');
    Log('Verificando la integridad de la IA local instalada.');
    if Lowercase(GetSHA256OfFile(ExpandConstant('{app}\local_ai\models\gemma-4-E2B-it-Q4_K_M.gguf'))) <> LocalAIModelSHA256 then
      RaiseException('La IA local instalada está incompleta o dañada. Vuelve a descargar el instalador completo.');
  end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  if FileExists(ExpandConstant('{app}\AKIRA.exe')) then
    Exec(ExpandConstant('{app}\AKIRA.exe'), '--prepare-uninstall', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, UninstallCloseCode);
  EraseUserData := (MsgBox('¿Borrar también chats, ajustes e historial local de AKIRA? Esta acción no se puede deshacer.', mbConfirmation, MB_YESNO) = IDYES);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and EraseUserData then
    DelTree(ExpandConstant('{localappdata}\AKIRA'), True, True, True);
end;
