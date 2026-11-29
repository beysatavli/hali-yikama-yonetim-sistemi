from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_approved_vendor
from app.enums.order_status import OrderStatus
from app.models.campaign import Campaign, CampaignRedemption
from app.models.order import Order
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.vendor import Vendor
from app.repositories.search import contains_turkish
from app.schemas.campaign import CampaignAcceptance, CampaignPreviewRead, CampaignPreviewRequest, CampaignStatus, CampaignWrite
from app.services.admin_audit_service import record_admin_action
from app.services.order_policy_service import customer_order
from app.services.vendor_discovery_service import MAX_MONEY


TRANSITIONS = {"draft": {"active", "ended"}, "active": {"paused", "ended"},
               "paused": {"active", "ended"}, "ended": set()}
ESTIMATE_STAGES = {
    OrderStatus.PENDING, OrderStatus.PICKUP_SCHEDULED, OrderStatus.PICKED_UP,
    OrderStatus.AT_FACILITY, OrderStatus.UNDER_INSPECTION,
}


def _managed_campaigns(vendor_id: int | None):
    statement = select(Campaign)
    if vendor_id is not None:
        statement = statement.where(Campaign.vendor_id == vendor_id, Campaign.campaign_type == "discount")
    return statement


def list_managed_campaigns(
    session: Session, vendor_id: int | None, *, offset: int, limit: int,
    q: str | None = None, status: CampaignStatus | None = None,
) -> list[Campaign]:
    statement = _managed_campaigns(vendor_id)
    if q:
        statement = statement.where(or_(
            contains_turkish(Campaign.name, q),
            contains_turkish(Campaign.description, q),
            contains_turkish(Campaign.campaign_code, q),
        ))
    if status:
        statement = statement.where(Campaign.status == status)
    return list(session.scalars(statement.order_by(Campaign.created_at.desc(), Campaign.id.desc()).offset(offset).limit(limit)))


def _get_managed_campaign(session: Session, campaign_id: int, vendor_id: int | None) -> Campaign:
    campaign = session.scalar(_managed_campaigns(vendor_id).where(Campaign.id == campaign_id).with_for_update())
    if campaign is None:
        raise LookupError("Kampanya bulunamadı.")
    return campaign


def create_campaign(
    session: Session, actor_id: int, vendor_id: int | None, data: CampaignWrite,
    *, platform_admin: bool = False, request_id: UUID | None = None,
) -> Campaign:
    if vendor_id is not None:
        require_approved_vendor(session, vendor_id)
    if data.campaign_type == "featured_vendor" and (not platform_admin or vendor_id is None):
        raise PermissionError("Firma öne çıkarma kampanyası yönetici ve onaylı firma gerektirir.")
    campaign = Campaign(vendor_id=vendor_id, created_by=actor_id, **data.model_dump(exclude={"vendor_id"}))
    session.add(campaign)
    if platform_admin:
        session.flush()
        record_admin_action(
            session, actor_id=actor_id, action_type="campaign_created", resource_type="campaign",
            resource_id=campaign.id, summary="Kampanya oluşturuldu.",
            details={"vendor_id": vendor_id, "campaign_type": campaign.campaign_type}, request_id=request_id,
        )
    session.commit()
    session.refresh(campaign)
    return campaign


def edit_campaign(
    session: Session, campaign_id: int, vendor_id: int | None, data: CampaignWrite,
    *, admin_id: int | None = None, request_id: UUID | None = None,
) -> Campaign:
    campaign = _get_managed_campaign(session, campaign_id, vendor_id)
    if campaign.status != "draft":
        raise ValueError("Kampanya koşulları yalnızca taslak aşamasında düzenlenebilir.")
    if data.campaign_type == "featured_vendor" and (vendor_id is not None or campaign.vendor_id is None):
        raise PermissionError("Firma öne çıkarma kampanyası yönetici ve onaylı firma gerektirir.")
    changes = {field: value for field, value in data.model_dump().items() if getattr(campaign, field) != value}
    for field, value in changes.items():
        setattr(campaign, field, value)
    if admin_id is not None and changes:
        record_admin_action(
            session, actor_id=admin_id, action_type="campaign_updated", resource_type="campaign",
            resource_id=campaign.id, summary="Kampanya düzenlendi.",
            details={"vendor_id": campaign.vendor_id, "changed_fields": sorted(changes)}, request_id=request_id,
        )
    session.commit()
    session.refresh(campaign)
    return campaign


