from sqlalchemy import String, func, or_

from app.models.order import Order
from app.models.user import User
from app.models.vendor import Vendor


MAX_ORDER_ID = 2**63 - 1
TURKISH_UPPER = "IİÇĞÖŞÜ"
TURKISH_LOWER = "ıiçğöşü"
TURKISH_TRANSLATION = str.maketrans(TURKISH_UPPER, TURKISH_LOWER)


def contains_turkish(column, term: str):
    normalized = term.translate(TURKISH_TRANSLATION).lower()
    return func.lower(func.translate(column, TURKISH_UPPER, TURKISH_LOWER), type_=String).contains(
        normalized, autoescape=True,
    )


def matches_order(term: str):
    number = term.removeprefix("#")
    is_numeric = number.isascii() and number.isdecimal()
    order_id = int(number) if is_numeric else 0
    match_id = Order.id == order_id if 0 < order_id <= MAX_ORDER_ID else False
    if term.startswith("#") and is_numeric:
        return match_id
    return or_(
        match_id,
        func.lower(Order.order_number, type_=String).contains(term.lower(), autoescape=True),
        contains_turkish(User.full_name, term),
        contains_turkish(Vendor.company_name, term),
    )
