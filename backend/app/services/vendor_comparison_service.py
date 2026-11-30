from sqlalchemy.orm import Session

from app.schemas.vendor_comparison import VendorComparison, VendorComparisonItem, VendorComparisonQuery
from app.schemas.vendor_discovery import VendorSearch
from app.services.campaign_service import list_public_campaigns
from app.services.order_estimate_service import money, round_money
from app.services.vendor_discovery_service import VendorDiscoveryService


def compare_vendors(db: Session, filters: VendorComparisonQuery) -> VendorComparison:
    search = VendorSearch(district_id=filters.district_id, carpet_type_id=filters.carpet_type_id)
    rows, areas, _ = VendorDiscoveryService.search(db, search, vendor_ids=filters.vendor_ids)
    comparisons = {}
    for vendor, price, next_pickup, average, review_count in rows:
        if not areas[vendor.id]:
            continue
        try:
            campaigns = list_public_campaigns(db, vendor.id, offset=0, limit=5)
        except LookupError:
            continue
        area, _, _ = areas[vendor.id][0]
        washing = round_money(filters.area_sqm * price)
        total = washing + area.pickup_fee + area.delivery_fee
        comparisons[vendor.id] = VendorComparisonItem(
            vendor_id=vendor.id, company_name=vendor.company_name,
            average_rating=round(float(average), 2) if average is not None else None,
            review_count=review_count, estimated_service_days=vendor.estimated_service_days,
            next_available_pickup=next_pickup, price_per_sqm=money(price),
            pickup_fee=money(area.pickup_fee), delivery_fee=money(area.delivery_fee),
            minimum_order_amount=money(vendor.minimum_order_amount), estimated_total_amount=money(total),
            below_minimum=total < vendor.minimum_order_amount,
            campaigns=campaigns,
        )
    return VendorComparison(
        district_id=filters.district_id, carpet_type_id=filters.carpet_type_id, area_sqm=filters.area_sqm,
        items=[comparisons[vendor_id] for vendor_id in filters.vendor_ids if vendor_id in comparisons],
        unavailable_vendor_ids=[vendor_id for vendor_id in filters.vendor_ids if vendor_id not in comparisons],
    )