def change_campaign_status(
    session: Session, campaign_id: int, vendor_id: int | None, status: str,
    *, admin_id: int | None = None, request_id: UUID | None = None,
) -> Campaign:
    campaign = _get_managed_campaign(session, campaign_id, vendor_id)
    if campaign.status == status:
        return campaign
    if status not in TRANSITIONS[campaign.status]:
        raise ValueError("Bu kampanya durum geçişine izin verilmiyor.")
    if status == "active":
        if campaign.vendor_id is not None:
            require_approved_vendor(session, campaign.vendor_id)
        if campaign.ends_at <= datetime.now(timezone.utc):
            raise ValueError("Süresi dolmuş kampanya etkinleştirilemez.")
    previous_status = campaign.status
    campaign.status = status
    if admin_id is not None:
        record_admin_action(
            session, actor_id=admin_id, action_type="campaign_status_changed", resource_type="campaign",
            resource_id=campaign.id, summary="Kampanya durumu güncellendi.",
            details={"vendor_id": campaign.vendor_id, "previous_status": previous_status, "status": status},
            request_id=request_id,
        )
    session.commit()
    session.refresh(campaign)
    return campaign


def active_campaign_conditions():
    now = datetime.now(timezone.utc)
    return Campaign.status == "active", Campaign.starts_at <= now, Campaign.ends_at > now


def _visible_campaigns(vendor_id: int):
    return select(Campaign).where(
        or_(Campaign.vendor_id == vendor_id, Campaign.vendor_id.is_(None)),
        *active_campaign_conditions(),
    )


def featured_campaign_exists():
    return select(Campaign.id).where(
        Campaign.vendor_id == Vendor.id, Campaign.campaign_type == "featured_vendor",
        Campaign.campaign_code.is_(None), *active_campaign_conditions(),
    ).correlate(Vendor).exists()


def list_public_campaigns(session: Session, vendor_id: int, *, offset: int, limit: int) -> list[Campaign]:
    require_approved_vendor(session, vendor_id)
    return list(session.scalars(_visible_campaigns(vendor_id).where(Campaign.campaign_code.is_(None))
                               .order_by(Campaign.starts_at.desc(), Campaign.id.desc()).offset(offset).limit(limit)))


def _quote_amount(session: Session, order: Order) -> tuple[Quote, Decimal]:
    if order.status == OrderStatus.AWAITING_PAYMENT:
        accepted = session.execute(
            select(Quote, QuoteDecision.total_amount)
            .join(QuoteDecision, QuoteDecision.quote_id == Quote.id)
            .where(Quote.order_id == order.id, Quote.quote_type == "final", Quote.status == "sent",
                   QuoteDecision.order_id == order.id, QuoteDecision.customer_id == order.customer_id,
                   QuoteDecision.decision == "accepted")
            .order_by(Quote.version_number.desc()).limit(1)
        ).first()
        if accepted is None:
            raise ValueError("Kabul edilmiş kesin teklif bulunamadı.")
        return accepted[0], accepted[1]

    if order.status == OrderStatus.AWAITING_PRICE_APPROVAL:
        quote_type = "final"
    elif order.status in ESTIMATE_STAGES:
        quote_type = "estimate"
    else:
        raise ValueError("Sipariş bu aşamada kampanya önizlemesine uygun değil.")

    total = select(func.sum(QuoteItem.line_total)).where(QuoteItem.quote_id == Quote.id).correlate(Quote)
    row = session.execute(select(Quote, total.scalar_subquery()).where(
        Quote.order_id == order.id, Quote.quote_type == quote_type, Quote.status == "sent",
    ).order_by(Quote.version_number.desc()).limit(1)).first()
    if row is None or row[1] is None:
        raise ValueError("Önizleme için sunucu tarafından gönderilmiş teklif bulunamadı.")
    quote, amount = row
    if quote.expires_at is not None and quote.expires_at <= datetime.now(timezone.utc):
        raise ValueError("Teklifin süresi doldu; güncel teklifi bekleyin.")
    return quote, amount


