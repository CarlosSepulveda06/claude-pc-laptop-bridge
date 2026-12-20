@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Puente Claude - Instalar en la PC
echo ==============================================
echo   Puente Claude - instalar el conector (PC)
echo ==============================================
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if defined PY (%PY% --version >nul 2>nul || set "PY=")
if not defined PY (
  echo.
  echo  No hay Python en la PC. Lo instalo ahora con winget...
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  echo.
  echo  Python instalado. CIERRA esta ventana y vuelve a abrir INSTALAR_PC.bat
  pause
  exit /b 0
)
echo.
echo [1/2] Instalando librerias...
%PY% -m pip install --upgrade --quiet "mcp>=1.10,<2" || (echo Fallo pip & pause & exit /b 1)
echo.
echo [2/2] Configurando...
%PY% configurar_pc.py
pause
