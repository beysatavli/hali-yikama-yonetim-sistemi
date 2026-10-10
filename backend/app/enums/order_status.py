
from enum import Enum


class OrderStatus(str, Enum):
    PENDING = "pending"
    PICKUP_SCHEDULED = "pickup_scheduled"
    PICKED_UP = "picked_up"
    UNDER_INSPECTION = "under_inspection"
    AWAITING_PRICE_APPROVAL = "awaiting_price_approval"
    PRICE_REJECTED = "price_rejected"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    WASHING = "washing"
    QUALITY_CONTROL = "quality_control"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
