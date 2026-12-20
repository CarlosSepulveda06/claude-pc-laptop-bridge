# Claude PC ↔ Laptop Bridge (Puente Claude)

Deja que **Claude Desktop** en una PC con Windows use **otra compu de tu red de casa** (una laptop): correr comandos, ver su pantalla, dar clics, escribir y pasar archivos en los dos sentidos.

> *English summary:* a tiny LAN agent (`laptop/`) plus a local MCP server (`pc/`) that lets Claude Desktop on one Windows PC run commands, take screenshots, click/type and transfer files on a second Windows machine on the same home network. Token-authenticated, private-network only.

## Cómo funciona

```
Claude (chat)  ──►  Claude Desktop en la PC  ──►  conector_laptop.py (MCP, stdio)
                                                        │  HTTP + clave, solo red local
                                                        ▼
                                               agente_laptop.py en la laptop
                                         (comandos · captura · mouse/teclado · archivos)
```

### Herramientas que obtiene Claude

| Herramienta | Qué hace |
|---|---|
| `laptop_estado` | Revisa que la laptop esté conectada |
| `laptop_comando` | Corre PowerShell o cmd |
| `laptop_captura` | Captura de pantalla |
| `laptop_clic`, `laptop_mover`, `laptop_arrastrar`, `laptop_scroll` | Mouse |
| `laptop_escribir`, `laptop_tecla` | Teclado (acepta acentos y ñ) |
| `laptop_listar`, `laptop_leer_texto` | Ver carpetas y archivos |
| `enviar_a_laptop`, `traer_de_laptop` | Pasar archivos (por bloques, sin límite práctico) |

## Requisitos

- Dos compus con **Windows 10/11** en la **misma red**, configurada como **Privada**
- **Python 3.10+** (el instalador de la PC lo instala con `winget` si falta)
- **Claude Desktop** en la PC

## Instalación

### 1. Laptop (la que se va a controlar)
1. Copia la carpeta `laptop/`.
2. Abre `INSTALAR_LAPTOP.bat`. Instala `mss`, `pyautogui`, `pillow` y `pyperclip`, genera la clave, abre el puerto **8766** solo para redes privadas (pide permiso de administrador) y opcionalmente lo deja arrancando con Windows.
3. Abre `INICIAR_AGENTE.bat`.
4. Abre `VER_CLAVE.bat`: copia la clave al portapapeles.

### 2. PC (donde corre Claude Desktop)
1. Deja la carpeta `pc/` en un lugar fijo.
2. Abre `INSTALAR_PC.bat` y pega la clave cuando la pida.
3. Sal de Claude por completo (ícono junto al reloj → Salir) y ábrelo de nuevo.
4. En **Configuración → Aplicación de escritorio → Extensiones → Servidores MCP locales** debe aparecer **laptop**.

> **Claude de Microsoft Store:** la app puede leer su configuración desde `%LOCALAPPDATA%\Claude-Data\<paquete>\` en vez de `%APPDATA%\Claude\`. `configurar_pc.py` registra el conector en todas las ubicaciones conocidas y saca respaldo antes. Si moviste la carpeta `pc/`, corre `REGISTRAR_EN_CLAUDE.bat`.

## Seguridad

- Cada petición lleva una **clave aleatoria** (`agente.env` en la laptop, `conector.env` en la PC). Están en `.gitignore`: **nunca las subas**.
- El agente **rechaza IPs públicas** y el firewall solo abre el puerto a tu **subred local** en perfil **Privado**.
- Es básicamente un acceso remoto completo a la laptop: úsalo solo en redes en las que confíes.
- **Freno de emergencia:** lleva el mouse a una **esquina** de la pantalla de la laptop y se cancelan las acciones de mouse/teclado.
- Las ventanas de administrador (UAC) no se pueden aprobar a distancia, a propósito.
- Lo que hace el agente queda registrado en `agente.log`.

¿Se filtró la clave? Borra `agente.env`, corre `INSTALAR_LAPTOP.bat` y luego `CONFIGURAR_PC.bat` con la nueva.

## Solución de problemas

| Síntoma | Solución |
|---|---|
| `401 Unauthorized` | La clave de la PC no coincide: copia la de `agente.env` (laptop) a `conector.env` (PC) |
| `No pude conectar con la laptop` | Laptop prendida, agente abierto, misma red, red en **Privada** |
| "No se han agregado servidores" en Claude | Corre `REGISTRAR_EN_CLAUDE.bat` y reinicia Claude por completo |
| El antivirus bloquea `INSTALAR_PC.bat` | Falso positivo por usar `winget`; revisa el archivo y restáuralo |

## Estructura

```
laptop/   agente_laptop.py + instaladores (.bat)
pc/       conector_laptop.py (servidor MCP) + configurar_pc.py + instaladores (.bat)
```
