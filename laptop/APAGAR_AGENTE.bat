@echo off
rem Cierra el agente si quedo corriendo en segundo plano
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*agente_laptop.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host ('Agente cerrado (PID ' + $_.ProcessId + ')') }"
timeout /t 3 >nul
