# -*- coding: utf-8 -*-
"""
Conector de la PC - Puente Claude (PC <-> Laptop)

Servidor MCP local que corre en la PC y le da a Claude herramientas para
usar la laptop a traves del agente (agente_laptop.py) en tu red de casa.
Claude Desktop lo arranca solo; no hay que abrirlo a mano.
"""
import base64
import json
import os
import socket
import urllib.error
import urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP, Image

BASE = Path(__file__).resolve().parent
ENV = BASE / "conector.env"
BLOQUE = 6 * 1024 * 1024  # 6 MB por envio


def cargar_config():
    cfg = {}
    if ENV.exists():
        for linea in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in linea and not linea.strip().startswith("#"):
                k, v = linea.split("=", 1)
                cfg[k.strip()] = v.strip()
    return cfg


CFG = cargar_config()
PUERTO = int(CFG.get("PUERTO", 8766))
_host_ok = None


def _candidatos():
    hosts = []
    for clave in ("LAPTOP_NOMBRE", "LAPTOP_IP"):
        if CFG.get(clave):
            hosts.append(CFG[clave])
    return hosts


def llamar(ruta, datos=None, timeout=90):
    """Manda una peticion al agente de la laptop (prueba nombre y luego IP)."""
    global _host_ok
    if not CFG.get("TOKEN"):
        raise RuntimeError("Falta la clave en conector.env. Corre CONFIGURAR_PC.bat.")
    cuerpo = json.dumps(datos or {}).encode("utf-8")
    hosts = ([_host_ok] if _host_ok else []) + [h for h in _candidatos() if h != _host_ok]
    ultimo_error = None
    for host in hosts:
        req = urllib.request.Request(
            f"http://{host}:{PUERTO}{ruta}", data=cuerpo, method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {CFG['TOKEN']}"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                _host_ok = host
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode("utf-8")).get("error", str(e))
            except Exception:
                msg = str(e)
            raise RuntimeError(f"La laptop respondio con error: {msg}") from None
        except (urllib.error.URLError, socket.timeout, OSError) as e:
            ultimo_error = e
            continue
    raise RuntimeError(
        "No pude conectar con la laptop. Revisa que este prendida, en la misma red, "
        f"con el agente abierto (INICIAR_AGENTE.bat). Detalle: {ultimo_error}")


mcp = FastMCP("laptop")


@mcp.tool()
def laptop_estado() -> str:
    """Revisa si la laptop de Carlos (Laptop-De-Sepulveda) esta conectada. Devuelve nombre, usuario y tamano de pantalla."""
    return json.dumps(llamar("/ping", timeout=10), ensure_ascii=False)


@mcp.tool()
def laptop_comando(comando: str, timeout: int = 60, carpeta: str = "", usar_cmd: bool = False) -> str:
    """Corre un comando en la laptop (PowerShell por defecto; usar_cmd=True para cmd).
    Devuelve codigo de salida, salida y errores. 'carpeta' es el directorio de trabajo
    (por defecto la carpeta del usuario). Antes de borrar, mover o cambiar archivos o
    configuracion, pidele permiso a Carlos en el chat."""
    datos = {"comando": comando, "timeout": timeout, "shell": "cmd" if usar_cmd else "powershell"}
    if carpeta:
        datos["carpeta"] = carpeta
    return json.dumps(llamar("/comando", datos, timeout=timeout + 15), ensure_ascii=False)


@mcp.tool()
def laptop_captura(escala: float = 0.5) -> list:
    """Toma una captura de la pantalla de la laptop. 'escala' (0.1 a 1) reduce la imagen.
    IMPORTANTE: las coordenadas para laptop_clic/mover/scroll van en pixeles REALES de la
    pantalla: multiplica la posicion en la imagen por 1/escala."""
    r = llamar("/captura", {"escala": escala})
    nota = (f"Pantalla real {r['ancho_real']}x{r['alto_real']}, imagen a escala {r['escala']}. "
            f"Para hacer clic: x_real = x_imagen / {r['escala']}, y_real = y_imagen / {r['escala']}.")
    return [nota, Image(data=base64.b64decode(r["imagen_b64"]), format="jpeg")]


@mcp.tool()
def laptop_clic(x: int, y: int, boton: str = "left", clics: int = 1) -> str:
    """Hace clic en la laptop en (x, y) en pixeles reales de pantalla. boton: left/right/middle. clics: 1 o 2."""
    llamar("/clic", {"x": x, "y": y, "boton": boton, "clics": clics})
    return "ok"


