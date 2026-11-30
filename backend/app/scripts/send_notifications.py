import argparse
import os

import httpx

from app.database import SessionLocal
from app.services.notification_delivery_service import NotificationRelay, process_next_delivery


def main() -> None:
    parser = argparse.ArgumentParser(description="Bekleyen bildirimleri ve teslimat sonuçlarını işler.")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("--limit 1 ile 1000 arasında olmalıdır.")

    try:
        url = httpx.URL(os.getenv("NOTIFICATION_RELAY_URL", ""))
    except httpx.InvalidURL:
        parser.error("NOTIFICATION_RELAY_URL geçerli bir HTTPS adresi olmalıdır.")
    token = os.getenv("NOTIFICATION_RELAY_TOKEN", "").strip()
    if url.scheme != "https" or not url.host or url.userinfo or url.query or url.fragment or not token:
        parser.error("NOTIFICATION_RELAY_URL ve NOTIFICATION_RELAY_TOKEN ayarlanmalıdır.")

    with httpx.Client(
        base_url=url, headers={"Authorization": f"Bearer {token}"}, timeout=10.0, trust_env=False,
    ) as client:
        relay = NotificationRelay(client)
        handled = 0
        while handled < args.limit and process_next_delivery(SessionLocal, relay):
            handled += 1
    print(f"{handled} bildirim kuyruğu işlemi tamamlandı.")


if __name__ == "__main__":
    main()
