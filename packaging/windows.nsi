Unicode true
Name "Tell Me Im Cute 0.1.1"
OutFile "Tell-Me-Im-Cute-Setup-0.1.1-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Tell Me Im Cute"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!define MUI_ABORTWARNING
!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Tell Me Im Cute.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Tell Me Im Cute" Main
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File "Tell Me Im Cute.exe"
  File "README.md"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Tell Me Im Cute.lnk" "$INSTDIR\Tell Me Im Cute.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TellMeImCute" "DisplayName" "Tell Me Im Cute"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TellMeImCute" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TellMeImCute" "DisplayVersion" "0.1.1"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TellMeImCute" "DisplayIcon" "$INSTDIR\Tell Me Im Cute.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\Tell Me Im Cute.lnk"
  Delete "$INSTDIR\Tell Me Im Cute.exe"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\TellMeImCute"
SectionEnd
