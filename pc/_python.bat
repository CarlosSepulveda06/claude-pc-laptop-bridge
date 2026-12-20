@echo off
rem Detecta Python (lanzador py o python) y deja PY y PYW listos
set "PY="
set "PYW="
where py >nul 2>nul && (set "PY=py -3" & set "PYW=pyw -3")
if not defined PY (where python >nul 2>nul && (set "PY=python" & set "PYW=pythonw"))
if not defined PY (
  echo.
  echo  No encontre Python. Instalalo con:  winget install -e --id Python.Python.3.12 --scope user
  echo  Luego cierra esta ventana y vuelve a correr el instalador.
  pause
  exit /b 1
)
%PY% --version >nul 2>nul || (
  echo  Python no responde bien. Instala Python 3.12 desde python.org o con winget y reintenta.
  pause
  exit /b 1
)
exit /b 0
