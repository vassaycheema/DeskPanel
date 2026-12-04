"""
Desk Panel - PC side.

Run this on your Windows PC. The Desk Panel app on your phone connects to it
over your home Wi-Fi and shows one big button per entry in config.json.
Tap a button: the app opens if it's closed, and closes if it's open.

Only Python's standard library is used. Nothing else to install.
Edit config.json to change buttons; changes apply within a couple of seconds.
"""

import hmac
import json
import os
import random
import socket
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = 8790
HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.json"

DEFAULT_CONFIG = {
    "pin": "",  # filled with a random 6-digit PIN on first run
    "buttons": [
        {"name": "Chrome", "icon": "🌐", "open": "chrome", "process": "chrome.exe"},
        {"name": "DaVinci Resolve", "icon": "🎬",
         "open": "C:\\Program Files\\Blackmagic Design\\DaVinci Resolve\\Resolve.exe",
         "process": "Resolve.exe"},
        {"name": "WhatsApp", "icon": "💬", "open": "whatsapp:", "process": "WhatsApp.exe"},
        {"name": "Notepad", "icon": "📝", "open": "notepad", "process": "notepad.exe"},
        {"name": "Calculator", "icon": "🧮", "open": "calc", "process": "CalculatorApp.exe"},
    ],
}


# ---------- config ----------

def load_config():
    if not CONFIG.exists():
        cfg = json.loads(json.dumps(DEFAULT_CONFIG))
        cfg["pin"] = f"{random.SystemRandom().randint(0, 999999):06d}"
        save_config(cfg)
        return cfg
    with CONFIG.open(encoding="utf-8") as f:
        cfg = json.load(f)
    if not str(cfg.get("pin", "")).strip():
        cfg["pin"] = f"{random.SystemRandom().randint(0, 999999):06d}"
        save_config(cfg)
    return cfg


def save_config(cfg):
    with CONFIG.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


# ---------- apps ----------

def running_processes():
    """Lower-case names of every running program, e.g. {'chrome.exe', ...}."""
    if os.name != "nt":
        return set()
    try:
        out = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except Exception:
        return set()
    names = set()
    for line in out.splitlines():
        if line.startswith('"'):
            names.add(line.split('","', 1)[0].strip('"').lower())
    return names


def open_app(target):
    if os.name == "nt":
        os.startfile(target)  # works for program paths, names like "chrome", and links like "whatsapp:"
    else:
        subprocess.Popen(["xdg-open", target])