@mcp.tool()
def laptop_mover(x: int, y: int) -> str:
    """Mueve el cursor de la laptop a (x, y) en pixeles reales, sin hacer clic."""
    llamar("/mover", {"x": x, "y": y})
    return "ok"


@mcp.tool()
def laptop_arrastrar(x1: int, y1: int, x2: int, y2: int) -> str:
    """Arrastra con el boton izquierdo desde (x1, y1) hasta (x2, y2) en la laptop."""
    llamar("/arrastrar", {"x1": x1, "y1": y1, "x2": x2, "y2": y2})
    return "ok"


@mcp.tool()
def laptop_escribir(texto: str) -> str:
    """Escribe texto en la laptop donde este el cursor (acepta acentos y enies)."""
    llamar("/escribir", {"texto": texto})
    return "ok"


@mcp.tool()
def laptop_tecla(combo: str, veces: int = 1) -> str:
    """Presiona una tecla o combinacion en la laptop. Ejemplos: 'enter', 'esc', 'tab',
    'ctrl+c', 'ctrl+shift+esc', 'alt+tab', 'win+d'. 'veces' repite la tecla."""
    llamar("/tecla", {"combo": combo, "veces": veces})
    return "ok"


@mcp.tool()
def laptop_scroll(cantidad: int = -5, x: int = -1, y: int = -1) -> str:
    """Hace scroll en la laptop. cantidad negativa = hacia abajo, positiva = hacia arriba.
    Si das x, y (pixeles reales) primero pone el mouse ahi."""
    datos = {"cantidad": cantidad}
    if x >= 0 and y >= 0:
        datos.update({"x": x, "y": y})
    llamar("/scroll", datos)
    return "ok"


@mcp.tool()
def laptop_listar(ruta: str = "~") -> str:
    """Lista una carpeta de la laptop. Acepta ~ y variables como %USERPROFILE%\\Desktop."""
    return json.dumps(llamar("/listar", {"ruta": ruta}), ensure_ascii=False)


@mcp.tool()
def laptop_leer_texto(ruta: str, max_kb: int = 200) -> str:
    """Lee un archivo de texto de la laptop (hasta max_kb kilobytes)."""
    r = llamar("/leer", {"ruta": ruta, "inicio": 0, "cantidad": max_kb * 1024})
    texto = base64.b64decode(r["datos_b64"]).decode("utf-8", "replace")
    if not r["fin"]:
        texto += f"\n\n[... recortado: el archivo pesa {r['total']} bytes]"
    return texto


@mcp.tool()
def enviar_a_laptop(ruta_pc: str, ruta_laptop: str, sobrescribir: bool = False) -> str:
    """Copia un archivo de la PC a la laptop. ruta_laptop es la ruta completa destino
    (ej. ~/Desktop/foto.jpg). No reemplaza archivos existentes salvo sobrescribir=True,
    y eso solo con permiso de Carlos."""
    origen = Path(os.path.expandvars(os.path.expanduser(ruta_pc)))
    total = origen.stat().st_size
    enviados = 0
    with open(origen, "rb") as f:
        primero = True
        while True:
            bloque = f.read(BLOQUE)
            if not bloque and not primero:
                break
            llamar("/escribir_archivo", {
                "ruta": ruta_laptop, "datos_b64": base64.b64encode(bloque).decode(),
                "anexar": not primero, "sobrescribir": sobrescribir}, timeout=180)
            enviados += len(bloque)
            primero = False
            if not bloque:
                break
    return f"Listo: {origen.name} ({total} bytes) copiado a la laptop en {ruta_laptop}"


@mcp.tool()
def traer_de_laptop(ruta_laptop: str, ruta_pc: str, sobrescribir: bool = False) -> str:
    """Copia un archivo de la laptop a la PC. No reemplaza archivos existentes en la PC
    salvo sobrescribir=True, y eso solo con permiso de Carlos."""
    destino = Path(os.path.expandvars(os.path.expanduser(ruta_pc)))
    if destino.exists() and not sobrescribir:
        raise RuntimeError(f"Ya existe {destino} en la PC. Usa sobrescribir=True si Carlos lo autoriza.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".parcial")
    inicio = 0
    with open(tmp, "wb") as f:
        while True:
            r = llamar("/leer", {"ruta": ruta_laptop, "inicio": inicio, "cantidad": BLOQUE}, timeout=180)
            datos = base64.b64decode(r["datos_b64"])
            f.write(datos)
            inicio += len(datos)
            if r["fin"] or not datos:
                break
    os.replace(tmp, destino)
    return f"Listo: copiado a la PC en {destino} ({inicio} bytes)"


if __name__ == "__main__":
    mcp.run()
