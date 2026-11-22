"""İlk kurulum SQL'lerini yalnızca ayrı demo veritabanına uygular."""
import hashlib
import os
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from app.database import DATABASE_URL
from app.scripts.seed_demo import require_demo_database, seed_demo


BACKEND_ROOT = Path(__file__).resolve().parents[2]
SQL_ROOT = Path(os.getenv("BACKEND_SQL_DIR", BACKEND_ROOT.parent / "database"))
APP_SQL_ROOT = BACKEND_ROOT / "sql"
SCHEMA_STEPS = 61


def schema_files():
    pattern = "[0-9][0-9]_*.sql"
    files = sorted(SQL_ROOT.glob(pattern)) + sorted(APP_SQL_ROOT.glob(pattern))
    if [int(path.name[:2]) for path in files] != list(range(1, SCHEMA_STEPS + 1)):
        raise RuntimeError(
            f"Demo için sıralı 01–{SCHEMA_STEPS} SQL dosyaları gerekiyor. "
            "Gamze'nin SQL 01–60 dizinini BACKEND_SQL_DIR ile belirtin. "
            "Kurulum adımları backend/README.md dosyasındadır."
        )
    return files


def bootstrap():
    require_demo_database()
    files = schema_files()
    url = make_url(DATABASE_URL).set(drivername="postgresql")
    with psycopg.connect(url.set(database="postgres").render_as_string(hide_password=False), autocommit=True) as admin:
        if admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (url.database,)).fetchone() is None:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(url.database)))
    with psycopg.connect(url.render_as_string(hide_password=False), autocommit=True) as connection:
        has_journal = connection.execute("SELECT to_regclass('public.demo_schema_state')").fetchone()[0]
        has_users = connection.execute("SELECT to_regclass('public.users')").fetchone()[0]
        if has_users and not has_journal:
            raise RuntimeError("Bu veritabanı demo kurulum günlüğü içermiyor; mevcut şemaya otomatik kurulum yapılmadı.")
        connection.execute("CREATE TABLE IF NOT EXISTS demo_schema_state (filename TEXT PRIMARY KEY, sha256 TEXT NOT NULL)")
        for path in files:
            source = path.read_bytes()
            digest = hashlib.sha256(source).hexdigest()
            installed = connection.execute("SELECT sha256 FROM demo_schema_state WHERE filename = %s", (path.name,)).fetchone()
            if installed:
                if installed[0] != digest:
                    raise RuntimeError(f"Kurulu ilk kurulum SQL'i değişmiş: {path.name}. Demo verileri korunarak işlem durduruldu.")
                continue
            connection.execute(source.decode("utf-8"))
            connection.execute("INSERT INTO demo_schema_state (filename, sha256) VALUES (%s, %s)", (path.name, digest))
        print(f"Demo SQL 01–{SCHEMA_STEPS} hazır; kurulu adımlar yeniden çalıştırılmadı.")
    seed_demo()


if __name__ == "__main__":
    bootstrap()
