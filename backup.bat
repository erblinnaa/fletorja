@echo off
rem Backup i databazes te dosja backups\. Rikthimi: shiko README.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" scripts\backup.py
exit /b %errorlevel%
