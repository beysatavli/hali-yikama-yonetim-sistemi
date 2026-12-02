"""Server-calculated, nonbinding estimates using Gamze SQL 04/06/10/12/21/24–26."""
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from unicodedata import normalize

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.carpet_stain import CarpetStain
from app.models.carpet_type import CarpetType
from app.models.extra_service import ExtraService
from app.models.order_item_extra_service import OrderItemExtraService
from app.models.quote import Quote
from app.models.quote_item import QuoteItem
from app.models.stain_type import StainType
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.models.vendor_service import VendorServiceModel
from app.models.vendor_service_area import VendorServiceArea
from app.models.vendor_stain_price import VendorStainPrice
from app.schemas.system_parameter import PlatformSettings
from app.services.order_policy_service import estimate_terms, record_terms
from app.services.order_service import OrderService
from app.services.subscription_usage_service import SubscriptionLimitReached
from app.services.vendor_discovery_service import MAX_MONEY, area_query
from app.services.system_parameter_service import ensure_order_intake_open, get_platform_settings


CENT = Decimal("0.01")
MAX_QUANTITY = Decimal("999999.999999")  # quote_items.quantity NUMERIC(12,6)
MAX_TOTAL = Decimal("9999999999999999.99")
OVERLAPPING_STAIN_SERVICES = {"professional_stain_removal", "intensive_stain_treatment"}


class InvalidEstimateRequest(Exception):
    pass


def round_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def money(value):
    return format(round_money(value), ".2f")


def valid_money(value):
    return value is not None and value.is_finite() and 0 <= value <= MAX_MONEY


def location_key(value):
    # Preserve Turkish dotted/dotless i distinctions while accepting case/space.
    return normalize("NFC", value).strip().translate(str.maketrans("Iİ", "ıi")).lower()


