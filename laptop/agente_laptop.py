# -*- coding: utf-8 -*-
"""
Agente de la laptop - Puente Claude (PC <-> Laptop)

Servidor HTTP chiquito que deja que el conector de la PC:
  - corra comandos (PowerShell / cmd)
  - tome capturas de pantalla
  - haga clics, escriba, presione teclas y haga scroll
  - liste, lea y escriba archivos (para pasar archivos entre compus)

Seguridad:
  - Toda peticion necesita la clave (TOKEN) guardada en agente.env
  - Solo acepta conexiones desde IPs privadas (tu red de casa) o de la misma compu
  - El puerto solo se abre en el firewall para redes "Privadas" y tu subred local

Freno de emergencia: lleva el mouse a una ESQUINA de la pantalla de la laptop
y cualquier accion de mouse/teclado en curso se cancela (failsafe de pyautogui).
"""
import base64
import ctypes
import hmac
import io
import ipaddress
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Coordenadas reales (sin escalado de Windows) para que captura y clics coincidan
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import mss  # noqa: E402
import pyautogui  # noqa: E402
import pyperclip  # noqa: E402
from PIL import Image  # noqa: E402

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05

BASE = Path(__file__).resolve().parent
ENV = BASE / "agente.env"
LOG = BASE / "agente.log"
PUERTO = 8766
MAX_SALIDA = 100_000          # caracteres maximos de salida de un comando
MAX_BLOQUE = 8 * 1024 * 1024  # 8 MB por bloque al pasar archivos


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass


def cargar_config():
    cfg = {}
    if ENV.exists():
        for linea in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                cfg[k.strip()] = v.strip()
    if not cfg.get("TOKEN"):
        cfg["TOKEN"] = secrets.token_urlsafe(32)
        ENV.write_text(
            "# Clave del Puente Claude. NO la compartas ni la subas a internet.\n"
            f"TOKEN={cfg['TOKEN']}\n",
            encoding="utf-8",
        )
    return cfg


CFG = cargar_config()
TOKEN = CFG["TOKEN"]


def ip_permitida(ip):
    try:
        d = ipaddress.ip_address(ip)
        return d.is_private or d.is_loopback
    except ValueError:
        return False


# ---------------------------------------------------------------- acciones

def a_ping(_):
    w, h = pyautogui.size()
    return {"ok": True, "equipo": socket.gethostname(), "pantalla": [w, h],
            "usuario": os.environ.get("USERNAME", "")}


def a_comando(p):
    cmd = p.get("comando", "")
    if not cmd:
        raise ValueError("Falta 'comando'")
    timeout = int(p.get("timeout", 60))
    carpeta = p.get("carpeta") or str(Path.home())
    if p.get("shell", "powershell") == "cmd":
        args = ["cmd", "/c", cmd]
    else:
        args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + cmd]
    log(f"COMANDO: {cmd[:300]}")
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout, cwd=carpeta,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = r.stdout.decode("utf-8", "replace")
        err = r.stderr.decode("utf-8", "replace")
        return {"codigo": r.returncode, "salida": out[-MAX_SALIDA:],
                "errores": err[-MAX_SALIDA:], "recortado": len(out) > MAX_SALIDA}
    except subprocess.TimeoutExpired:
        return {"codigo": None, "salida": "", "errores": f"Se paso del tiempo ({timeout}s)"}


def a_captura(p):
    escala = float(p.get("escala", 0.5))
    escala = min(max(escala, 0.1), 1.0)
    with mss.mss() as s:
        mon = s.monitors[int(p.get("monitor", 1))]
        shot = s.grab(mon)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    w, h = img.size
    if escala < 1.0:
        img = img.resize((max(1, int(w * escala)), max(1, int(h * escala))), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=75)
    return {"imagen_b64": base64.b64encode(buf.getvalue()).decode(), "formato": "jpeg",
            "ancho_real": w, "alto_real": h, "escala": escala,
            "origen": [mon["left"], mon["top"]]}


def a_clic(p):
    x, y = int(p["x"]), int(p["y"])
    boton = p.get("boton", "left")
    clics = int(p.get("clics", 1))
    pyautogui.click(x=x, y=y, clicks=clics, interval=0.08, button=boton)
    log(f"CLIC {boton} x{clics} en {x},{y}")
    return {"ok": True}


def a_mover(p):
    pyautogui.moveTo(int(p["x"]), int(p["y"]), duration=0.15)
    return {"ok": True}


def a_arrastrar(p):
    pyautogui.moveTo(int(p["x1"]), int(p["y1"]))
    pyautogui.dragTo(int(p["x2"]), int(p["y2"]), duration=0.4, button="left")
    return {"ok": True}


