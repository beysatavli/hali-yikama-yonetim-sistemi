from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.auth.vendor_access import require_vendor_role
from app.enums.order_status import OrderStatus
from app.models.carpet_inspection import CarpetInspection
from app.models.carpet_stain import CarpetStain
from app.models.order_item import OrderItem
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.stain_type import StainType
from app.models.vendor_stain_price import VendorStainPrice
from app.repositories.quote_repository import QuoteRepository
from app.schemas.campaign import CampaignAcceptance
from app.services.campaign_service import matches_accepted_campaign, reserve_quote_campaign
from app.services.order_policy_service import accept_terms, customer_order


class QuoteService:
    @staticmethod
    def _ensure_same_inspection(session: Session, quote_id: int, item_id: int, inspection_id: int) -> None:
        conflicting_line = session.scalar(select(QuoteItem.id).where(
            QuoteItem.quote_id == quote_id, QuoteItem.order_item_id == item_id,
            QuoteItem.inspection_id.is_distinct_from(inspection_id),
        ).limit(1))
        if conflicting_line is not None:
            raise ValueError("Bu halının eski kontrol sürümüne bağlı kalemlerini kaldırıp yeniden ekleyin.")

    @staticmethod
    def create_quote(session: Session, user_id: int, data: dict) -> Quote:
        order = QuoteRepository.get_order(session, data["order_id"], lock=True)
        if order is None:
            raise ValueError("Sipariş bulunamadı.")
        require_vendor_role(
            session, user_id, order.vendor_id, {"vendor_owner", "vendor_manager"}
        )
        if data["quote_type"] == "final" and order.status not in {
            OrderStatus.UNDER_INSPECTION.value,
            OrderStatus.AWAITING_PRICE_APPROVAL.value,
            OrderStatus.PRICE_REJECTED.value,
        }:
            raise ValueError("Kesin teklif yalnızca fiziksel kontrol aşamasında oluşturulabilir.")
        if data["quote_type"] == "final" and session.scalar(
            select(Quote.id).where(
                Quote.order_id == order.id,
                Quote.quote_type == "final",
                Quote.status == "draft",
            )
        ) is not None:
            raise ValueError("Bu siparişin kesin teklif taslağı var; mevcut taslaktan devam edin.")

        previous_id = data.get("previous_quote_id")
        if previous_id is not None:
            previous = QuoteRepository.get_quote(session, previous_id)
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
        require_vendor_role(
            session, user_id, order.vendor_id, {"vendor_owner", "vendor_manager"}
        )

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
            if data["line_type"] == "washing" and data["quantity"] != inspection.sqm:
                raise ValueError("Yıkama miktarı fiziksel kontrolün m² değeriyle aynı olmalıdır.")
        if quote.quote_type == "estimate" and inspection_id is not None:
            raise ValueError("Ön fiyat müşteri beyanına dayanır; fiziksel kontrol eklenemez.")
        if item_id is not None and inspection_id is not None and quote.quote_type == "final":
            QuoteService._ensure_same_inspection(session, quote.id, item_id, inspection_id)

        quote_item = QuoteItem(quote_id=quote.id, order_id=order.id, **data)
        session.add(quote_item)
        session.flush()
        session.commit()
        session.refresh(quote_item)
        return quote_item

    @staticmethod
    def remove_item(session: Session, user_id: int, quote_id: int, item_id: int) -> Quote:
        quote = QuoteRepository.get_quote(session, quote_id, lock=True)
        if quote is None:
            raise LookupError("Teklif bulunamadı.")
        order = QuoteRepository.get_order(session, quote.order_id, lock=True)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        require_vendor_role(
            session, user_id, order.vendor_id, {"vendor_owner", "vendor_manager"}
        )
        if quote.status != "draft":
            raise ValueError("Yalnızca taslak tekliften kalem kaldırılabilir.")
        item = session.scalar(
            select(QuoteItem).where(
                QuoteItem.id == item_id,
                QuoteItem.quote_id == quote_id,
            )
        )
        if item is None:
            raise LookupError("Teklif kalemi bulunamadı.")
        session.delete(item)
        session.flush()
        session.commit()
        return quote

    @staticmethod
    def add_stain_treatment_items(session: Session, user_id: int, quote_id: int, inspection_id: int) -> Quote:
        quote = QuoteRepository.get_quote(session, quote_id, lock=True)
        if quote is None:
            raise LookupError("Teklif bulunamadı.")
        order = QuoteRepository.get_order(session, quote.order_id)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        require_vendor_role(session, user_id, order.vendor_id, {"vendor_owner", "vendor_manager"})
        if quote.quote_type != "final" or quote.status != "draft":
            raise ValueError("Leke tarifeleri yalnızca kesin teklif taslağına eklenebilir.")

        # Inspection and evidence writes also lock the item before the order.
        inspection = session.scalar(
            select(CarpetInspection)
            .join(OrderItem, CarpetInspection.order_item_id == OrderItem.id)
            .where(CarpetInspection.id == inspection_id, OrderItem.order_id == order.id)
            .with_for_update(of=OrderItem, read=True, key_share=True)
        )
        if inspection is None:
            raise LookupError("Teklife ait fiziksel kontrol bulunamadı.")
        QuoteRepository.get_order(session, quote.order_id, lock=True)
        latest = session.scalar(select(func.max(CarpetInspection.version_number)).where(
            CarpetInspection.order_item_id == inspection.order_item_id,
        ))
        if inspection.version_number != latest:
            raise ValueError("Leke kalemlerini halının son fiziksel kontrolüne bağlayın.")
        QuoteService._ensure_same_inspection(session, quote.id, inspection.order_item_id, inspection.id)
        if session.scalar(select(QuoteItem.id).where(
            QuoteItem.quote_id == quote.id,
            QuoteItem.order_item_id == inspection.order_item_id,
            QuoteItem.line_type == "stain_treatment",
        ).limit(1)) is not None:
            raise ValueError("Bu halının leke kalemleri zaten var. Yenilemek için mevcut leke kalemlerini kaldırın.")

        replacement = aliased(CarpetStain)
        observations = (
            select(CarpetStain.stain_type_id, func.sum(CarpetStain.quantity).label("quantity"))
            .where(
                CarpetStain.inspection_id == inspection.id,
                CarpetStain.source == "facility",
                ~select(replacement.id).where(replacement.supersedes_id == CarpetStain.id).exists(),
            )
            .group_by(CarpetStain.stain_type_id)
            .subquery()
        )
        tariffs = session.execute(
            select(StainType, observations.c.quantity, VendorStainPrice)
            .join(observations, observations.c.stain_type_id == StainType.id)
            .outerjoin(
                VendorStainPrice,
                (VendorStainPrice.stain_type_id == StainType.id)
                & (VendorStainPrice.vendor_id == order.vendor_id)
                & VendorStainPrice.is_active.is_(True),
            )
            .order_by(StainType.id)
        ).all()
        if not tariffs:
            raise ValueError("Son fiziksel kontrolde ücretlendirilecek leke kaydı bulunamadı.")

        items = []
        for stain_type, count, tariff in tariffs:
            if tariff is None or not stain_type.is_active or not tariff.unit_price.is_finite():
                raise ValueError(f"{stain_type.name} için geçerli aktif firma tarifesi bulunamadı.")
            quantities = {"per_stain": Decimal(count), "per_sqm": inspection.sqm}
            quantity = quantities.get(tariff.pricing_unit, Decimal("1"))
            if quantity >= Decimal("1000000"):
                raise ValueError(f"{stain_type.name} için hesaplanan miktar teklif sınırını aşıyor.")
            items.append(QuoteItem(
                quote_id=quote.id, order_id=order.id, order_item_id=inspection.order_item_id,
                inspection_id=inspection.id, line_type="stain_treatment",
                description=f"{stain_type.name} leke işlemi", pricing_unit=tariff.pricing_unit,
                quantity=quantity, unit_price=tariff.unit_price,
            ))
        session.add_all(items)
        session.commit()
        return quote

    @staticmethod
    def send_quote(session: Session, user_id: int, quote_id: int, expires_at) -> Quote:
        quote = QuoteRepository.get_quote(session, quote_id, lock=True)
        if quote is None:
            raise LookupError("Teklif bulunamadı.")
        order = QuoteRepository.get_order(session, quote.order_id, lock=True)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        require_vendor_role(
            session, user_id, order.vendor_id, {"vendor_owner", "vendor_manager"}
        )
        if quote.status != "draft":
            raise ValueError("Teklif yalnızca taslak durumundayken gönderilebilir.")
        items = QuoteRepository.get_items(session, quote.id)
        if not items:
            raise ValueError("Boş teklif gönderilemez.")
        if expires_at is not None and expires_at <= datetime.now(timezone.utc):
            raise ValueError("Teklifin son geçerlilik zamanı gelecekte olmalıdır.")
        if (
            expires_at is None
            and quote.expires_at is not None
            and quote.expires_at <= datetime.now(timezone.utc)
        ):
            raise ValueError("Teklifin son geçerlilik zamanını güncelleyin.")
        if quote.quote_type == "final":
            order_items = session.scalars(
                select(OrderItem).where(OrderItem.order_id == order.id)
            ).all()
            washing_ids = {item.order_item_id for item in items if item.line_type == "washing"}
            if not order_items or washing_ids != {item.id for item in order_items}:
                raise ValueError("Göndermek için bütün halılara fiziksel kontrole bağlı yıkama kalemi ekleyin.")
            for item in items:
                if item.order_item_id is None:
                    continue
                latest = session.scalar(
                    select(CarpetInspection)
                    .where(CarpetInspection.order_item_id == item.order_item_id)
                    .order_by(CarpetInspection.version_number.desc())
                    .limit(1)
                )
                if latest is None or item.inspection_id != latest.id:
                    raise ValueError("Teklif kalemlerini her halının son fiziksel kontrolüne bağlayın.")
                if item.line_type == "washing" and item.quantity != latest.sqm:
                    raise ValueError("Yıkama miktarı fiziksel kontrolün m² değeriyle aynı olmalıdır.")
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
        try:
            order = customer_order(session, quote.order_id, customer_id, lock=True)
        except LookupError as error:
            raise LookupError("Teklif bulunamadı.") from error
        if quote.quote_type != "final" or quote.status != "sent":
            raise ValueError("Yalnızca gönderilmiş kesin teklif için karar verilebilir.")
        campaign = CampaignAcceptance.model_validate(data["campaign"]) if data.get("campaign") is not None else None
        if campaign is not None and data["decision"] != "accepted":
            raise ValueError("Kampanya yalnızca teklif kabulünde uygulanabilir.")
        existing = QuoteRepository.get_decision(session, quote.id)
        if existing is not None and campaign is not None:
            if existing.reason == data.get("reason") and matches_accepted_campaign(session, existing, campaign):
                return existing
            raise ValueError("Bu teklif için daha önce karar verilmiş.")
        if quote.expires_at is not None and quote.expires_at <= datetime.now(timezone.utc):
            raise ValueError("Teklifin geçerlilik süresi dolmuş.")
        if order.status != OrderStatus.AWAITING_PRICE_APPROVAL.value:
            raise ValueError("Sipariş teklif onayı aşamasında değil.")
        if existing is not None:
            raise ValueError("Bu teklif için daha önce karar verilmiş.")

        if data["decision"] == "accepted" and data.get("terms_version") is not None:
            accept_terms(session, order, data["terms_version"])
        redemption = reserve_quote_campaign(session, order, quote.id, campaign) if campaign is not None else None
        decision = QuoteDecision(
            quote_id=quote.id,
            order_id=order.id,
            customer_id=customer_id,
            decision=data["decision"],
            reason=data.get("reason"),
            campaign_redemption_id=redemption.id if redemption is not None else None,
        )
        session.add(decision)
        if data["decision"] == "accepted":
            # Kabul, ödeme değildir; order yalnızca ödeme bekleme durumuna geçer.
            order.status = OrderStatus.AWAITING_PAYMENT.value
        else:
            order.status = OrderStatus.PRICE_REJECTED.value
        session.flush()
        session.commit()
        session.refresh(decision)
        return decision
