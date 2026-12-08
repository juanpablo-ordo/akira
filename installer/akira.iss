[Setup]
AppId=AKIRA.CleanRoom.Preview
AppName=AKIRA 0.5.3 Studio Engineering Preview
AppVersion=0.5.3
DefaultDirName={localappdata}\AKIRA-CleanRoom-Preview
DefaultGroupName=AKIRA CleanRoom Preview
PrivilegesRequired=lowest
OutputDir=..\output
OutputBaseFilename=AKIRA-0.5.3-ENGINEERING-PREVIEW
Compression=lzma2
SolidCompression=yes
DiskSpanning=yes
DiskSliceSize=1900000000
SlicesPerDisk=3
UninstallDisplayName=AKIRA CleanRoom Engineering Preview
[Files]
Source: "..\dist\AKIRA\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{group}\AKIRA Preview"; Filename: "{app}\AKIRA.exe"
