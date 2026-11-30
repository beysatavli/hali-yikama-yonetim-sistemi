import argparse

from app.database import SessionLocal
from app.services.carpet_maintenance_reminder_service import emit_due_reminders


def main() -> None:
    parser = argparse.ArgumentParser(description="Zamanı gelen halı bakım hatırlatmalarını işler.")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("--limit 1 ile 1000 arasında olmalıdır.")

    with SessionLocal() as session:
        count = emit_due_reminders(session, limit=args.limit)
    print(f"{count} halı bakım hatırlatması oluşturuldu.")


if __name__ == "__main__":
    main()
