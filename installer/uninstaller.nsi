; AULA Screen Sync - standalone uninstaller
; Build with:  python installer/build.py
; Works on its own (no need to find the app's folder): reads where the app was
; installed from the registry, and also cleans up a half-broken install.
Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "Sections.nsh"

!define APP      "AULA Screen Sync"
!define OLDAPP   "HERO68 Screen Sync"   ; name before 1.4
!define VERSION  "1.4.0"
!define REGKEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\AULAScreenSync"
!define OLDKEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\HERO68ScreenSync"
!define PIP_PKGS "hidapi mss pystray"

Name "${APP} Uninstaller"
Caption "Uninstall ${APP}"
OutFile "AULA Screen Sync Uninstaller.exe"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
BrandingText "${APP} ${VERSION}"
InstallDir "$LOCALAPPDATA\Programs\${APP}"   ; fallback if the registry entry is missing
InstallButtonText "Uninstall"                ; the button that starts removing

VIProductVersion "1.4.0.0"
VIAddVersionKey "ProductName"     "${APP}"
VIAddVersionKey "FileDescription" "${APP} Uninstaller"
VIAddVersionKey "FileVersion"     "${VERSION}"
VIAddVersionKey "ProductVersion"  "${VERSION}"
VIAddVersionKey "LegalCopyright"  "Unofficial tool, not affiliated with AULA"

!define MUI_ICON "app.ico"
!define MUI_ABORTWARNING
!define MUI_ABORTWARNING_TEXT "Stop uninstalling? Nothing has been removed yet."

!define MUI_WELCOMEPAGE_TITLE "Uninstall ${APP}"
!define MUI_WELCOMEPAGE_TEXT "This removes ${APP} from this computer:$\r$\n  - the app and its files$\r$\n  - the Desktop and Start menu shortcuts$\r$\n  - 'Start with Windows', if you turned it on$\r$\n  - its entry in Windows Settings > Apps$\r$\n$\r$\nIf the app is running (or in the tray), it will be closed first.$\r$\nYour keyboard isn't changed: it keeps its normal lighting.$\r$\n$\r$\nClick Next to choose what to remove."
!insertmacro MUI_PAGE_WELCOME

!define MUI_COMPONENTSPAGE_SMALLDESC
!define MUI_PAGE_HEADER_TEXT "Choose what to remove"
!define MUI_PAGE_HEADER_SUBTEXT "The app itself is always removed."
!define MUI_COMPONENTSPAGE_TEXT_TOP "Tick anything else you also want removed, then click Uninstall."
!define MUI_COMPONENTSPAGE_TEXT_COMPLIST "Remove:"
!insertmacro MUI_PAGE_COMPONENTS

!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_TITLE "${APP} has been removed"
!define MUI_FINISHPAGE_TEXT "Everything you selected has been removed.$\r$\n$\r$\nPython is still installed, because other programs may use it. You can remove it from Windows Settings > Apps if you like.$\r$\n$\r$\nClick Finish to close."
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

Var INSTPATH
Var OLDPATH
Var PYPATH

Function .onInit
  ReadRegStr $INSTPATH HKCU "${REGKEY}" "InstallLocation"
  ReadRegStr $OLDPATH  HKCU "${OLDKEY}" "InstallLocation"
  ReadRegStr $PYPATH   HKCU "${REGKEY}" "PythonPath"
  ${If} $PYPATH == ""
    ReadRegStr $PYPATH HKCU "${OLDKEY}" "PythonPath"
  ${EndIf}
  ${If} $INSTPATH == ""
    StrCpy $INSTPATH "$INSTDIR"
  ${EndIf}
  ${If} $OLDPATH == ""
    StrCpy $OLDPATH "$LOCALAPPDATA\Programs\${OLDAPP}"
  ${EndIf}
  ${IfNot} ${FileExists} "$INSTPATH\AULA Screen Sync.pyw"
  ${AndIfNot} ${FileExists} "$OLDPATH\HERO68 Screen Sync.pyw"
  ${AndIfNot} ${FileExists} "$DESKTOP\${APP}.lnk"
  ${AndIfNot} ${FileExists} "$DESKTOP\${OLDAPP}.lnk"
  ${AndIfNot} ${FileExists} "$SMPROGRAMS\${APP}\*.*"
  ${AndIfNot} ${FileExists} "$SMPROGRAMS\${OLDAPP}\*.*"
    MessageBox MB_YESNO|MB_ICONINFORMATION "${APP} doesn't seem to be installed on this computer.$\r$\n$\r$\nRun the clean-up anyway, to remove any leftovers?" /SD IDYES IDYES +2
      Abort
  ${EndIf}
FunctionEnd

Section "!The app, shortcuts and Start with Windows" SEC_APP
  SectionIn RO
  DetailPrint "Closing ${APP} if it's running..."
  nsExec::Exec 'powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $$_.CommandLine -like $\'*AULA Screen Sync.pyw*$\' -or $$_.CommandLine -like $\'*aula_screen_sync.py*$\' -or $$_.CommandLine -like $\'*HERO68 Screen Sync.pyw*$\' -or $$_.CommandLine -like $\'*hero68_screen_sync.py*$\' } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force }"'
  Pop $0
  Sleep 800

  DetailPrint "Removing shortcuts..."
  Delete "$DESKTOP\${APP}.lnk"
  Delete "$DESKTOP\${OLDAPP}.lnk"
  RMDir /r "$SMPROGRAMS\${APP}"
  RMDir /r "$SMPROGRAMS\${OLDAPP}"
  Delete "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${APP}.bat"
  Delete "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${OLDAPP}.bat"

  DetailPrint "Removing the app from $INSTPATH ..."
  ; safety: only delete a folder if it really is the app's folder
  ${If} ${FileExists} "$INSTPATH\AULA Screen Sync.pyw"
  ${OrIf} ${FileExists} "$INSTPATH\aula_screen_sync.py"
    RMDir /r "$INSTPATH"
    ${If} ${FileExists} "$INSTPATH\*.*"
      DetailPrint "Some files are still in use. They'll be removed after you restart."
      RMDir /r /REBOOTOK "$INSTPATH"
    ${EndIf}
  ${Else}
    DetailPrint "App folder not found (already removed)."
  ${EndIf}
  ${If} ${FileExists} "$OLDPATH\HERO68 Screen Sync.pyw"
  ${OrIf} ${FileExists} "$OLDPATH\hero68_screen_sync.py"
    DetailPrint "Removing the old version from $OLDPATH ..."
    RMDir /r /REBOOTOK "$OLDPATH"
  ${EndIf}

  DetailPrint "Removing the entry from Windows Settings > Apps..."
  DeleteRegKey HKCU "${REGKEY}"
  DeleteRegKey HKCU "${OLDKEY}"
SectionEnd

Section "Your saved settings" SEC_SETTINGS
  DetailPrint "Removing saved settings..."
  RMDir /r "$APPDATA\${APP}"
  RMDir /r "$APPDATA\${OLDAPP}"
SectionEnd

Section /o "Add-on packages the app installed (hidapi, mss, pystray)" SEC_PKGS
  ${If} $PYPATH == ""
  ${OrIfNot} ${FileExists} "$PYPATH"
    StrCpy $PYPATH "py"
  ${Else}
    StrCpy $PYPATH '"$PYPATH"'
  ${EndIf}
  DetailPrint "Removing add-on packages..."
  nsExec::ExecToLog '$PYPATH -m pip uninstall -y ${PIP_PKGS}'
  Pop $0
  ${If} $0 != "0"
    DetailPrint "Couldn't remove the add-on packages (code $0). This is harmless."
  ${EndIf}
SectionEnd

Section "-done"
  DetailPrint "All done."
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_APP}      "Always removed: the app, its Desktop/Start menu shortcuts, 'Start with Windows' and its Apps entry."
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_SETTINGS} "Your sliders, presets and options. Untick to keep them in case you reinstall later."
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_PKGS}     "Small Python add-ons used to talk to the keyboard, capture the screen and show the tray icon. numpy and pillow are kept, because other programs often use them."
!insertmacro MUI_FUNCTION_DESCRIPTION_END
