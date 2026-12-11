# Building the installer

The Windows installer and uninstaller are built with
[NSIS](https://nsis.sourceforge.io). You can build them on Windows or Linux.

## Steps

1. Install NSIS:
   - **Windows:** download it from nsis.sourceforge.io (it installs to `C:\Program Files (x86)\NSIS`)
   - **Debian/Ubuntu:** `sudo apt install nsis`
2. From the repository root, run:
   ```bash
   python installer/build.py
   ```
3. The output goes in `dist/` (which git ignores):
   ```
   dist/AULA Screen Sync/
       AULA Screen Sync Setup.exe
       AULA Screen Sync Uninstaller.exe
       READ ME FIRST.txt
       Instructions/Start here.html
   dist/AULA Screen Sync.zip        ← upload this to a GitHub Release
   ```

## Files here

| File | Purpose |
|---|---|
| `setup.nsi` | The installer: installs the app per user, finds or installs Python (via winget), installs packages, creates shortcuts and an Apps & features entry, and replaces an old "HERO68 Screen Sync" install |
| `uninstaller.nsi` | The standalone uninstaller (also cleans up old-name installs) |
| `build.py` | Stages `src/` and `docs/user-guide.html`, runs `makensis`, assembles `dist/` |
| `READ ME FIRST.txt` | The short plain-text guide shipped next to the installer |

## Releasing a new version

1. Update `APP_VERSION` in `src/AULA Screen Sync.pyw`, and `VERSION` / `VIProductVersion` in both `.nsi` files.
2. Add an entry to `CHANGELOG.md`.
3. Run `pytest`, then `python installer/build.py`.
4. On GitHub: **Releases → Draft a new release**, tag it (e.g. `v1.8.0`), and attach `dist/AULA Screen Sync.zip`.

The installer isn't code-signed, so Windows SmartScreen shows "Windows
protected your PC" until enough people have downloaded it. Signing needs a paid
code-signing certificate.
