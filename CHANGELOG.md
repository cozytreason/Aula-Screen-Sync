# Changelog

## 1.8.1
- Fixed: syncing stopped for good whenever Windows showed an admin prompt ("Do you want to allow this app to make changes…"), the lock screen or Ctrl+Alt+Del. Windows hides those screens from all apps, so the sync now pauses: the keyboard keeps its last colours, the app shows *Paused*, and it carries on by itself once the prompt is gone.

## 1.8.0
- Removed the music visualizer added in 1.7 (Screen sync / Music visualizer switch, music effects, the sound listener and its packages). The app is back to screen sync only.
- Saved settings from 1.7 are converted automatically: a music lighting mode becomes *Per key*.
- Kept from 1.7: if the app ever crashes hard, a trace is written to `log.txt`; long status messages are shown in full in a pop-up.

## 1.6.0
- **Automatic memory saver.** If the app ever uses more than 100 MB (mostly on 4K and bigger screens), it switches by itself to capturing the screen in thin strips and restarts the capture library to free its full-size buffer. The picture is pixel-for-pixel identical. At 4K, memory drops from about 103 MB to about 48 MB, at the same frame rate. Screens up to 1440p never need it and work exactly as before.
- The app shows its current memory use under the keyboard preview, plus "(memory saver)" when it's on.

## 1.5.0
- **AULA F75 Max support (experimental)**, over the USB-C cable, using the live real-time command AULA's own driver streams. Full colour: every key gets its own colour, with no merging. Keyboards that share the F75 Max's USB IDs (e.g. the S75 Pro) are recognised and refused.

## 1.4.0
- **Renamed to AULA Screen Sync** (previously HERO68 Screen Sync). The installer replaces the old version and keeps your settings and Start with Windows choice.
- Fixed `Open app.bat`, which skipped the `pyw` launcher.

## 1.3.0
- **AULA F75 / F75 Pro support (experimental)**, through the 2.4 GHz receiver or Bluetooth, using the live "music mode" command. Not over the cable, because the F75's per-key cable command writes to flash memory.
- **Keyboard** setting with auto-detect. The preview redraws in each keyboard's layout.
- The HERO 68 HE's one-key calibration is now built in. Saved settings are converted, so the picture doesn't move.
- Fixed: stopping and starting the sync again gave "Something went wrong".

## 1.2.0
- Single instance: opening the app again brings the running window to the front.
- The tray icon tooltip shows whether it's syncing or stopped, plus the version.

## 1.1.0
- **Follow objects**: zooms in on the character or object that stands out (prefers moving things), stretching thin objects so their shape is visible.
- **Soft edges**: anti-aliasing for keys only partly covered by a shape.
- *Characters & sprites* preset.
- Standalone uninstaller.

## 1.0.0
- App window: live keyboard preview, sliders, presets, test pattern, snapshots.
- Close to tray, Start with Windows, Sync when app opens.
- Windows installer (installs Python if needed) and instructions guide.
- Colour pipeline:
  - main colour per key instead of averaging
  - vivid light colours and deeper colours for LEDs
  - black switches keys off, white dimmed
  - gap-free key tiles
  - correct rows on scaled displays
- Fixed the HERO 68 HE glitching on busy screens: frames now stay under the keyboard's one-byte size limit.