def preview_campaign(session: Session, order_id: int, customer_id: int,
                     choice: CampaignPreviewRequest) -> CampaignPreviewRead:
    order = customer_order(session, order_id, customer_id)
    return _preview(session, order, choice)


def _campaign_selector(choice: CampaignPreviewRequest):
    if choice.campaign_id is not None:
        return Campaign.id == choice.campaign_id, Campaign.campaign_code.is_(None)
    return (Campaign.campaign_code == choice.campaign_code,)


def _preview(session: Session, order: Order, choice: CampaignPreviewRequest, *, lock: bool = False) -> CampaignPreviewRead:
    require_approved_vendor(session, order.vendor_id)
    statement = _visible_campaigns(order.vendor_id).where(Campaign.campaign_type == "discount", *_campaign_selector(choice))
    if lock:
        statement = statement.with_for_update()
    campaign = session.scalar(statement)
    if campaign is None:
        raise LookupError("Kullanılabilir indirim kampanyası bulunamadı.")
    if session.scalar(select(CampaignRedemption.id).where(CampaignRedemption.order_id == order.id)) is not None:
        raise ValueError("Bu sipariş için kampanya kullanım kaydı zaten var.")
    if campaign.maximum_redemptions is not None:
        used = session.scalar(select(func.count()).select_from(CampaignRedemption).where(
            CampaignRedemption.campaign_id == campaign.id, CampaignRedemption.status.in_(("reserved", "applied")),
        ))
        if used >= campaign.maximum_redemptions:
            raise ValueError("Kampanyanın kullanım limiti dolmuştur.")
    quote, base = _quote_amount(session, order)
    if not base.is_finite() or base <= 0 or base < campaign.minimum_order_amount:
        raise ValueError("Teklif tutarı kampanyanın asgari tutar koşulunu karşılamıyor.")

    discount = campaign.discount_value
    if campaign.discount_type == "percentage":
        discount = base * discount / 100
        if campaign.maximum_discount_amount is not None:
            discount = min(discount, campaign.maximum_discount_amount)
    discount = min(discount, base).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if not 0 < discount <= MAX_MONEY:
        raise ValueError("İndirim tutarı desteklenen para sınırlarının dışında.")
    return CampaignPreviewRead(
        order_id=order.id, campaign_id=campaign.id, quote_id=quote.id, quote_type=quote.quote_type, currency=quote.currency,
        base_amount=base, discount_amount=discount, projected_total_amount=base - discount,
    )


def reserve_quote_campaign(session: Session, order: Order, quote_id: int, choice: CampaignAcceptance) -> CampaignRedemption:
    preview = _preview(session, order, choice, lock=True)
    if preview.quote_id != quote_id or preview.quote_type != "final":
        raise ValueError("Kampanya güncel kesin teklif için uygulanabilir.")
    if preview.base_amount > MAX_MONEY:
        raise ValueError("Kampanya için teklif tutarı desteklenen para sınırını aşıyor.")
    if preview.projected_total_amount <= 0:
        raise ValueError("Kampanya sonrası ödenecek tutar sıfırdan büyük olmalıdır.")
    if preview.projected_total_amount != choice.expected_total_amount:
        raise ValueError("İndirimli tutar değişti; kampanyayı yeniden önizleyin.")
    redemption = CampaignRedemption(
        campaign_id=preview.campaign_id, order_id=order.id, customer_id=order.customer_id,
        eligible_amount=preview.base_amount, discount_amount=preview.discount_amount,
    )
    session.add(redemption)
    session.flush()
    return redemption


def matches_accepted_campaign(session: Session, decision: QuoteDecision, choice: CampaignAcceptance) -> bool:
    if decision.campaign_redemption_id is None or decision.total_amount != choice.expected_total_amount:
        return False
    return session.scalar(
        select(Campaign.id).join(CampaignRedemption, CampaignRedemption.campaign_id == Campaign.id)
        .where(CampaignRedemption.id == decision.campaign_redemption_id, *_campaign_selector(choice))
    ) is not None


def get_redemption(session: Session, order_id: int, customer_id: int) -> CampaignRedemption | None:
    order = customer_order(session, order_id, customer_id)
    return session.scalar(select(CampaignRedemption).where(
        CampaignRedemption.order_id == order.id, CampaignRedemption.customer_id == customer_id,
    ))
