from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.customer_feedback import FeedbackPage
from app.schemas.finance import CommissionRead, PayoutRead, PayoutStatus


COMMISSIONS = text("""
    SELECT c.id, c.payment_id, c.order_id, c.vendor_id, v.company_name AS vendor_name,
           c.gross_amount, c.commission_rate, c.commission_amount, c.vendor_net_amount,
           c.currency, c.created_at
    FROM vendor_commissions AS c
    JOIN vendors AS v ON v.id = c.vendor_id
    JOIN payments AS p ON p.id = c.payment_id
    WHERE (CAST(:vendor_id AS bigint) IS NULL OR c.vendor_id = :vendor_id)
      AND p.status = 'succeeded' AND p.verified_at IS NOT NULL
      AND EXISTS (
          SELECT 1 FROM payment_events AS e
          WHERE e.payment_id = p.id AND e.provider = p.provider
            AND e.event_type = 'succeeded' AND e.status = 'processed' AND e.signature_verified
      )
    ORDER BY c.created_at DESC, c.id DESC
    LIMIT :max_rows OFFSET :offset
""")
PAYOUTS = text("""
    SELECT p.id, p.vendor_id, v.company_name AS vendor_name, p.amount, p.currency,
           p.status, p.provider, p.requested_at, p.paid_at
    FROM vendor_payouts AS p
    JOIN vendors AS v ON v.id = p.vendor_id
    WHERE (CAST(:vendor_id AS bigint) IS NULL OR p.vendor_id = :vendor_id)
      AND (CAST(:status AS varchar) IS NULL OR p.status = :status)
    ORDER BY p.created_at DESC, p.id DESC
    LIMIT :max_rows OFFSET :offset
""")


def list_commissions(session: Session, *, vendor_id: int | None, offset: int, limit: int) -> FeedbackPage[CommissionRead]:
    rows = session.execute(COMMISSIONS, {
        "vendor_id": vendor_id, "max_rows": limit + 1, "offset": offset,
    }).mappings().all()
    return FeedbackPage[CommissionRead](items=rows[:limit], has_more=len(rows) > limit)


def list_payouts(
    session: Session, *, vendor_id: int | None, status: PayoutStatus | None, offset: int, limit: int,
) -> FeedbackPage[PayoutRead]:
    rows = session.execute(PAYOUTS, {
        "vendor_id": vendor_id, "status": status, "max_rows": limit + 1, "offset": offset,
    }).mappings().all()
    return FeedbackPage[PayoutRead](items=rows[:limit], has_more=len(rows) > limit)
