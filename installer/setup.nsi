; AULA Screen Sync - Windows installer
; Build with:  python installer/build.py   (stages the files, then runs makensis)
Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"

!define APP      "AULA Screen Sync"
!define VERSION  "1.8.1"
!define REGKEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\AULAScreenSync"
!define OLDKEY   "Software\Microsoft\Windows\CurrentVersion\Uninstall\HERO68ScreenSync"  ; before 1.4
!define OLDAPP   "HERO68 Screen Sync"
!define PIP_PKGS "hidapi mss numpy pystray pillow"

Name "${APP}"
OutFile "AULA Screen Sync Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP}"
InstallDirRegKey HKCU "${REGKEY}" "InstallLocation"
RequestExecutionLevel user          ; no admin password needed
SetCompressor /SOLID lzma
ShowInstDetails show
BrandingText "${APP} ${VERSION}"

VIProductVersion "1.8.1.0"
VIAddVersionKey "ProductName"     "${APP}"
VIAddVersionKey "FileDescription" "${APP} Setup"
VIAddVersionKey "FileVersion"     "${VERSION}"
VIAddVersionKey "ProductVersion"  "${VERSION}"
VIAddVersionKey "LegalCopyright"  "Unofficial tool, not affiliated with AULA"

!define MUI_ICON   "app.ico"
!define MUI_UNICON "app.ico"
!define MUI_ABORTWARNING

!define MUI_WELCOMEPAGE_TITLE "Welcome to ${APP}"
!define MUI_WELCOMEPAGE_TEXT "This makes your AULA keyboard's lights mirror your screen, live (AULA HERO 68 HE, AULA F75 / F75 Pro, AULA F75 Max).$\r$\n$\r$\nSetup will:$\r$\n  - install Python if you don't have it yet (free, a few minutes)$\r$\n  - download the small add-ons the app needs$\r$\n  - add ${APP} to your Desktop and Start menu$\r$\n$\r$\nYou need an internet connection. No admin password is needed.$\r$\n$\r$\nClick Next to continue."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_TITLE "${APP} is ready"
!define MUI_FINISHPAGE_TEXT "Before you start:$\r$\n  1. Connect the keyboard: HERO 68 HE or F75 Max with the USB-C cable; F75 / F75 Pro with its 2.4 GHz receiver (switch on 2.4G).$\r$\n  2. Close the AULA web driver and any other keyboard software.$\r$\n  3. In the app, click 'Test keyboard', then 'Start sync'."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Open ${APP} now"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\Instructions\Start here.html"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Show the instructions"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Var PY        ; full path to python.exe
Var PYW       ; full path to pythonw.exe (runs the app without a console window)
Var HADOLDBOOT ; "1" if the old version was set to start with Windows

; ---------------------------------------------------------------------------
; Helpers
; ---------------------------------------------------------------------------
; Remove trailing newlines/spaces.  Usage: Push $x / Call TrimNL / Pop $x
Function TrimNL
  Exch $0
  Push $1
  loop:
    StrCpy $1 $0 1 -1
    ${If} $1 == "$\r"
    ${OrIf} $1 == "$\n"
    ${OrIf} $1 == " "
      StrCpy $0 $0 -1
      Goto loop
    ${EndIf}
  Pop $1
  Exch $0
FunctionEnd

; Ask a command for its Python path; sets $PY if it gives a working Python 3.9+
!macro TryPython CMD
  ${If} $PY == ""
    nsExec::ExecToStack '${CMD} -c "import sys; assert sys.version_info >= (3, 9); print(sys.executable)"'
    Pop $0
    Pop $1
    ${If} $0 == "0"
      Push $1
      Call TrimNL
      Pop $1
      ${If} ${FileExists} "$1"
        StrCpy $PY "$1"
      ${EndIf}
    ${EndIf}
  ${EndIf}
!macroend

!macro TryPythonPath P
  ${If} $PY == ""
  ${AndIf} ${FileExists} "${P}"
    !insertmacro TryPython '"${P}"'
  ${EndIf}
!macroend

