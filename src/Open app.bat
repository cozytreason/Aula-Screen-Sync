@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if %errorlevel%==0 (start "" pyw "AULA Screen Sync.pyw") else (start "" pythonw "AULA Screen Sync.pyw")
