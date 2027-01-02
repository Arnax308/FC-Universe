"""Launcher: builds the pages when they changed, opens the app and runs the backend that serves it.

``--dev`` runs the Vite dev server instead (pages update while you edit them), ``--no-browser``
leaves the browser alone.
"""

import json
import mimetypes
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Set console encoding to UTF-8 on Windows
if sys.platform == "win32":
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleCP(65001)
        kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass
    sys.stdout.reconfigure(encoding="utf-8")
# Print progress immediately even when output is redirected to a file
sys.stdout.reconfigure(line_buffering=True)

ROOT = Path(__file__).parent.resolve()
BACKEND_SRC = ROOT / "backend" / "src"
FRONTEND = ROOT / "frontend"
DIST = FRONTEND / "dist"
CRESTS = BACKEND_SRC / "fc_universe" / "data" / "image_cache" / "clubs"
NPM = "npm.cmd" if sys.platform == "win32" else "npm"

APP_PORT = 5173
DEV_BACKEND_PORT = 8000  # only with --dev, where the dev server has the app's port
APP_URL = f"http://localhost:{APP_PORT}"


# ---------------------------------------------------------------------- frontend

def newest_change(*paths: Path) -> float:
    return max((p.stat().st_mtime for path in paths for p in (path, *path.rglob("*")) if p.exists()), default=0)


def install_frontend_packages() -> None:
    """Install them when missing, or when package.json changed since the last time."""
    installed = FRONTEND / "node_modules" / ".package-lock.json"
    if installed.exists() and installed.stat().st_mtime >= (FRONTEND / "package.json").stat().st_mtime:
        return
    print("📦 Installing frontend packages (npm install)...")
    subprocess.run([NPM, "install", "--no-audit", "--no-fund"], cwd=FRONTEND, check=True)


def build_frontend() -> None:
    """Build the pages if they changed since the last build, which is only after an update."""
    stamp = DIST / ".built"  # dated to when the build began, so edits made meanwhile still count
    changed = newest_change(FRONTEND / "src", FRONTEND / "public", *(
        FRONTEND / f for f in ("index.html", "package.json", "vite.config.js", "tailwind.config.js", "postcss.config.js")))
    if stamp.exists() and stamp.stat().st_mtime >= changed:
        return
    if not shutil.which(NPM):
        sys.exit("[error] Node.js was not found. Install it from https://nodejs.org and try again.")
    began = time.time()
    try:
        install_frontend_packages()
        print("🔨 Preparing the pages (only after an update)...")
        subprocess.run([NPM, "run", "build", "--", "--logLevel", "error"], cwd=FRONTEND, check=True)
    except subprocess.CalledProcessError:
        sys.exit("[error] The pages could not be built. The messages above say why.")
    stamp.touch()
    os.utime(stamp, (began, began))


# ---------------------------------------------------------------------- the app

def already_running() -> bool:
    try:
        with urllib.request.urlopen(f"{APP_URL}/api/health", timeout=3) as answer:
            return json.load(answer).get("service") == "fc-universe-api"
    except Exception:
        return False


def listen() -> list[socket.socket]:
    """Take the app's port. Browsers try IPv6 first for "localhost", so listen on both."""
    sockets = []
    for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        s = socket.socket(family, socket.SOCK_STREAM)
        if sys.platform == "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((address, APP_PORT))
            s.listen(100)
        except OSError:
            s.close()
            if family == socket.AF_INET:
                raise
            continue  # a computer without IPv6
        sockets.append(s)
    return sockets


class Doorman:
    """Hands out the pages while the backend is still loading, which takes a few seconds.

    The loading screen is up straight away that way. Questions for the backend wait at the door and
    are sent on to the same address as soon as it is ready to answer there itself.
    """

    def __init__(self, sockets: list[socket.socket]):
        ready = self.ready = threading.Event()

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args):
                super().__init__(*args, directory=str(DIST))

            def do_GET(self):
                path = self.path.split("?")[0]
                crest = re.fullmatch(r"/api/images/club/(\d+)", path)
                if crest and (CRESTS / f"{crest[1]}.png").is_file():  # for the loading screen
                    self.directory, self.path = str(CRESTS), f"/{crest[1]}.png"
                elif path.startswith("/api/"):
                    ready.wait()
                    self.send_response(307)
                    self.send_header("Location", self.path)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                elif not Path(self.translate_path(path)).is_file():
                    self.path = "/index.html"  # one page that shows every address
                super().do_GET()

            def end_headers(self):
                self.send_header("Cache-Control", "no-cache")
                super().end_headers()

            def log_message(self, *args):
                pass

        self.servers = []
        for s in sockets:
            server = ThreadingHTTPServer(s.getsockname()[:2], Handler, bind_and_activate=False)
            server.socket.close()
            server.socket = s
            server.daemon_threads = True
            server.handle_error = lambda *_: None  # a tab closed while it was loading
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            self.servers.append(server)

    def leave(self) -> None:
        for server in self.servers:
            server.shutdown()  # stops answering; the sockets stay open for the backend
        self.ready.set()


def run_app() -> None:
    try:
        sockets = listen()
    except OSError:
        if already_running():
            print(f"⚽ FC Universe is already running, so here it is: {APP_URL}")
            print("   (After an update, close its window first and start it again.)")
            if "--no-browser" not in sys.argv:
                webbrowser.open(APP_URL)
            time.sleep(4)  # long enough to read
            return
        sys.exit(f"[error] Port {APP_PORT} is in use by another program. Close it and try again.")

    threading.Thread(target=platform.uname, daemon=True).start()  # slow on Windows and SQLAlchemy asks for it
    mimetypes.add_type("text/javascript", ".js")  # some Windows programs register it as plain text
    build_frontend()
    doorman = Doorman(sockets)
    print("🚀 Starting FC Universe...")
    if "--no-browser" not in sys.argv:
        webbrowser.open(APP_URL)

    os.chdir(BACKEND_SRC)
    sys.path.insert(0, str(BACKEND_SRC))
    import uvicorn
    from fc_universe.main import app

    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False))
    print(f"\n🎉 FC Universe is running at {APP_URL}")
    print("   Your saves are synced in the background — new or updated careers appear within a minute.")
    print("   Close this window or press Ctrl+C to stop.\n")
    doorman.leave()
    try:
        server.run(sockets=sockets)
    except KeyboardInterrupt:
        pass
    print("👋 Goodbye!")


# ---------------------------------------------------------------------- development

def run_dev() -> None:
    """The backend and the Vite dev server side by side."""
    install_frontend_packages()
    servers = {
        "Backend": subprocess.Popen([sys.executable, "-m", "uvicorn", "fc_universe.main:app", "--host", "127.0.0.1",
                                     "--port", str(DEV_BACKEND_PORT)], cwd=BACKEND_SRC),
        "Frontend": subprocess.Popen([NPM, "run", "dev", "--", "--port", str(APP_PORT), "--strictPort",
                                      *([] if "--no-browser" in sys.argv else ["--open"])], cwd=FRONTEND),
    }
    try:
        while all(p.poll() is None for p in servers.values()):
            time.sleep(1)
        sys.exit("⚠️ " + " and ".join(n for n, p in servers.items() if p.poll() is not None) + " stopped.")
    except KeyboardInterrupt:
        print("👋 Goodbye!")
    finally:
        for p in servers.values():
            if p.poll() is not None:
                continue
            if sys.platform == "win32":  # /T also stops what it started (node)
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            else:
                p.terminate()


if __name__ == "__main__":
    run_dev() if "--dev" in sys.argv else run_app()
