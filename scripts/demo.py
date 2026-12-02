#!/usr/bin/env python3
"""macOS/Linux: ayrı PostgreSQL, API ve müşteri, firma, admin arayüzleri."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".demo"
PGDATA = STATE / "postgres"
DB_PORT, API_PORT, FIRM_PORT, CUSTOMER_PORT = 55484, 8000, 5183, 8082
ADMIN_PORT = 5184
API_URL = f"http://127.0.0.1:{API_PORT}"
FIRM_URL = f"http://127.0.0.1:{FIRM_PORT}"
CUSTOMER_URL = f"http://127.0.0.1:{CUSTOMER_PORT}"
ADMIN_URL = f"http://127.0.0.1:{ADMIN_PORT}"
PYTHON = ROOT / ".venv/bin/python"


def run(args, *, cwd=ROOT, env=None):
    print("→", shlex.join(map(str, args)), flush=True)
    subprocess.run(list(map(str, args)), cwd=cwd, env=env, check=True)


def require_tools():
    missing = [name for name in ("initdb", "pg_ctl", "npm", "flutter") if not shutil.which(name)]
    if missing:
        raise RuntimeError("Gerekli araçlar bulunamadı: " + ", ".join(missing) + ". docs/demo.md dosyasındaki ön koşulları kurun.")


def environment():
    STATE.mkdir(exist_ok=True)
    config_path = STATE / "config.json"
    if not config_path.exists():
        config_path.write_text(json.dumps({"jwt_secret": secrets.token_urlsafe(48)}))
        config_path.chmod(0o600)
    config = json.loads(config_path.read_text())
    env = os.environ.copy()
    env.update(DEMO_MODE="1", DEMO_DB_PORT=str(DB_PORT),
               DATABASE_URL=f"postgresql+psycopg://demo_user@127.0.0.1:{DB_PORT}/hali_yikama_demo",
               JWT_SECRET_KEY=config["jwt_secret"], CORS_ORIGINS=f"{FIRM_URL},{CUSTOMER_URL},{ADMIN_URL}",
               VITE_API_URL=API_URL, VITE_CUSTOMER_URL=CUSTOMER_URL,
               BACKEND_SQL_DIR=str(ROOT / "database"), MEDIA_ROOT=str(STATE / "media"),
               CARPET_ANALYSIS_URL="", CARPET_ANALYSIS_TOKEN="", NOTIFICATION_RELAY_URL="")
    return env


def port_available(port):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try: sock.bind(("127.0.0.1", port)); return True
        except OSError: return False


def own_process(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        command = subprocess.check_output(["ps", "-p", str(pid), "-o", "command="], text=True).strip()
        return str(ROOT) in command and any(name in command for name in ("uvicorn", "http.server"))
    except subprocess.CalledProcessError:
        return False


def process_ids():
    try: return json.loads((STATE / "pids.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError): return {}


def show_status():
    pids = process_ids()
    for name, url in (("api", API_URL + "/docs"), ("firma", FIRM_URL), ("musteri", CUSTOMER_URL), ("admin", ADMIN_URL)):
        print(f"{name}: {'çalışıyor' if own_process(pids.get(name, 0)) else 'kapalı'} — {url}")


def stop():
    stopped = []
    for name, pid in process_ids().items():
        if own_process(pid):
            os.kill(pid, signal.SIGTERM)
            stopped.append(pid)
            print(f"{name} durduruldu.")
    deadline = time.monotonic() + 10
    while any(own_process(pid) for pid in stopped):
        if time.monotonic() >= deadline:
            raise RuntimeError("Demo servisleri henüz kapanmadı. Günlükleri kontrol edip stop komutunu tekrar çalıştırın.")
        time.sleep(.1)
    if (STATE / "pids.json").exists():
        (STATE / "pids.json").write_text("{}")
    if (PGDATA / "PG_VERSION").exists() and shutil.which("pg_ctl"):
        status = subprocess.run(["pg_ctl", "-D", str(PGDATA), "status"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if status.returncode == 0: run(["pg_ctl", "-D", PGDATA, "stop", "-m", "fast"])
    print("Demo kayıtları .demo/ altında korundu.")


def dependencies(env):
    if not PYTHON.exists(): run([sys.executable, "-m", "venv", ROOT / ".venv"])
    check = subprocess.run([str(PYTHON), "-c", "import fastapi, sqlalchemy, psycopg, jwt, pwdlib, dotenv, PIL, python_multipart, qrcode"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if check.returncode: run([PYTHON, "-m", "pip", "install", "-r", ROOT / "backend/requirements.txt"])
    for panel in (ROOT / "firma-panel", ROOT / "admin-panel"):
        installed = panel / "node_modules/.package-lock.json"
        if not installed.exists() or max((panel / "package.json").stat().st_mtime, (panel / "package-lock.json").stat().st_mtime) > installed.stat().st_mtime:
            run(["npm", "ci"], cwd=panel, env=env)
    frontend = ROOT / "frontend"
    packages = frontend / ".dart_tool/package_config.json"
    if not packages.exists() or max((frontend / "pubspec.yaml").stat().st_mtime, (frontend / "pubspec.lock").stat().st_mtime) > packages.stat().st_mtime:
        run(["flutter", "pub", "get"], cwd=frontend, env=env)


def source_digest(paths):
    digest = hashlib.sha256(API_URL.encode())
    for root in paths:
        for path in sorted(root.rglob("*") if root.is_dir() else [root]):
            if path.is_file(): digest.update(str(path.relative_to(ROOT)).encode()); digest.update(path.read_bytes())
    return digest.hexdigest()


def builds(env, force=False):
    marker = STATE / "builds.json"
    previous = json.loads(marker.read_text()) if marker.exists() else {}
    frontend = ROOT / "frontend"
    current = {
        "musteri": source_digest([frontend / "lib", frontend / "web", frontend / "assets",
                                  frontend / "pubspec.yaml", frontend / "pubspec.lock"]),
    }
    for name, panel in (("firma", ROOT / "firma-panel"), ("admin", ROOT / "admin-panel")):
        current[name] = source_digest([panel / "src", panel / "package-lock.json",
                                       panel / "vite.config.ts", panel / "index.html"])
        if force or previous.get(name) != current[name] or not (panel / "dist/index.html").exists():
            run(["npm", "run", "build"], cwd=panel, env=env)
    if force or previous.get("musteri") != current["musteri"] or not (frontend / "build/web/index.html").exists():
        run(
            ["flutter", "build", "web", "--release", "--no-web-resources-cdn", f"--dart-define=API_BASE_URL={API_URL}"],
            cwd=frontend,
            env=env,
        )
    marker.write_text(json.dumps(current))


def database(env):
    if not (PGDATA / "PG_VERSION").exists():
        run(["initdb", "-D", PGDATA, "-A", "trust", "-U", "demo_user", "--no-locale", "-E", "UTF8"])
    status = subprocess.run(["pg_ctl", "-D", str(PGDATA), "status"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if status.returncode:
        if not port_available(DB_PORT): raise RuntimeError(f"{DB_PORT} portu başka süreçte kullanılıyor; mevcut sürece dokunulmadı.")
        run(["pg_ctl", "-D", PGDATA, "-l", STATE / "postgres.log", "-o", f"-p {DB_PORT} -k {shlex.quote(str(STATE))} -h 127.0.0.1", "start"])
    run([PYTHON, "-m", "app.scripts.bootstrap_demo"], cwd=ROOT / "backend", env=env)


def launch(name, args, cwd, env, pids):
    with (STATE / f"{name}.log").open("ab") as log:
        process = subprocess.Popen(list(map(str, args)), cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    pids[name] = process.pid
    (STATE / "pids.json").write_text(json.dumps(pids))


def ready(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        try:
            with opener.open(url, timeout=2) as response:
                if response.status == 200: return
        except OSError: time.sleep(.2)
    raise RuntimeError(f"Servis hazır olmadı: {url}. .demo/ günlüklerini kontrol edin.")


def start(force=False):
    require_tools()
    pids = process_ids()
    running = [name for name, pid in pids.items() if own_process(pid)]
    if set(running) == {"api", "firma", "musteri", "admin"}:
        print("Demo zaten çalışıyor. Kod değiştiyse önce stop, sonra start kullanın."); show_status(); return
    if running: raise RuntimeError("Demo kısmen çalışıyor. Önce python3 scripts/demo.py stop çalıştırın.")
    for port in (API_PORT, FIRM_PORT, CUSTOMER_PORT, ADMIN_PORT):
        if not port_available(port): raise RuntimeError(f"{port} portu kullanımda; mevcut sürece dokunulmadı.")
    env = environment()
    dependencies(env)
    builds(env, force)
    database(env)
    pids = {}
    try:
        launch("api", [PYTHON, "-m", "uvicorn", "app.main:app", "--app-dir", ROOT / "backend", "--host", "127.0.0.1", "--port", API_PORT], ROOT / "backend", env, pids)
        ready(API_URL + "/api/health")
        launch("firma", [PYTHON, "-m", "http.server", FIRM_PORT, "--bind", "127.0.0.1", "--directory", ROOT / "firma-panel/dist"], ROOT, env, pids)
        launch("musteri", [PYTHON, "-m", "http.server", CUSTOMER_PORT, "--bind", "127.0.0.1", "--directory", ROOT / "frontend/build/web"], ROOT, env, pids)
        launch("admin", [PYTHON, "-m", "http.server", ADMIN_PORT, "--bind", "127.0.0.1", "--directory", ROOT / "admin-panel/dist"], ROOT, env, pids)
        ready(FIRM_URL); ready(CUSTOMER_URL); ready(ADMIN_URL)
    except Exception:
        stop(); raise
    print("\nDemo 0.1 hazır. Parola: Demo12345!\nMüşteri: 5552000001 · Firma: 5552000002 · Kurye: 5552000003 · Admin: 5552000099")
    show_status()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("start", "stop", "status"), nargs="?", default="start")
    parser.add_argument("--rebuild", action="store_true", help="Kaynaklar değişmemiş olsa da arayüzleri yeniden derle")
    args = parser.parse_args()
    try:
        STATE.mkdir(exist_ok=True)
        with (STATE / "launcher.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise RuntimeError("Başka bir demo komutu çalışıyor. Bitmesini bekleyin.") from error
            if args.command == "start": start(args.rebuild)
            elif args.command == "stop": stop()
            else: show_status()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Demo başlatılamadı: {error}", file=sys.stderr); sys.exit(1)
