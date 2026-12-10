#if VER < EncodeVer(6, 5, 2)
  #error Single EXE requires Inno Setup 6.5.2 or later
#endif

[Setup]
AppId=AKIRA.CleanRoom.Preview
AppName=AKIRA
AppVersion=0.5.9
DefaultDirName={localappdata}\AKIRA-CleanRoom-Preview
DefaultGroupName=AKIRA
PrivilegesRequired=lowest
OutputDir=..\output
OutputBaseFilename=AKIRA-0.5.9-Setup
Compression=lzma2
SolidCompression=yes
DiskSpanning=no
WizardStyle=modern
UninstallDisplayName=AKIRA
SetupIconFile=akira-051.ico
WizardImageFile=installer_left.bmp
WizardSmallImageFile=installer_small.bmp
DisableWelcomePage=no
WizardImageStretch=yes
SetupLogging=yes
UninstallDisplayIcon={app}\AKIRA.exe
Uninstallable=yes
CloseApplications=yes
RestartApplications=no
#ifdef OfflineBundle
InfoBeforeFile=..\docs\instalacion-offline.txt
#else
InfoBeforeFile=..\docs\instalacion-modelos.txt
#endif
[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
[Files]
#ifndef CompilerProbe
Source: "..\dist\AKIRA\*"; DestDir: "{app}"; Excludes: "components\gemma-4-E2B-it-Q4_K_M.gguf,components\qwen2.5-1.5b-instruct-q4_k_m.gguf,components\ggml-small-q5_1.bin"; Flags: recursesubdirs createallsubdirs ignoreversion
#ifdef OfflineBundle
Source: "..\dist\AKIRA\components\gemma-4-E2B-it-Q4_K_M.gguf"; DestDir: "{app}\components"; Hash: "740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8"; Flags: ignoreversion nocompression; Check: NeedGemma
Source: "..\dist\AKIRA\components\ggml-small-q5_1.bin"; DestDir: "{app}\components"; Hash: "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"; Flags: ignoreversion nocompression; Check: NeedWhisper
#endif
#endif
#ifndef OfflineBundle
Source: "https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/0314792d7f1f7e229411f620751375812bb9faf2/gemma-4-E2B-it-Q4_K_M.gguf"; DestName: "gemma-4-E2B-it-Q4_K_M.gguf"; DestDir: "{app}\components"; Hash: "740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8"; ExternalSize: 3106738272; Flags: external download ignoreversion; Check: NeedGemma
Source: "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf"; DestName: "qwen2.5-1.5b-instruct-q4_k_m.gguf"; DestDir: "{app}\components"; Hash: "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"; ExternalSize: 1117320736; Flags: external download ignoreversion; Check: NeedQwen
Source: "https://huggingface.co/ggerganov/whisper.cpp/resolve/3e251d613ae82c33b1dcca9f0406c697c3f9d083/ggml-small-q5_1.bin"; DestName: "ggml-small-q5_1.bin"; DestDir: "{app}\components"; Hash: "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"; ExternalSize: 190085487; Flags: external download ignoreversion; Check: NeedWhisper
#endif
[Icons]
Name: "{group}\AKIRA"; Filename: "{app}\AKIRA.exe"

Name: "{group}\Desinstalar AKIRA"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AKIRA"; Filename: "{app}\AKIRA.exe"
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "AKIRA-Cleanroom"; Flags: uninsdeletevalue
[Code]
function NeedsModel(const Name, Digest: String): Boolean;
var ModelPath: String;
begin
  ModelPath := ExpandConstant('{app}\components\') + Name;
  Result := True;
  if FileExists(ModelPath) then begin
    try
      Result := CompareText(GetSHA256OfFile(ModelPath), Digest) <> 0;
    except
      Result := True;
    end;
  end;
  if Result then Log('MODEL_REQUIRED:' + Name)
  else Log('MODEL_REUSED:' + Name);
end;

function NeedGemma: Boolean;
begin
  Result := NeedsModel('gemma-4-E2B-it-Q4_K_M.gguf', '740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8');
end;

function NeedQwen: Boolean;
begin
  Result := NeedsModel('qwen2.5-1.5b-instruct-q4_k_m.gguf', '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e');
end;

function NeedWhisper: Boolean;
begin
  Result := NeedsModel('ggml-small-q5_1.bin', 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Root: String; FindRec: TFindRec;
begin
  if CurUninstallStep = usPostUninstall then begin
    if MsgBox('¿Eliminar también los datos personales de AKIRA (conversaciones, configuración, credenciales cifradas, historial, gestos, modelos descargados y respaldos)? Esta acción no cierra operaciones de MetaTrader.', mbConfirmation, MB_YESNO) = IDYES then begin
      Root := ExpandConstant('{localappdata}\AKIRA-CleanRoom-Preview');
      DeleteFile(Root + '\settings.json');
      DeleteFile(Root + '\chat-v1.json');
      DeleteFile(Root + '\providers.dpapi');
      DeleteFile(Root + '\gestures-v1.json');
      DeleteFile(Root + '\agenda-v1.json');
      DeleteFile(Root + '\events.sqlite');
      DeleteFile(Root + '\events.sqlite-wal');
      DeleteFile(Root + '\events.sqlite-shm');
      DeleteFile(Root + '\events.sqlite-journal');
      DeleteFile(Root + '\instance.lock');
      DelTree(Root + '\backgrounds', True, True, True);
      DelTree(Root + '\models', True, True, True);
      DelTree(Root + '\user-python', True, True, True);
      if FindFirst(Root + '\backup-*', FindRec) then begin
        try
          repeat
            if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then DelTree(Root + '\' + FindRec.Name, True, True, True);
          until not FindNext(FindRec);
        finally FindClose(FindRec); end;
      end;
      if FindFirst(Root + '\upgrade-*', FindRec) then begin
        try
          repeat
            if (FindRec.Attributes and FILE_ATTRIBUTE_DIRECTORY) <> 0 then DelTree(Root + '\' + FindRec.Name, True, True, True);
          until not FindNext(FindRec);
        finally FindClose(FindRec); end;
      end;
      RemoveDir(Root);
    end;
  end;
end;

