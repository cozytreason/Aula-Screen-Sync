"""
Build the Windows installer and uninstaller.

    python installer/build.py

Needs NSIS (https://nsis.sourceforge.io) - `makensis` on your PATH, or NSIS
installed in its default Windows folder. Works on Windows and Linux.

What it does:
  1. stages the app (src/) and the user guide (docs/user-guide.html) into
     installer/build/
  2. runs makensis on setup.nsi and uninstaller.nsi
  3. puts a ready-to-upload release folder and zip in dist/:
       dist/AULA Screen Sync/
           AULA Screen Sync Setup.exe
           AULA Screen Sync Uninstaller.exe
           READ ME FIRST.txt
           Instructions/Start here.html
       dist/AULA Screen Sync.zip
"""

import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
INSTALLER = os.path.join(ROOT, "installer")
BUILD = os.path.join(INSTALLER, "build")
DIST = os.path.join(ROOT, "dist")
RELEASE = os.path.join(DIST, "AULA Screen Sync")

APP_FILES = ["aula_screen_sync.py", "AULA Screen Sync.pyw", "app.ico", "requirements.txt",
             "Test keyboard.bat", "Start screen sync.bat", "Open app.bat"]


def find_makensis():
    exe = shutil.which("makensis")
    if exe:
        return exe
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base and os.path.exists(os.path.join(base, "NSIS", "makensis.exe")):
            return os.path.join(base, "NSIS", "makensis.exe")
    sys.exit("makensis not found. Install NSIS from https://nsis.sourceforge.io and try again.")


def main():
    makensis = find_makensis()

    # 1. stage
    shutil.rmtree(BUILD, ignore_errors=True)
    os.makedirs(os.path.join(BUILD, "app"))
    os.makedirs(os.path.join(BUILD, "Instructions"))
    for f in APP_FILES:
        shutil.copy2(os.path.join(SRC, f), os.path.join(BUILD, "app", f))
    shutil.copy2(os.path.join(SRC, "app.ico"), os.path.join(BUILD, "app.ico"))
    shutil.copy2(os.path.join(ROOT, "docs", "user-guide.html"),
                 os.path.join(BUILD, "Instructions", "Start here.html"))
    for nsi in ("setup.nsi", "uninstaller.nsi"):
        shutil.copy2(os.path.join(INSTALLER, nsi), os.path.join(BUILD, nsi))

    # 2. compile
    for nsi in ("setup.nsi", "uninstaller.nsi"):
        print(f"Building {nsi} ...")
        subprocess.run([makensis, "-V2", nsi], cwd=BUILD, check=True)

    # 3. release folder + zip
    shutil.rmtree(RELEASE, ignore_errors=True)
    os.makedirs(os.path.join(RELEASE, "Instructions"))
    for exe in ("AULA Screen Sync Setup.exe", "AULA Screen Sync Uninstaller.exe"):
        shutil.move(os.path.join(BUILD, exe), os.path.join(RELEASE, exe))
    shutil.copy2(os.path.join(INSTALLER, "READ ME FIRST.txt"), RELEASE)
    shutil.copy2(os.path.join(ROOT, "docs", "user-guide.html"),
                 os.path.join(RELEASE, "Instructions", "Start here.html"))
    zip_path = os.path.join(DIST, "AULA Screen Sync.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for folder, _, files in os.walk(RELEASE):
            for f in files:
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, DIST))
    shutil.rmtree(BUILD, ignore_errors=True)
    print(f"\nDone:\n  {RELEASE}\n  {zip_path}")


if __name__ == "__main__":
    main()
