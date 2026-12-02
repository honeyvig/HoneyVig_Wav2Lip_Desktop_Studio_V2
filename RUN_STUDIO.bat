@echo off
setlocal
cd /d "%~dp0"
set "PY=C:\Wav2Lip\.venv\Scripts\python.exe"
if exist "%PY%" goto runstudio
where python >nul 2>&1
if errorlevel 1 (
  echo Python not found. Install Python 3.10 or run install_wav2lip_c_drive.bat.
  pause
  exit /b 1
)
set "PY=python"
:runstudio
"%PY%" -c "import tkinter,requests,bs4,pyttsx3" >nul 2>&1
if errorlevel 1 (
  echo Required desktop application libraries are missing.
  "%PY%" -m pip install -r app_requirements.txt
  if errorlevel 1 (pause & exit /b 1)
)
"%PY%" app.py
if errorlevel 1 (
  echo.
  echo The app stopped with an error. Review the message above and README.md.
  pause
)
endlocal