def canonical_value(value):
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    if isinstance(value, dict):
        return {key: canonical_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [canonical_value(item) for item in value]
    return value


def line(line_type, description, quantity, unit_price, *, item_index=None, **extra):
    if not quantity.is_finite() or not 0 < quantity <= MAX_QUANTITY:
        raise InvalidEstimateRequest("Halı ölçüsü veya hizmet miktarı teklif sınırlarını aşıyor.")
    if not valid_money(unit_price):
        raise ValueError("Firma tarifesi geçersiz; firma tarifeyi düzeltmelidir.")
    return {"line_type": line_type, "description": description, "pricing_unit": "fixed",
            "quantity": quantity, "unit_price": unit_price,
            "line_total": round_money(quantity * unit_price),
            "item_index": item_index, **extra}


def service_quantities(sqm, stain_count):
    return {"per_sqm": sqm, "per_carpet": Decimal(1), "fixed": Decimal(1), "per_stain": Decimal(stain_count)}


def fingerprint_request(data):
    request = {key: value for key, value in data.items() if key not in {"preview_token", "terms_version"}}
    # Existing clients may confirm a preview issued before stain pricing was deployed.
    request["items"] = [
        {key: value for key, value in item.items() if key != "stain_treatment_requested" or value}
        for item in data["items"]
    ]
    return request


class OrderEstimateService:
    @staticmethod
    def calculate(
        session: Session, user_id: int, data: dict, *, lock_carpets=False, settings: PlatformSettings | None = None,
    ):
        # This builds transient objects only; previews never insert orders/quotes.
        try:
            order = OrderService.prepare_order(session, user_id, data, lock_carpets=lock_carpets)
        except SubscriptionLimitReached:
            raise
        except ValueError as error:
            message = str(error)
            if message.startswith("Müşteri bulunamadı") or "müşteri rolüne" in message:
                raise PermissionError(message) from error
            if message == "Firma bulunamadı veya onaylı değil.":
                raise LookupError(message) from error
            raise InvalidEstimateRequest(message) from error
        vendor = session.get(Vendor, order.vendor_id)
        owner = session.get(User, vendor.owner_user_id)
        if owner is None or not owner.is_active or owner.deleted_at is not None:
            raise LookupError("Firma bulunamadı veya onaylı değil.")
        if not valid_money(vendor.minimum_order_amount):
            raise ValueError("Firmanın asgari sipariş tutarı geçersiz.")
        areas = {}
        for kind in ("pickup", "delivery"):
            row = session.execute(area_query(public=True, district_id=data[f"{kind}_district_id"]).where(
                VendorServiceArea.vendor_id == vendor.id,
            )).one_or_none()
            if row is None:
                raise ValueError("Firma seçilen alım/teslim ilçesine aktif hizmet vermiyor veya ücretleri geçersiz.")
            area, district, city = row
            address = next(address for address in order.addresses if address.address_type == kind)
            if (location_key(address.city_name), location_key(address.district_name)) != (
                location_key(city.name), location_key(district.name),
            ):
                raise InvalidEstimateRequest("Adresin il/ilçe adı seçilen katalog ilçesiyle eşleşmiyor.")
            # SQL 16 remains a textual address snapshot; IDs are request context.
            address.city_name, address.district_name = city.name, district.name
            areas[kind] = row

        type_ids = {item.declared_carpet_type_id for item in order.items}
        tariffs = {kind.id: (kind, price) for kind, price in session.execute(
            select(CarpetType, VendorServiceModel).join(
                VendorServiceModel, VendorServiceModel.carpet_type_id == CarpetType.id,
            ).where(CarpetType.id.in_(type_ids), CarpetType.is_active.is_(True),
                    VendorServiceModel.vendor_id == vendor.id, VendorServiceModel.is_active.is_(True))
        )}
        extra_ids = {extra["extra_service_id"] for item in data["items"] for extra in item["extra_services"]}
        extras = {service.id: (service, price) for service, price in session.execute(
            select(ExtraService, VendorExtraServicePrice).join(
                VendorExtraServicePrice, VendorExtraServicePrice.extra_service_id == ExtraService.id,
            ).where(ExtraService.id.in_(extra_ids), ExtraService.is_active.is_(True),
                    VendorExtraServicePrice.vendor_id == vendor.id, VendorExtraServicePrice.is_active.is_(True))
        )} if extra_ids else {}
        stain_ids = {stain["stain_type_id"] for item in data["items"] for stain in item["stains"]}
        stain_types = {stain.id: stain for stain in session.scalars(select(StainType).where(
            StainType.id.in_(stain_ids), StainType.is_active.is_(True),
        ))} if stain_ids else {}
        priced_stain_ids = {
            stain["stain_type_id"] for item in data["items"] if item.get("stain_treatment_requested")
            for stain in item["stains"]
        }
        stain_prices = {row.stain_type_id: row for row in session.scalars(select(VendorStainPrice).where(
            VendorStainPrice.vendor_id == vendor.id, VendorStainPrice.stain_type_id.in_(priced_stain_ids),
            VendorStainPrice.is_active.is_(True),
        ))} if priced_stain_ids else {}
        lines, warnings = [], []
        snapshots = []
        for index, (item, requested) in enumerate(zip(order.items, data["items"], strict=True)):
            tariff = tariffs.get(item.declared_carpet_type_id)
            if tariff is None:
                raise ValueError("Her halı için aktif tür ve bu firmaya ait aktif m² tarifesi gereklidir.")
            kind, price = tariff
            dimensions = (item.declared_length_m, item.declared_width_m)
            if any(value is None or not value.is_finite() or value <= 0 for value in dimensions):
                raise InvalidEstimateRequest("Ön fiyat için her halının geçerli uzunluk ve genişliği gereklidir.")
            sqm = dimensions[0] * dimensions[1]
            lines.append(line("washing", f"{kind.name} yıkama", sqm, price.price_per_sqm,
                              item_index=index, pricing_unit="per_sqm", carpet_type_name=kind.name,
                              length_m=dimensions[0], width_m=dimensions[1]))
            stain_counts = Counter()
            for stain in requested["stains"]:
                stain_type = stain_types.get(stain["stain_type_id"])
                if stain_type is None:
                    raise InvalidEstimateRequest("Aktif leke türü bulunamadı.")
                name, description = (stain.get("custom_type_name") or "").strip(), (stain.get("description") or "").strip()
                if (stain_type.code == "other" and not name) or (stain_type.requires_description and not (name or description)):
                    raise InvalidEstimateRequest("Seçilen leke türü için manuel ad/açıklama gereklidir.")
                stain_counts[stain_type.id] += stain["quantity"]
            stain_count = stain_counts.total()
            treatment_requested = requested.get("stain_treatment_requested", False)
            if stain_count:
                item.declared_has_stains = True
            if treatment_requested:
                item.stain_treatment_requested = True
                for stain_type_id, count in sorted(stain_counts.items()):
                    stain_type = stain_types[stain_type_id]
                    treatment_price = stain_prices.get(stain_type_id)
                    if treatment_price is None:
                        warnings.append({
                            "code": "stain_tariff_unavailable", "item_index": index, "stain_type_id": stain_type_id,
                            "message": (
                                f"“{item.declared_name}” halısındaki {stain_type.name} lekesi için aktif tarife yok. "
                                "Bu işlem ön fiyata dahil edilmedi."
                            ),
                        })
                        continue
                    quantity = service_quantities(sqm, count).get(treatment_price.pricing_unit)
                    if quantity is None:
                        raise ValueError("Leke işleminin fiyatlandırma birimi geçersiz.")
                    lines.append(line(
                        "stain_treatment", f"{stain_type.name} leke işlemi", quantity, treatment_price.unit_price,
                        item_index=index, pricing_unit=treatment_price.pricing_unit, carpet_type_name=kind.name,
                        length_m=dimensions[0], width_m=dimensions[1],
                    ))
            elif item.declared_has_stains:
                warnings.append({"code": "stain_assessment_pending", "item_index": index,
                                 "message": "Leke türüne özel işlem ücreti otomatik eklenmedi; kesin fiyat tesis kontrolünde belirlenir."})
            quantities = service_quantities(sqm, stain_count)
            for extra in requested["extra_services"]:
                pair = extras.get(extra["extra_service_id"])
                if pair is None:
                    raise ValueError("Seçilen ek hizmet veya firmanın tarifesi aktif değil.")
                service, extra_price = pair
                if treatment_requested and service.code in OVERLAPPING_STAIN_SERVICES:
                    raise InvalidEstimateRequest("Aynı halıda tarifeli leke çıkarma ile genel leke işlemi birlikte seçilemez.")
                quantity = quantities.get(extra_price.pricing_unit)
                if quantity is None:
                    raise ValueError("Ek hizmetin fiyatlandırma birimi geçersiz.")
                if extra_price.pricing_unit == "per_stain" and not stain_count:
                    raise InvalidEstimateRequest("Leke başına ek hizmet için leke türü ve adedi bildirilmelidir.")
                lines.append(line("extra_service", service.name, quantity, extra_price.unit_price,
                                  item_index=index, pricing_unit=extra_price.pricing_unit,
                                  extra_service_id=service.id, carpet_type_name=kind.name,
                                  length_m=dimensions[0], width_m=dimensions[1]))
                item.extra_service_requests.append(OrderItemExtraService(**extra))
            snapshots.append({field: getattr(item, field) for field in (
                "carpet_id", "declared_name", "declared_carpet_type_id", "declared_color",
                "declared_length_m", "declared_width_m", "declared_has_stains", "declared_condition_description", "customer_note",
            )})
        for kind in ("pickup", "delivery"):
            area, district, city = areas[kind]
            lines.append(line(f"{kind}_fee", f"{city.name} / {district.name} {'alım' if kind == 'pickup' else 'teslimat'}",
                              Decimal(1), getattr(area, f"{kind}_fee")))
        total = sum((row["line_total"] for row in lines), Decimal(0))
        if total > MAX_TOTAL:
            raise InvalidEstimateRequest("Ön fiyat toplamı desteklenen tutar sınırını aşıyor.")
        settings = settings if settings is not None else get_platform_settings(session)
        platform_minimum = settings.minimum_order_amount
        warnings.append({"code": "final_inspection_required", "message": "Bu ön fiyattır; kesin teklif fiziksel kontrol sonrası ayrıca onaylanır."})
        if total < vendor.minimum_order_amount:
            warnings.append({"code": "below_vendor_minimum", "message": "Ön fiyat firmanın bildirdiği asgari tutarın altında; otomatik fark eklenmedi."})
        if total < platform_minimum:
            warnings.append({
                "code": "below_platform_minimum",
                "message": f"Sipariş için asgari platform tutarı {money(platform_minimum)} TL.",
            })
        return_fee = money(areas["delivery"][0].return_fee)
        preview = {
            "vendor_id": vendor.id, "currency": "TRY", "quote_type": "estimate",
            "total_amount": money(total), "minimum_order_amount": money(vendor.minimum_order_amount),
            "minimum_adjustment_applied": False,
            "conditional_return_fee": return_fee, "service_terms": estimate_terms(return_fee),
            "return_fee_included": False, "warnings": warnings,
            "items": [{**row, "quantity": format(row["quantity"], ".6f"), "unit_price": money(row["unit_price"]),
                       "line_total": money(row["line_total"]),
                       **({"length_m": format(row["length_m"], ".3f"), "width_m": format(row["width_m"], ".3f")} if "length_m" in row else {})}
                      for row in lines],
        }
        if platform_minimum > 0:
            preview["platform_minimum_order_amount"] = money(platform_minimum)
            preview["below_platform_minimum"] = total < platform_minimum
        fingerprint = canonical_value({"customer_id": user_id, "request": fingerprint_request(data),
                                       "snapshots": snapshots, "pricing": preview})
        preview["preview_token"] = hashlib.sha256(json.dumps(fingerprint, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        return order, lines, preview

    @staticmethod
    def create_order(session: Session, user_id: int, data: dict):
        settings = get_platform_settings(session)
        ensure_order_intake_open(settings)
        order, lines, preview = OrderEstimateService.calculate(
            session, user_id, data, lock_carpets=True, settings=settings,
        )
        if data["preview_token"] != preview["preview_token"]:
            raise ValueError("Ön fiyat veya sipariş bilgileri değişti; ön fiyatı yeniden alıp onaylayın.")
        if preview.get("below_platform_minimum"):
            raise ValueError(f"Sipariş için asgari platform tutarı {preview['platform_minimum_order_amount']} TL.")
        terms_version = data.get("terms_version")
        terms = preview["service_terms"]
        if terms_version is not None and terms_version != terms["version"]:
            raise ValueError("Hizmet koşulları güncellendi; ön fiyatı ve koşulları yeniden inceleyin.")
        session.add(order)
        session.flush()
        if terms_version is not None:
            record_terms(session, order, terms_version, terms["text"])
        for item, requested in zip(order.items, data["items"], strict=True):
            for stain in requested["stains"]:
                session.add(CarpetStain(order_item_id=item.id, reported_by=user_id, source="customer", **stain))
        quote = Quote(order_id=order.id, created_by=user_id, version_number=1, quote_type="estimate",
                      note=f"Sunucuda müşteri beyanıyla hesaplanan ön fiyat. Kesin teklif değildir. Koşullu geri teslim ücreti {preview['conditional_return_fee']} TRY; toplama dahil değil. Asgari tutar farkı uygulanmadı.")
        session.add(quote)
        session.flush()
        for row in lines:
            values = {key: value for key, value in row.items() if key not in {"item_index", "line_total"}}
            session.add(QuoteItem(quote_id=quote.id, order_id=order.id,
                                  order_item_id=order.items[row["item_index"]].id if row["item_index"] is not None else None,
                                  **values))
        session.flush()
        quote.status, quote.sent_at = "sent", datetime.now(timezone.utc)
        session.flush()
        # A single commit owns order, requested services, reports and quote lines.
        session.commit()
        return order, quote, preview
