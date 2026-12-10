@echo off
setlocal
set CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" (
    echo [ERROR] .NET Framework 4.0 csc.exe not found at "%CSC%"
    exit /b 1
)

set ICON_ARG=
if exist "%~dp0..\dist\assets\voiceauth.ico" (
    set ICON_ARG=/win32icon:"%~dp0..\dist\assets\voiceauth.ico"
) else if exist "%~dp0..\voiceauth.ico" (
    set ICON_ARG=/win32icon:"%~dp0..\voiceauth.ico"
)

echo [INFO] Compiling desktop_app\VoiceAuth.exe...
"%CSC%" /nologo /target:winexe /platform:x64 /optimize+ ^
    /out:"%~dp0VoiceAuth.exe" ^
    /win32manifest:"%~dp0VoiceAuth.manifest" ^
    %ICON_ARG% ^
    /r:System.dll ^
    /r:System.Drawing.dll ^
    /r:System.Windows.Forms.dll ^
    /r:System.ServiceProcess.dll ^
    /r:System.Security.dll ^
    /r:System.Web.Extensions.dll ^
    "%~dp0VoiceAuthApp.cs"

if %ERRORLEVEL% neq 0 (
    echo [ERROR] Compilation of VoiceAuth.exe failed.
    exit /b 1
)

echo [SUCCESS] Built desktop_app\VoiceAuth.exe
exit /b 0
