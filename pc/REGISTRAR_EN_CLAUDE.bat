@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_python.bat" || exit /b 1
%PY% configurar_pc.py --solo-registrar
pause
