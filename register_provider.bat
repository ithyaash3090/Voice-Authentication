@echo off
rem ==============================================================================
rem   Windows Voice Authentication System - Credential Provider Registrar (Issue 16)
rem   Registers VoiceCredentialProvider.dll with Windows 11 LogonUI.
rem ==============================================================================

setlocal enabledelayedexpansion
set CLSID={B8A4620A-82E5-4C3D-88F4-44F4E25518D0}
set PROVIDER_NAME=Voice Authentication Credential Provider
set BASE_DIR=%~dp0
set INSTALL_DIR=%BASE_DIR:~0,-1%
set DLL_PATH=%BASE_DIR%credential_provider\VoiceCredentialProvider.dll

rem 1. Check for Administrative Privileges
net session >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Administrative privileges required.
    echo Please right-click this script and select "Run as administrator".
    exit /b 1
)

rem 2. Command Line Argument Handling
set ACTION=%1
if "%ACTION%"=="" set ACTION=/register

if /i "%ACTION%"=="/unregister" goto :UNREGISTER
if /i "%ACTION%"=="/status" goto :STATUS
if /i "%ACTION%"=="/register" goto :REGISTER

echo [ERROR] Unknown option: %ACTION%
echo Usage: register_provider.bat [/register ^| /unregister ^| /status]
exit /b 1

:REGISTER
echo ==============================================================================
echo Registering %PROVIDER_NAME% (%CLSID%)...
echo ==============================================================================

rem Always rebuild VoiceCredentialProvider.dll if mingw32-make is available so latest safety fixes apply
where mingw32-make >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [INFO] Building latest VoiceCredentialProvider.dll...
    pushd "%BASE_DIR%credential_provider"
    call mingw32-make all
    popd
)

rem Check DLL existence
if not exist "%DLL_PATH%" (
    echo [ERROR] Failed to locate or compile VoiceCredentialProvider.dll at %DLL_PATH%.
    exit /b 1
)

echo [INFO] Granting SYSTEM read/execute access and saving InstallDir...
icacls "%DLL_PATH%" /grant "NT AUTHORITY\SYSTEM":(RX) "BUILTIN\Users":(RX) "*S-1-1-0":(RX) >nul 2>&1
reg add "HKLM\SOFTWARE\VoiceAuthentication" /v "InstallDir" /t REG_SZ /d "%INSTALL_DIR%" /f >nul 2>&1
reg add "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\PasswordLess\Device" /v "DevicePasswordLessBuildVersion" /t REG_DWORD /d 0 /f >nul 2>&1

echo [INFO] Registering COM InprocServer32...
reg add "HKCR\CLSID\%CLSID%" /ve /t REG_SZ /d "%PROVIDER_NAME%" /f >nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to write HKCR CLSID key.
    exit /b %ERRORLEVEL%
)

reg add "HKCR\CLSID\%CLSID%\InprocServer32" /ve /t REG_SZ /d "%DLL_PATH%" /f >nul
reg add "HKCR\CLSID\%CLSID%\InprocServer32" /v "ThreadingModel" /t REG_SZ /d "Apartment" /f >nul

echo [INFO] Registering with Windows LogonUI Credential Providers Filter...
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\%CLSID%" /ve /t REG_SZ /d "%PROVIDER_NAME%" /f >nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to write HKLM Credential Providers key.
    exit /b %ERRORLEVEL%
)

echo [SUCCESS] %PROVIDER_NAME% registered successfully!
echo The Voice Recognition tile will now appear on your Windows 11 lock screen.
goto :END

:UNREGISTER
echo ==============================================================================
echo Unregistering %PROVIDER_NAME% (%CLSID%)...
echo ==============================================================================
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\%CLSID%" /f >nul 2>&1
reg delete "HKCR\CLSID\%CLSID%" /f >nul 2>&1
echo [SUCCESS] %PROVIDER_NAME% removed from Windows LogonUI.
goto :END

:STATUS
echo [INFO] Checking Windows Credential Provider registration...
reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Authentication\Credential Providers\%CLSID%" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [STATUS] %PROVIDER_NAME% is REGISTERED.
    reg query "HKCR\CLSID\%CLSID%\InprocServer32"
) else (
    echo [STATUS] %PROVIDER_NAME% is NOT registered.
)
goto :END

:END
endlocal
