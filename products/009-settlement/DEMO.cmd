@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Install requirements first. See release\RUN.md
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -B src\demo.py
if errorlevel 1 pause
