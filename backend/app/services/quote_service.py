from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.carpet_inspection import CarpetInspection
from app.models.order_item import OrderItem
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.vendor import Vendor
from app.repositories.quote_repository import QuoteRepository


class QuoteService:
    @staticmethod
    def create_quote(session: Session, user_id: int, data: dict) -> Quote:
        order = QuoteRepository.get_order(session, data["order_id"], lock=True)
        if order is None:
            raise ValueError("Sipariş bulunamadı.")
        vendor = session.scalar(
            select(Vendor).where(
                Vendor.id == order.vendor_id,
                Vendor.owner_user_id == user_id,
                Vendor.status == "approved",
                Vendor.deleted_at.is_(None),
            )
        )
        if vendor is None:
            raise PermissionError("Bu sipariş için teklif oluşturma yetkiniz yok.")
        if data["quote_type"] == "final" and order.status not in {
            OrderStatus.UNDER_INSPECTION.value,
            OrderStatus.AWAITING_PRICE_APPROVAL.value,
            OrderStatus.PRICE_REJECTED.value,
        }:
            raise ValueError("Kesin teklif yalnızca fiziksel kontrol aşamasında oluşturulabilir.")

        previous_id = data.get("previous_quote_id")
        if previous_id is not None:
            previous = QuoteRepository.get_quote(session, previous_id, lock=True)
            if previous is None or previous.order_id != order.id:
                raise ValueError("Önceki teklif aynı siparişe ait değil.")

        quote = Quote(
            order_id=order.id,
            created_by=user_id,
            version_number=QuoteRepository.get_latest_version(session, order.id) + 1,
            quote_type=data["quote_type"],
            previous_quote_id=previous_id,
            revision_reason=data.get("revision_reason"),
            note=data.get("note"),
            expires_at=data.get("expires_at"),
        )
        session.add(quote)
        session.flush()
        session.commit()
        session.refresh(quote)
        return quote

    @staticmethod
    def add_item(session: Session, user_id: int, quote_id: int, data: dict) -> QuoteItem:
        quote = QuoteRepository.get_quote(session, quote_id, lock=True)
        if quote is None:
            raise LookupError("Teklif bulunamadı.")
        if quote.status != "draft":
            raise ValueError("Yalnızca taslak teklife kalem eklenebilir.")
        order = QuoteRepository.get_order(session, quote.order_id, lock=True)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        vendor = session.scalar(
            select(Vendor).where(
                Vendor.id == order.vendor_id,
                Vendor.owner_user_id == user_id,
                Vendor.status == "approved",
                Vendor.deleted_at.is_(None),
            )
        )
        if vendor is None:
            raise PermissionError("Bu teklif için işlem yapma yetkiniz yok.")

        item_id = data.get("order_item_id")
        inspection_id = data.get("inspection_id")
        if item_id is not None:
            item = session.scalar(
                select(OrderItem).where(
                    OrderItem.id == item_id,
                    OrderItem.order_id == order.id,
                )
            )
            if item is None:
                raise ValueError("Sipariş kalemi bu siparişe ait değil.")
            if quote.quote_type == "final" and inspection_id is None:
                raise ValueError("Kesin teklif kalemi fiziksel kontrole bağlanmalıdır.")
        if inspection_id is not None:
            inspection = session.scalar(
                select(CarpetInspection).where(
                    CarpetInspection.id == inspection_id,
                    CarpetInspection.order_item_id == item_id,
                )
            )
            if inspection is None:
                raise ValueError("Fiziksel kontrol sipariş kalemiyle eşleşmiyor.")
        if quote.quote_type == "estimate" and inspection_id is not None:
            raise ValueError("Ön fiyat müşteri beyanına dayanır; fiziksel kontrol eklenemez.")

        quote_item = QuoteItem(quote_id=quote.id, order_id=order.id, **data)
        session.add(quote_item)
        session.flush()
        session.commit()
        session.refresh(quote_item)
        return quote_item

    @staticmethod
    def send_quote(session: Session, user_id: int, quote_id: int, expires_at) -> Quote:
        quote = QuoteRepository.get_quote(session, quote_id, lock=True)
        if quote is None:
            raise LookupError("Teklif bulunamadı.")
        order = QuoteRepository.get_order(session, quote.order_id, lock=True)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        vendor = session.scalar(
            select(Vendor).where(
                Vendor.id == order.vendor_id,
                Vendor.owner_user_id == user_id,
                Vendor.status == "approved",
                Vendor.deleted_at.is_(None),
            )
        )
        if vendor is None:
            raise PermissionError("Bu teklif için işlem yapma yetkiniz yok.")
        if quote.status != "draft":
            raise ValueError("Teklif yalnızca taslak durumundayken gönderilebilir.")
        if not QuoteRepository.get_items(session, quote.id):
            raise ValueError("Boş teklif gönderilemez.")
        if expires_at is not None and expires_at <= datetime.now(timezone.utc):
            raise ValueError("Teklifin son geçerlilik zamanı gelecekte olmalıdır.")
        quote.status = "sent"
        quote.sent_at = datetime.now(timezone.utc)
        if expires_at is not None:
            quote.expires_at = expires_at
        if quote.quote_type == "final":
            if order.status not in {
                OrderStatus.UNDER_INSPECTION.value,
                OrderStatus.AWAITING_PRICE_APPROVAL.value,
                OrderStatus.PRICE_REJECTED.value,
            }:
                raise ValueError("Kesin teklif bu sipariş aşamasında gönderilemez.")
            order.status = OrderStatus.AWAITING_PRICE_APPROVAL.value
        session.flush()
        session.commit()
        session.refresh(quote)
        return quote

    @staticmethod
    def decide(session: Session, customer_id: int, quote_id: int, data: dict) -> QuoteDecision:
        quote = QuoteRepository.get_quote(session, quote_id, lock=True)
        if quote is None:
            raise LookupError("Teklif bulunamadı.")
        order = QuoteRepository.get_order(session, quote.order_id, lock=True)
        if order is None or order.customer_id != customer_id:
            raise LookupError("Teklif bulunamadı.")
        if quote.quote_type != "final" or quote.status != "sent":
            raise ValueError("Yalnızca gönderilmiş kesin teklif için karar verilebilir.")
        if quote.expires_at is not None and quote.expires_at <= datetime.now(timezone.utc):
            raise ValueError("Teklifin geçerlilik süresi dolmuş.")
        if order.status != OrderStatus.AWAITING_PRICE_APPROVAL.value:
            raise ValueError("Sipariş teklif onayı aşamasında değil.")
        if QuoteRepository.get_decision(session, quote.id) is not None:
            raise ValueError("Bu teklif için daha önce karar verilmiş.")

        decision = QuoteDecision(
            quote_id=quote.id,
            order_id=order.id,
            customer_id=customer_id,
            decision=data["decision"],
            reason=data.get("reason"),
        )
        session.add(decision)
        if data["decision"] == "accepted":
            order.status = OrderStatus.AWAITING_PAYMENT.value
        else:
            order.status = OrderStatus.PRICE_REJECTED.value
        session.flush()
        session.commit()
        session.refresh(decision)
        return decision
