@echo off
cd /d "%~dp0"
title AULA Screen Sync - close this window to stop
where py >nul 2>nul
if %errorlevel%==0 (py aula_screen_sync.py ) else (python aula_screen_sync.py )
