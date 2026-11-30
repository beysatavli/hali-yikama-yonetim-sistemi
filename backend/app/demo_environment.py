import os

from sqlalchemy.engine import URL


def is_demo_database(url: URL) -> bool:
    return (
        os.getenv("DEMO_MODE") == "1"
        and url.drivername.startswith("postgresql")
        and url.host in {"127.0.0.1", "localhost"}
        and str(url.port) == os.getenv("DEMO_DB_PORT", "55440")
        and url.database == "hali_yikama_demo"
        and not url.query
    )
