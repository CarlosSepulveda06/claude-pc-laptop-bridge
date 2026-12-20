@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0_python.bat" || exit /b 1
%PY% agente_laptop.py --clave | clip
echo.
echo  Tu clave ya quedo COPIADA en el portapapeles.
echo  Con Mouse sin bordes pasala a la PC y pegala en CONFIGURAR (clic derecho = pegar).
echo  No la mandes por chat, correo ni la subas a ningun lado.
echo.
pause
