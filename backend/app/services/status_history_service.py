from sqlalchemy import BigInteger, DateTime, String, column, select, table
from sqlalchemy.orm import Session


order_status_history = table(
    "order_status_history",
    column("id", BigInteger), column("order_id", BigInteger),
    column("old_status", String), column("new_status", String),
    column("changed_at", DateTime(timezone=True)),
)
payment_status_history = table(
    "payment_status_history",
    column("id", BigInteger), column("payment_id", BigInteger),
    column("old_status", String), column("new_status", String),
    column("changed_at", DateTime(timezone=True)),
)
refund_status_history = table(
    "refund_status_history",
    column("id", BigInteger), column("refund_id", BigInteger),
    column("old_status", String), column("new_status", String),
    column("changed_at", DateTime(timezone=True)),
)
payout_status_history = table(
    "vendor_payout_status_history",
    column("id", BigInteger), column("payout_id", BigInteger),
    column("old_status", String), column("new_status", String),
    column("changed_at", DateTime(timezone=True)),
)
vendor_payouts = table("vendor_payouts", column("id", BigInteger))


def status_history_page(session: Session, parent_id: int, parent_key, *, offset: int, limit: int):
    history = parent_key.table
    rows = session.execute(
        select(history.c.id, history.c.old_status, history.c.new_status, history.c.changed_at)
        .where(parent_key == parent_id).order_by(history.c.changed_at.desc(), history.c.id.desc())
        .offset(offset).limit(limit + 1)
    ).mappings().all()
    return {"items": rows[:limit], "offset": offset, "limit": limit, "has_more": len(rows) > limit}
