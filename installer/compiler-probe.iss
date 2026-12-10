; Check the actual compiler engine before downloading models or packaging.
#if VER < EncodeVer(6, 5, 2)
  #error Single EXE requires Inno Setup 6.5.2 or later
#endif

[Setup]
AppName=AKIRA compiler probe
AppVersion=1
CreateAppDir=no
Uninstallable=no
Output=no