Function FindPython
  StrCpy $PY ""
  ; the usual install folders first (these work right after installing, before PATH updates)
  !insertmacro TryPythonPath "$LOCALAPPDATA\Programs\Python\Python313\python.exe"
  !insertmacro TryPythonPath "$LOCALAPPDATA\Programs\Python\Python312\python.exe"
  !insertmacro TryPythonPath "$LOCALAPPDATA\Programs\Python\Python311\python.exe"
  !insertmacro TryPythonPath "$LOCALAPPDATA\Programs\Python\Python310\python.exe"
  !insertmacro TryPythonPath "$PROGRAMFILES64\Python313\python.exe"
  !insertmacro TryPythonPath "$PROGRAMFILES64\Python312\python.exe"
  !insertmacro TryPythonPath "$PROGRAMFILES64\Python311\python.exe"
  !insertmacro TryPythonPath "$PROGRAMFILES64\Python310\python.exe"
  ; then whatever is on PATH
  !insertmacro TryPython "py -3"
  !insertmacro TryPython "python"
FunctionEnd

Function LaunchApp
  SetOutPath "$INSTDIR"
  Exec '"$PYW" "$INSTDIR\AULA Screen Sync.pyw"'
FunctionEnd

; ---------------------------------------------------------------------------
; Install
; ---------------------------------------------------------------------------
Section "Install"
  ; stop an older copy that may be running (it would hold the keyboard)
  nsExec::Exec 'powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $$_.CommandLine -like $\'*AULA Screen Sync.pyw*$\' -or $$_.CommandLine -like $\'*HERO68 Screen Sync.pyw*$\' -or $$_.CommandLine -like $\'*aula_screen_sync.py*$\' -or $$_.CommandLine -like $\'*hero68_screen_sync.py*$\' } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force }"'
  Pop $0

  ; ---- remove the old "HERO68 Screen Sync" version, if installed ----
  StrCpy $HADOLDBOOT "0"
  ${If} ${FileExists} "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${OLDAPP}.bat"
    StrCpy $HADOLDBOOT "1"
    Delete "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${OLDAPP}.bat"
  ${EndIf}
  ReadRegStr $3 HKCU "${OLDKEY}" "InstallLocation"
  ${If} $3 != ""
  ${OrIf} ${FileExists} "$DESKTOP\${OLDAPP}.lnk"
  ${OrIf} ${FileExists} "$SMPROGRAMS\${OLDAPP}\*.*"
    DetailPrint "Removing the old version (HERO68 Screen Sync)..."
    Sleep 500
    Delete "$DESKTOP\${OLDAPP}.lnk"
    RMDir /r "$SMPROGRAMS\${OLDAPP}"
    ${If} $3 != ""
    ${AndIf} ${FileExists} "$3\HERO68 Screen Sync.pyw"
      RMDir /r "$3"
    ${EndIf}
    DeleteRegKey HKCU "${OLDKEY}"
    DetailPrint "Your settings are kept and moved over."
  ${EndIf}

  SetOutPath "$INSTDIR"
  File "app\aula_screen_sync.py"
  File "app\AULA Screen Sync.pyw"
  File "app\app.ico"
  File "app\requirements.txt"
  File "app\Test keyboard.bat"
  File "app\Start screen sync.bat"
  File "app\Open app.bat"
  SetOutPath "$INSTDIR\Instructions"
  File "Instructions\Start here.html"
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; ---- Python ----
  DetailPrint "Looking for Python..."
  Call FindPython
  ${If} $PY == ""
    DetailPrint "Python not found. Installing Python 3.12 with Windows' app installer (winget)..."
    DetailPrint "This can take a few minutes. A progress window may appear."
    nsExec::ExecToLog 'winget install --exact --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements'
    Pop $0
    DetailPrint "winget finished (code $0)."
    Call FindPython
  ${EndIf}
  ${If} $PY == ""
    MessageBox MB_YESNO|MB_ICONEXCLAMATION "Python couldn't be installed automatically.$\r$\n$\r$\nClick Yes to open the Python download page.$\r$\nInstall Python, and on its first screen TICK 'Add python.exe to PATH'.$\r$\nThen run this setup again." /SD IDNO IDNO +2
      ExecShell "open" "https://www.python.org/downloads/"
    Abort "Python is needed. Install it, then run this setup again."
  ${EndIf}
  DetailPrint "Using Python: $PY"

  ${GetParent} "$PY" $1
  StrCpy $PYW "$1\pythonw.exe"
  ${IfNot} ${FileExists} "$PYW"
    StrCpy $PYW "$PY"
  ${EndIf}

  ; ---- packages ----
  DetailPrint "Downloading the add-ons the app needs (about a minute)..."
  nsExec::ExecToLog '"$PY" -m pip install --user --upgrade --disable-pip-version-check --no-warn-script-location ${PIP_PKGS}'
  Pop $0
  ${If} $0 != "0"
    DetailPrint "pip finished with code $0."
    MessageBox MB_OK|MB_ICONINFORMATION "Some add-ons couldn't be downloaded right now (check your internet).$\r$\n$\r$\nThat's OK: the app will try again by itself the first time it opens." /SD IDOK
  ${EndIf}

  ; ---- shortcuts ----
  SetOutPath "$INSTDIR"                 ; = 'Start in' folder of the shortcuts
  CreateDirectory "$SMPROGRAMS\${APP}"
  CreateShortcut "$SMPROGRAMS\${APP}\${APP}.lnk" "$PYW" '"$INSTDIR\AULA Screen Sync.pyw"' "$INSTDIR\app.ico" 0
  CreateShortcut "$SMPROGRAMS\${APP}\Instructions.lnk" "$INSTDIR\Instructions\Start here.html"
  CreateShortcut "$SMPROGRAMS\${APP}\Uninstall ${APP}.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\${APP}.lnk" "$PYW" '"$INSTDIR\AULA Screen Sync.pyw"' "$INSTDIR\app.ico" 0

  ; ---- replace the old "HERO68 Screen Sync" install (before 1.4) ----
  ${If} $HADOLDBOOT == "1"
    DetailPrint "Keeping 'Start with Windows' on..."
    FileOpen $2 "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${APP}.bat" w
    FileWrite $2 '@echo off$\r$\nstart "" "$PYW" "$INSTDIR\AULA Screen Sync.pyw" --autostart$\r$\n'
    FileClose $2
  ${EndIf}

  ; ---- Apps & features entry ----
  WriteRegStr   HKCU "${REGKEY}" "DisplayName"     "${APP}"
  WriteRegStr   HKCU "${REGKEY}" "DisplayVersion"  "${VERSION}"
  WriteRegStr   HKCU "${REGKEY}" "Publisher"       "Unofficial (not affiliated with AULA)"
  WriteRegStr   HKCU "${REGKEY}" "DisplayIcon"     "$INSTDIR\app.ico"
  WriteRegStr   HKCU "${REGKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr   HKCU "${REGKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr   HKCU "${REGKEY}" "PythonPath"      "$PY"
  WriteRegDWORD HKCU "${REGKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${REGKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${REGKEY}" "EstimatedSize" "$0"

  DetailPrint "All done."
SectionEnd

; ---------------------------------------------------------------------------
; Uninstall
; ---------------------------------------------------------------------------
Section "Uninstall"
  nsExec::Exec 'powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process | Where-Object { $$_.CommandLine -like $\'*AULA Screen Sync.pyw*$\' -or $$_.CommandLine -like $\'*HERO68 Screen Sync.pyw*$\' -or $$_.CommandLine -like $\'*aula_screen_sync.py*$\' -or $$_.CommandLine -like $\'*hero68_screen_sync.py*$\' } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force }"'
  Pop $0
  Sleep 500

  Delete "$DESKTOP\${APP}.lnk"
  RMDir /r "$SMPROGRAMS\${APP}"
  ; the app's own "Start with Windows" file
  Delete "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${APP}.bat"
  Delete "$APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\${OLDAPP}.bat"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${REGKEY}"

  MessageBox MB_YESNO|MB_ICONQUESTION "Also delete your saved settings?" /SD IDYES IDNO +2
    RMDir /r "$APPDATA\${APP}"
    RMDir /r "$APPDATA\${OLDAPP}"
SectionEnd
