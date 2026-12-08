#if VER < EncodeVer(6, 5, 2)
  #error Single EXE requires Inno Setup 6.5.2 or later
#endif

[Setup]
AppId=AKIRA.CleanRoom.Preview
AppName=AKIRA
AppVersion=0.5.8
DefaultDirName={localappdata}\AKIRA-CleanRoom-Preview
DefaultGroupName=AKIRA
PrivilegesRequired=lowest
OutputDir=..\output
OutputBaseFilename=AKIRA-0.5.8-Setup
Compression=lzma2
SolidCompression=yes
DiskSpanning=no
WizardStyle=modern
UninstallDisplayName=AKIRA
SetupIconFile=..\akira\assets\akira.ico
UninstallDisplayIcon={app}\AKIRA.exe
Uninstallable=yes
CloseApplications=yes
RestartApplications=no
[Files]
Source: "..\dist\AKIRA\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\AKIRA"; Filename: "{app}\AKIRA.exe"

Name: "{group}\Desinstalar AKIRA"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AKIRA"; Filename: "{app}\AKIRA.exe"
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "AKIRA-Cleanroom"; Flags: uninsdeletevalue
[Code]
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

