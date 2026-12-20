@echo off
rem Se eleva a administrador si hace falta
net session >nul 2>&1 || (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs -Wait"
  exit /b
)
powershell -NoProfile -Command "Remove-NetFirewallRule -DisplayName 'Puente Claude' -ErrorAction SilentlyContinue; New-NetFirewallRule -DisplayName 'Puente Claude' -Direction Inbound -Protocol TCP -LocalPort 8766 -Profile Private -RemoteAddress LocalSubnet -Action Allow | Out-Null; Write-Host 'Firewall listo: puerto 8766 abierto solo para tu red Privada.'"
timeout /t 3 >nul
