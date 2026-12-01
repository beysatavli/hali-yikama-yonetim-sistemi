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
MINIMUM_UPSTREAM_SQL_STEPS = 68
BASE_PRESENTATION_SQL_STEPS = 71
NOTIFICATIONS_SQL = APP_SQL_ROOT / "order_customer_notifications.sql"
CAMPAIGN_QUOTE_SQL = APP_SQL_ROOT / "campaign_quote_amount.sql"
VENDOR_REVIEW_MODERATION_SQL = APP_SQL_ROOT / "vendor_review_moderation.sql"
NOTIFICATION_DELIVERY_SQL = APP_SQL_ROOT / "notification_delivery.sql"
WORKFLOW_NOTIFICATIONS_SQL = APP_SQL_ROOT / "customer_workflow_notifications.sql"
PICKUP_COUNTS_SQL = APP_SQL_ROOT / "pickup_item_counts.sql"
CARPET_TEXTURE_SQL = APP_SQL_ROOT / "carpet_texture.sql"
STAIN_TREATMENT_SQL = APP_SQL_ROOT / "order_item_stain_treatment.sql"
VENDOR_FACILITY_LOCATIONS_SQL = APP_SQL_ROOT / "vendor_facility_locations.sql"
CARPET_PROFILE_MEDIA_SQL = APP_SQL_ROOT / "carpet_profiles_preorder_media.sql"
ORIGINAL_CARPET_PROFILE_MEDIA_SHA256 = "60650ca670ea8e38174caafd8af274ac19cc053efab8763bd46321be8143d0bb"
REVISED_CARPET_PROFILE_MEDIA_SHA256 = "59e0e169d761027cd3012b59b35718d085cef3e570bfe79da092e502a5831d80"


def schema_files():
    pattern = "[0-9][0-9]_*.sql"
    files = sorted(SQL_ROOT.glob(pattern))
    steps = [int(path.name[:2]) for path in files]
    if len(steps) < MINIMUM_UPSTREAM_SQL_STEPS or steps != list(range(1, len(steps) + 1)):
        raise RuntimeError(
            f"Gamze'nin en az SQL 01–{MINIMUM_UPSTREAM_SQL_STEPS} içeren sıralı dizinini BACKEND_SQL_DIR ile belirtin. "
            "Kurulum adımları backend/README.md dosyasındadır."
        )
    has_upstream_carpet_media = any(path.name.endswith("_carpet_profiles_preorder_media.sql") for path in files)
    return [
        *files[:BASE_PRESENTATION_SQL_STEPS],
        NOTIFICATIONS_SQL, CAMPAIGN_QUOTE_SQL, VENDOR_REVIEW_MODERATION_SQL,
        NOTIFICATION_DELIVERY_SQL, WORKFLOW_NOTIFICATIONS_SQL,
        *files[BASE_PRESENTATION_SQL_STEPS:],
        PICKUP_COUNTS_SQL, CARPET_TEXTURE_SQL, STAIN_TREATMENT_SQL, VENDOR_FACILITY_LOCATIONS_SQL,
        *([] if has_upstream_carpet_media else [CARPET_PROFILE_MEDIA_SQL]),
    ]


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
                # The revised backfill creates the same schema as the already-applied PR #66 script.
                equivalent_carpet_media = path == CARPET_PROFILE_MEDIA_SQL and (installed[0], digest) == (
                    ORIGINAL_CARPET_PROFILE_MEDIA_SHA256, REVISED_CARPET_PROFILE_MEDIA_SHA256,
                )
                if installed[0] != digest and not equivalent_carpet_media:
                    raise RuntimeError(f"Kurulu ilk kurulum SQL'i değişmiş: {path.name}. Demo verileri korunarak işlem durduruldu.")
                continue
            connection.execute(source.decode("utf-8"))
            connection.execute("INSERT INTO demo_schema_state (filename, sha256) VALUES (%s, %s)", (path.name, digest))
        print(f"Demo şeması hazır ({len(files)} adım). Kurulu adımlar atlandı.")
    seed_demo()


if __name__ == "__main__":
    bootstrap()
