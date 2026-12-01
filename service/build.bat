@echo off
rem ====================================================================
rem   Build script for Windows Voice Authentication Background Daemon
rem   Compiles VoiceAuthService.exe using native .NET Framework csc.exe
rem ====================================================================

setlocal
set CSC_PATH=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe

if not exist "%CSC_PATH%" (
    echo [ERROR] csc.exe compiler not found at %CSC_PATH%
    exit /b 1
)

echo [INFO] Compiling service\VoiceAuthService.exe...
"%CSC_PATH%" /nologo /target:exe /out:"%~dp0VoiceAuthService.exe" ^
    /r:System.ServiceProcess.dll ^
    /r:System.Configuration.Install.dll ^
    /r:System.Core.dll ^
    /r:System.dll ^
    /r:System.Security.dll ^
    "%~dp0NamedPipeServer.cs" ^
    "%~dp0AudioSessionCapture.cs" ^
    "%~dp0CredentialVault.cs" ^
    "%~dp0VoiceAuthService.cs"

if %ERRORLEVEL% equ 0 (
    echo [SUCCESS] Successfully compiled VoiceAuthService.exe
    for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do (
        echo %%P>"%~dp0python_path.txt"
        echo [INFO] Recorded Python runtime path to service\python_path.txt: %%P
    )
) else (
    echo [FAIL] Compilation failed with exit code %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)
endlocal