def a_escribir(p):
    texto = p.get("texto", "")
    if texto.isascii():
        pyautogui.write(texto, interval=0.01)
    else:
        # acentos, enie, emojis: se pegan con el portapapeles
        anterior = None
        try:
            anterior = pyperclip.paste()
        except Exception:
            pass
        pyperclip.copy(texto)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.2)
        if anterior is not None:
            try:
                pyperclip.copy(anterior)
            except Exception:
                pass
    log(f"ESCRIBIR {len(texto)} caracteres")
    return {"ok": True}


def a_tecla(p):
    combo = [k.strip().lower() for k in p.get("combo", "").split("+") if k.strip()]
    if not combo:
        raise ValueError("Falta 'combo' (ej. ctrl+c, enter, alt+tab)")
    veces = int(p.get("veces", 1))
    for _ in range(veces):
        pyautogui.hotkey(*combo)
    log(f"TECLA {'+'.join(combo)} x{veces}")
    return {"ok": True}


def a_scroll(p):
    if "x" in p and "y" in p:
        pyautogui.moveTo(int(p["x"]), int(p["y"]))
    pyautogui.scroll(int(p.get("cantidad", -5)) * 100)
    return {"ok": True}


def a_listar(p):
    ruta = Path(os.path.expandvars(os.path.expanduser(p.get("ruta", "~"))))
    if not ruta.exists():
        raise FileNotFoundError(f"No existe: {ruta}")
    items = []
    for e in sorted(ruta.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:2000]:
        try:
            st = e.stat()
            items.append({"nombre": e.name, "tipo": "carpeta" if e.is_dir() else "archivo",
                          "tamano": st.st_size if e.is_file() else None,
                          "modificado": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))})
        except OSError:
            items.append({"nombre": e.name, "tipo": "?"})
    return {"ruta": str(ruta), "elementos": items}


def a_leer(p):
    ruta = Path(os.path.expandvars(os.path.expanduser(p["ruta"])))
    inicio = int(p.get("inicio", 0))
    cantidad = min(int(p.get("cantidad", MAX_BLOQUE)), MAX_BLOQUE)
    total = ruta.stat().st_size
    with open(ruta, "rb") as f:
        f.seek(inicio)
        datos = f.read(cantidad)
    return {"ruta": str(ruta), "total": total, "inicio": inicio,
            "datos_b64": base64.b64encode(datos).decode(), "fin": inicio + len(datos) >= total}


def a_escribir_archivo(p):
    ruta = Path(os.path.expandvars(os.path.expanduser(p["ruta"])))
    anexar = bool(p.get("anexar", False))
    if ruta.exists() and not anexar and not p.get("sobrescribir", False):
        raise FileExistsError(f"Ya existe {ruta}. Usa sobrescribir=true si de verdad quieres reemplazarlo.")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = base64.b64decode(p.get("datos_b64", ""))
    with open(ruta, "ab" if anexar else "wb") as f:
        f.write(datos)
    if not anexar:
        log(f"ARCHIVO escrito: {ruta}")
    return {"ok": True, "ruta": str(ruta), "tamano": ruta.stat().st_size}


ACCIONES = {
    "/ping": a_ping, "/comando": a_comando, "/captura": a_captura, "/clic": a_clic,
    "/mover": a_mover, "/arrastrar": a_arrastrar, "/escribir": a_escribir,
    "/tecla": a_tecla, "/scroll": a_scroll, "/listar": a_listar, "/leer": a_leer,
    "/escribir_archivo": a_escribir_archivo,
}


class Manejador(BaseHTTPRequestHandler):
    server_version = "PuenteClaude/1.0"

    def log_message(self, *args):
        pass

    def _responder(self, codigo, cuerpo):
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self):
        ip = self.client_address[0]
        if not ip_permitida(ip):
            log(f"RECHAZADO (ip externa) {ip}")
            return self._responder(403, {"error": "Solo red local"})
        clave = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(clave.encode(), TOKEN.encode()):
            log(f"RECHAZADO (clave mala) {ip}")
            time.sleep(1)
            return self._responder(401, {"error": "Clave incorrecta"})
        accion = ACCIONES.get(self.path)
        if not accion:
            return self._responder(404, {"error": f"Accion desconocida: {self.path}"})
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if largo > 16 * 1024 * 1024:
                return self._responder(413, {"error": "Peticion muy grande"})
            p = json.loads(self.rfile.read(largo) or b"{}")
            return self._responder(200, accion(p))
        except pyautogui.FailSafeException:
            return self._responder(409, {"error": "Freno de emergencia: el mouse esta en una esquina de la laptop."})
        except Exception as e:  # noqa: BLE001
            return self._responder(400, {"error": f"{type(e).__name__}: {e}"})


def main():
    if "--clave" in sys.argv:
        print(TOKEN)
        return
    srv = ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador)
    log(f"Agente iniciado en puerto {PUERTO} ({socket.gethostname()})")
    print(f"Puente Claude - agente de la laptop escuchando en el puerto {PUERTO}. Ctrl+C para cerrar.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
