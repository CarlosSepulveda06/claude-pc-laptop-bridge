@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Puente Claude - Instalar en la laptop
echo ==============================================
echo   Puente Claude - instalar el agente (LAPTOP)
echo ==============================================
call "%~dp0_python.bat" || exit /b 1
echo.
echo [1/4] Instalando librerias...
%PY% -m pip install --upgrade --quiet mss pyautogui pillow pyperclip || (echo Fallo pip & pause & exit /b 1)
echo.
echo [2/4] Generando tu clave privada...
%PY% agente_laptop.py --clave >nul
echo      Guardada en agente.env (no la compartas).
echo.
echo [3/4] Abriendo el puerto en el firewall (solo red Privada de tu casa).
echo      Windows te va a pedir permiso de administrador: dale SI.
call "%~dp0ABRIR_FIREWALL.bat"
echo.
echo [4/4] Arranque automatico al prender la laptop
choice /c SN /m "Quieres que el agente se abra solo al iniciar Windows"
if errorlevel 2 goto sinauto
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
(
  echo @echo off
  echo cd /d "%~dp0"
  echo start "" %PYW% "%~dp0agente_laptop.py"
) > "%STARTUP%\Puente Claude agente.bat"
echo      Listo: se abrira solo (en segundo plano) al iniciar sesion.
:sinauto
echo.
echo ==============================================
echo  LISTO. Ahora:
echo   1) Abre INICIAR_AGENTE.bat (dejalo abierto)
echo   2) Abre VER_CLAVE.bat y copia la clave
echo   3) En la PC corre INSTALAR_PC.bat y pega la clave
echo ==============================================
pause
