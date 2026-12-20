@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Puente Claude - agente de la laptop (no cierres esta ventana)
call "%~dp0_python.bat" || exit /b 1
echo Freno de emergencia: lleva el mouse a una ESQUINA de esta pantalla.
%PY% agente_laptop.py
pause
