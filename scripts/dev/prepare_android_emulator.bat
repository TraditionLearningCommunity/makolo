@echo off
setlocal EnableExtensions
rem Prepare Android separately from VS Code / Flutter. Never wipe or restart devices.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0prepare_android_emulator.ps1" %*
exit /b %ERRORLEVEL%
