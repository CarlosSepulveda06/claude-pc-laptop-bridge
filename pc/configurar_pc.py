# -*- coding: utf-8 -*-
"""Configura el conector en la PC: guarda la clave, prueba la laptop y lo registra en Claude Desktop."""
import getpass
import json
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
ENV = BASE / "conector.env"
PUERTO = 8766


def probar(host, token):
    req = urllib.request.Request(f"http://{host}:{PUERTO}/ping", data=b"{}", method="POST",
                                 headers={"Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read().decode("utf-8"))


def rutas_config_claude():
    rutas = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        rutas.append(Path(appdata) / "Claude")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        for paquete in (Path(local) / "Packages").glob("Claude_*"):
            rutas.append(paquete / "LocalCache" / "Roaming" / "Claude")
        # Ubicacion nueva de Claude Desktop (Microsoft Store): %LOCALAPPDATA%\Claude-Data\<paquete>
        for datos in (Path(local) / "Claude-Data").glob("*"):
            if (datos / "claude_desktop_config.json").exists():
                rutas.append(datos)
    return rutas  # se registra en todas: Claude normal y Claude de Microsoft Store


def registrar_en_claude():
    script = str(BASE / "conector_laptop.py")
    entrada = {"command": sys.executable, "args": [script]}
    for carpeta in rutas_config_claude():
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo = carpeta / "claude_desktop_config.json"
        datos = {}
        if archivo.exists():
            respaldo = archivo.with_name(f"claude_desktop_config.respaldo-{time.strftime('%Y%m%d-%H%M%S')}.json")
            shutil.copy2(archivo, respaldo)
            print(f"  Respaldo de tu configuracion: {respaldo.name}")
            try:
                datos = json.loads(archivo.read_text(encoding="utf-8") or "{}")
            except json.JSONDecodeError:
                print(f"  OJO: {archivo} tiene un formato raro. No lo toque; revisalo con Claude.")
                continue
        datos.setdefault("mcpServers", {})["laptop"] = entrada
        archivo.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  Registrado en: {archivo}")


def main():
    print("=== Puente Claude: configurar la PC ===\n")
    print("Pega la CLAVE que te dio la laptop (en la laptop corre VER_CLAVE.bat;")
    print("con Mouse sin bordes puedes copiarla alla y pegarla aqui con clic derecho).")
    token = getpass.getpass("Clave (no se ve al pegar, es normal): ").strip()
    if not token:
        print("No pegaste nada. Cancelado.")
        return 1
    nombre = input("Nombre de la laptop [Laptop-De-Sepulveda]: ").strip() or "Laptop-De-Sepulveda"
    ip = input("IP de la laptop (opcional, Enter para saltar): ").strip()

    print("\nProbando conexion con la laptop...")
    ok_host = None
    for host in [h for h in (nombre, ip) if h]:
        try:
            r = probar(host, token)
            print(f"  Conectado a {r.get('equipo')} via {host}. Pantalla {r.get('pantalla')}")
            ok_host = host
            break
        except Exception as e:  # noqa: BLE001
            print(f"  No respondio {host}: {e}")
    if not ok_host:
        print("\n  No conecto, pero guardo la configuracion igual. Revisa que en la laptop")
        print("  este abierto INICIAR_AGENTE.bat y que las dos compus esten en red Privada.")

    ENV.write_text(
        "# Configuracion del Puente Claude. NO compartas este archivo (tiene tu clave).\n"
        f"TOKEN={token}\nLAPTOP_NOMBRE={nombre}\nLAPTOP_IP={ip}\nPUERTO={PUERTO}\n",
        encoding="utf-8")
    print(f"\nGuardado: {ENV.name}")

    print("\nRegistrando el conector en Claude Desktop...")
    registrar_en_claude()
    print("\nListo. CIERRA Claude por completo (tambien desde el icono junto al reloj) y vuelve a abrirlo.")
    return 0


if __name__ == "__main__":
    if "--solo-registrar" in sys.argv:
        print("Registrando el conector en Claude Desktop...")
        registrar_en_claude()
        print("\nListo. CIERRA Claude por completo (clic derecho al icono junto al reloj -> Salir) y abrelo de nuevo.")
        sys.exit(0)
    sys.exit(main())
