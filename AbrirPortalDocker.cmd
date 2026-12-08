@echo off
setlocal
title Abrir PortalPedidos
if /i "%~1"=="/inicio" goto inicio
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0docker\Abrir-Portal.ps1"
set "resultado=%errorlevel%"
if not "%resultado%"=="0" pause
exit /b %resultado%

:inicio
if not exist "%LOCALAPPDATA%\PortalPedidos" mkdir "%LOCALAPPDATA%\PortalPedidos"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0docker\Abrir-Portal.ps1" -InicioWindows >"%LOCALAPPDATA%\PortalPedidos\inicio.log" 2>&1
exit /b %errorlevel%