def close_app(process):
    if os.name == "nt":
        # Polite close first (like clicking X), so apps can save their work.
        subprocess.run(["taskkill", "/IM", process], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def toggle(button):
    proc = button.get("process", "").lower()
    if proc and proc in running_processes():
        close_app(button["process"])
        return "closed"
    open_app(button["open"])
    return "opened"


# ---------- web server ----------

PAGE = """<!doctype html>
<html><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, user-scalable=no">
<title>Desk Panel</title>
<style>
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; user-select: none; }
  html, body { margin: 0; height: 100%; background: #0E0F12; color: #E8EAED;
               font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  #grid { display: grid; gap: 14px; padding: 18px;
          grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); }
  .key { position: relative; aspect-ratio: 1; border-radius: 22px; background: #1A1C22;
         border: 2px solid #2A2D35; display: flex; flex-direction: column;
         align-items: center; justify-content: center; gap: 8px; cursor: pointer;
         transition: transform .08s, border-color .2s, background .2s; }
  .key:active { transform: scale(.94); }
  .key.on { border-color: #3DDC84; background: #16261D; }
  .icon { font-size: 46px; line-height: 1; }
  .name { font-size: 15px; text-align: center; padding: 0 8px; }
  .dot { position: absolute; top: 12px; right: 12px; width: 10px; height: 10px;
         border-radius: 50%; background: #3A3D45; }
  .on .dot { background: #3DDC84; }
  .busy { opacity: .5; }
  #gear { position: fixed; bottom: 14px; right: 14px; width: 44px; height: 44px; border-radius: 50%;
          background: #1A1C22; border: 1px solid #2A2D35; color: #9AA0A6; font-size: 22px;
          display: flex; align-items: center; justify-content: center; }
  #msg { position: fixed; left: 50%; bottom: 20px; transform: translateX(-50%); background: #2A2D35;
         padding: 10px 18px; border-radius: 12px; font-size: 14px; opacity: 0; transition: opacity .2s; }
  #msg.show { opacity: 1; }
</style></head>
<body>
<div id="grid"></div>
<div id="gear" onclick="settings()">&#9881;</div>
<div id="msg"></div>
<script>
const pin = new URLSearchParams(location.search).get("pin") || "";
const grid = document.getElementById("grid");
let keys = [];

function settings() { if (window.DeskPanelApp) DeskPanelApp.openSettings(); }

function toast(t) {
  const m = document.getElementById("msg");
  m.textContent = t; m.classList.add("show");
  clearTimeout(toast.t); toast.t = setTimeout(() => m.classList.remove("show"), 1600);
}

function render(state) {
  if (keys.length !== state.length) {
    grid.innerHTML = "";
    keys = state.map((b, i) => {
      const k = document.createElement("div");
      k.className = "key";
      k.innerHTML = '<div class="dot"></div><div class="icon"></div><div class="name"></div>';
      k.onclick = () => tap(i, k);
      grid.appendChild(k);
      return k;
    });
  }
  state.forEach((b, i) => {
    const k = keys[i];
    k.querySelector(".icon").textContent = b.icon || "⬜";
    k.querySelector(".name").textContent = b.name;
    k.classList.toggle("on", b.running);
  });
}

async function refresh() {
  try {
    const r = await fetch("/api/state?pin=" + encodeURIComponent(pin), { cache: "no-store" });
    if (r.ok) render(await r.json());
  } catch (e) {}
}

async function tap(i, k) {
  if (navigator.vibrate) navigator.vibrate(25);
  k.classList.add("busy");
  try {
    const r = await fetch("/api/tap?pin=" + encodeURIComponent(pin) + "&i=" + i, { method: "POST" });
    const j = await r.json();
    toast(j.message || "Done");
  } catch (e) { toast("Couldn't reach the PC"); }
  k.classList.remove("busy");
  setTimeout(refresh, 700);
  setTimeout(refresh, 2000);
}

refresh();
setInterval(refresh, 2000);
</script>
</body></html>
"""

WRONG_PIN_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{margin:0;height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;
background:#0E0F12;color:#E8EAED;font-family:system-ui,sans-serif;text-align:center;padding:24px}
button{margin-top:20px;padding:14px 28px;border:0;border-radius:12px;background:#3DDC84;color:#0E0F12;font-size:16px}</style>
</head><body><h2>Wrong PIN</h2><p>Check the PIN shown in the Desk Panel window on your PC.</p>
<button onclick="window.DeskPanelApp && DeskPanelApp.openSettings()">Open settings</button></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # keep the window quiet

    def _send(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _auth(self, cfg, query):
        given = query.get("pin", [""])[0]
        return hmac.compare_digest(given.encode(), str(cfg["pin"]).encode())

    def do_GET(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        cfg = load_config()
        if url.path == "/":
            if self._auth(cfg, query):
                self._send(200, PAGE, "text/html; charset=utf-8")
            else:
                self._send(403, WRONG_PIN_PAGE, "text/html; charset=utf-8")
        elif url.path == "/api/state":
            if not self._auth(cfg, query):
                return self._json(403, {"error": "wrong pin"})
            running = running_processes()
            state = [{
                "name": b.get("name", "?"),
                "icon": b.get("icon", ""),
                "running": b.get("process", "").lower() in running,
            } for b in cfg.get("buttons", [])]
            self._json(200, state)
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        url = urlparse(self.path)
        query = parse_qs(url.query)
        cfg = load_config()
        if url.path != "/api/tap":
            return self._send(404, "Not found", "text/plain")
        if not self._auth(cfg, query):
            return self._json(403, {"message": "Wrong PIN"})
        try:
            index = int(query.get("i", ["-1"])[0])
            if index < 0:
                raise IndexError
            button = cfg["buttons"][index]
        except (ValueError, IndexError, KeyError):
            return self._json(400, {"message": "Unknown button"})
        try:
            result = toggle(button)
            self._json(200, {"message": f"{button['name']} {result}"})
        except Exception as e:
            self._json(500, {"message": f"Couldn't open {button.get('name', '?')}: {e}"})


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))  # picks the Wi-Fi/LAN address; no data is sent
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    cfg = load_config()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("=" * 46)
    print("  Desk Panel is running")
    print(f"  PC address:  {lan_ip()}")
    print(f"  PIN:         {cfg['pin']}")
    print("  Type these into the Desk Panel app on your phone.")
    print("  Edit config.json in this folder to change buttons.")
    print("  Close this window to stop Desk Panel.")
    print("=" * 46)
    sys.stdout.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
