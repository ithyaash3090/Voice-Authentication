@echo off
rem ==============================================================================
rem   Windows 11 Voice Authentication - Guided One-Shot Installer
rem   Installs dependencies, downloads offline ONNX/Vosk weights, launches
rem   enrollment + DPAPI password vault setup, and activates Lock Screen logon.
rem ==============================================================================

setlocal enabledelayedexpansion
set BASE_DIR=%~dp0

echo ==============================================================================
echo   WINDOWS 11 OFFLINE VOICE AUTHENTICATION - COMPLETE SETUP
echo ==============================================================================
echo.

rem 1. Verify Python 3.10+
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python 3.10+ (64-bit) was not found on PATH.
    echo Please install Python from https://www.python.org/downloads/ and check "Add Python to PATH".
    exit /b 1
)

rem 2. Verify Administrator privileges for service & Credential Provider registration
net session >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Please right-click install_win11.bat and choose "Run as administrator".
    exit /b 1
)

echo [1/5] Installing Python audio and offline ONNX/Vosk dependencies...
python -m pip install -r "%BASE_DIR%core_engine\requirements.txt" -r "%BASE_DIR%enrollment_app\requirements.txt"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed installing Python dependencies.
    exit /b 1
)

echo.
echo [2/5] Downloading and verifying offline AI weights (~125 MB)...
python "%BASE_DIR%download_models.py"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed downloading offline models.
    exit /b 1
)

echo.
echo [3/5] Launching Voiceprint Enrollment Wizard...
echo       Record 3 consistent takes of your chosen passphrase, then close the window.
python "%BASE_DIR%enrollment_app\app.py"
if not exist "%BASE_DIR%user_voiceprint.dat" (
    echo [ERROR] user_voiceprint.dat was not created. Complete enrollment before continuing.
    exit /b 1
)

echo.
echo [4/5] Encrypting your Windows account password in the hardware-bound DPAPI Vault...
python "%BASE_DIR%scripts\store_credential.py"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed storing credentials in DPAPI Vault.
    exit /b 1
)

echo.
echo [5/5] Installing Background Service & Registering Windows 11 Lock Screen Provider...
call "%BASE_DIR%install_service.bat"
if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%

call "%BASE_DIR%register_provider.bat"
if %ERRORLEVEL% neq 0 exit /b %ERRORLEVEL%

echo.
echo ==============================================================================
echo   INSTALLATION COMPLETE!
echo   Press Win + L, click "Sign-in options", and select the Microphone icon.
echo   Wait for the 2-tone chime and "MIC OPEN - Speak NOW" prompt.
echo ==============================================================================
endlocal
