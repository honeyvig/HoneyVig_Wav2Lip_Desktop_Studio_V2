@echo off
cd /d "%~dp0"
echo HoneyVig desktop studio setup.
echo This installs Wav2Lip under C:\Wav2Lip and creates its own Python 3.12 environment.
echo The model checkpoint must be downloaded manually because it is a large external model file.
call install_wav2lip_c_drive.bat
