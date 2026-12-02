@echo off
setlocal EnableExtensions
chcp 65001 >nul
set "WROOT=C:\Wav2Lip"
set "REPO=%WROOT%\repo"
set "VENV=%WROOT%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "SFD=%REPO%\face_detection\detection\sfd\s3fd.pth"

echo ============================================================
echo HoneyVig - Install Wav2Lip under C:\Wav2Lip
echo ============================================================
echo.
echo NOTICE: upstream open-source Wav2Lip is restricted to personal,
echo research and non-commercial use. Do not use for monetized/client
echo output without written commercial permission from the rights holders.
echo.
choice /C YN /M "Continue only for personal/research/non-commercial testing"
if errorlevel 2 (
  echo Installation cancelled. Contact the rights holders or use a licensed model for commercial work.
  pause
  exit /b 0
)
if not exist "%WROOT%" mkdir "%WROOT%"

py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 is not installed. Trying Python Install Manager...
  py install 3.12
)
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 could not be installed automatically.
  echo Your Python 3.15 installation is separate and is not used for this Wav2Lip environment.
  echo Install the Windows Python 3.12.10 x64 installer from:
  echo https://www.python.org/downloads/release/python-31210/
  echo Or install Python Install Manager, then run: py install 3.12
  start "" "https://www.python.org/downloads/release/python-31210/"
  pause
  exit /b 1
)

if not exist "%REPO%\inference.py" (
  echo Downloading official Wav2Lip source from GitHub...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $root='C:\Wav2Lip'; $zip=Join-Path $root 'wav2lip-source.zip'; $tmp=Join-Path $root 'source'; Invoke-WebRequest -Uri 'https://github.com/Rudrabha/Wav2Lip/archive/refs/heads/master.zip' -OutFile $zip; if(Test-Path $tmp){Remove-Item $tmp -Recurse -Force}; Expand-Archive -Path $zip -DestinationPath $tmp -Force; New-Item -ItemType Directory -Force -Path (Join-Path $root 'repo') | Out-Null; Copy-Item (Join-Path $tmp 'Wav2Lip-master\*') (Join-Path $root 'repo') -Recurse -Force; Remove-Item $tmp -Recurse -Force; Remove-Item $zip -Force"
  if errorlevel 1 (
    echo Failed to download Wav2Lip source. Check internet access and retry.
    pause
    exit /b 1
  )
) else (
  echo Wav2Lip source already present. Skipping source download.
)

if not exist "%PY%" (
  echo Creating dedicated Python 3.12 environment...
  py -3.12 -m venv "%VENV%"
  if errorlevel 1 (echo Could not create the Wav2Lip virtual environment.& pause & exit /b 1)
)

echo Upgrading pip build tools...
"%PY%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 (echo pip upgrade failed.& pause & exit /b 1)

echo Installing PyTorch CPU and torchvision...
"%PY%" -m pip install torch==2.2.2 torchvision==0.17.2 --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 (echo PyTorch install failed. Review internet/proxy settings.& pause & exit /b 1)

echo Installing compatible Wav2Lip and desktop-app dependencies...
"%PY%" -m pip install -r "%~dp0wav2lip_compat_requirements.txt" requests beautifulsoup4 pyttsx3 pywin32
if errorlevel 1 (echo Python dependencies failed.& pause & exit /b 1)

if not exist "%SFD%" (
  echo Downloading the official SFD face-detection checkpoint...
  if not exist "%REPO%\face_detection\detection\sfd" mkdir "%REPO%\face_detection\detection\sfd"
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.adrianbulat.com/downloads/python-fan/s3fd-619a316812.pth' -OutFile '%SFD%'"
  if errorlevel 1 (
    echo SFD download failed. See CHECKPOINT_DOWNLOAD_GUIDE.txt for manual instructions.
    pause
    exit /b 1
  )
)

if not exist "%WROOT%\checkpoints" mkdir "%WROOT%\checkpoints"
if not exist "%WROOT%\work" mkdir "%WROOT%\work"
if not exist "C:\HoneyVig_TalkingVideos" mkdir "C:\HoneyVig_TalkingVideos"

echo Checking installed modules...
"%PY%" -c "import torch, cv2, librosa, numpy, pyttsx3, tkinter; print('Torch',torch.__version__,'CUDA',torch.cuda.is_available()); print('OpenCV',cv2.__version__); print('Librosa',librosa.__version__); print('Tkinter OK')"
if errorlevel 1 (echo Environment verification failed.& pause & exit /b 1)

echo.
echo ============================================================
echo INSTALLATION COMPLETE - CHECKPOINT STILL REQUIRED
echo ============================================================
echo Wav2Lip source and Python environment: %WROOT%
echo Python: %PY%
echo Face detector: %SFD%
where ffmpeg >nul 2>&1
if errorlevel 1 (echo WARNING: FFmpeg is not on PATH. Install a Windows FFmpeg build and add its bin folder to PATH. See README.md.) else (echo FFmpeg found on PATH.)
where ffprobe >nul 2>&1
if errorlevel 1 echo WARNING: ffprobe is not on PATH. It is normally supplied in the same FFmpeg bin folder.
echo.
echo Download wav2lip_gan.pth from the official checkpoint link in:
echo %~dp0CHECKPOINT_DOWNLOAD_GUIDE.txt
echo Save it as: %WROOT%\checkpoints\wav2lip_gan.pth
echo Then double-click RUN_STUDIO.bat in this project folder.
echo.
start "" "%~dp0CHECKPOINT_DOWNLOAD_GUIDE.txt"
pause
endlocal
