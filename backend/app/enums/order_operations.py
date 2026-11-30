from app.enums.order_status import OrderStatus


OPERATION_TRANSITIONS = {
    OrderStatus.PAID: (OrderStatus.WASHING,),
    OrderStatus.WASHING: (OrderStatus.STAIN_TREATMENT, OrderStatus.WASHED),
    OrderStatus.STAIN_TREATMENT: (OrderStatus.WASHED,),
    OrderStatus.WASHED: (OrderStatus.DRYING,),
    OrderStatus.DRYING: (OrderStatus.QUALITY_CONTROL,),
    OrderStatus.QUALITY_CONTROL: (OrderStatus.REWORK, OrderStatus.PACKAGED),
    OrderStatus.REWORK: (OrderStatus.WASHING, OrderStatus.STAIN_TREATMENT),
    OrderStatus.PACKAGED: (OrderStatus.READY_FOR_DELIVERY,),
}

PRODUCTION_ROLES = {"vendor_owner", "vendor_manager", "operations_staff"}
QUALITY_ROLES = {"vendor_owner", "vendor_manager", "quality_control"}
QUALITY_TARGETS = {OrderStatus.QUALITY_CONTROL, OrderStatus.REWORK, OrderStatus.PACKAGED}
OPERATION_ROLES_BY_STATUS = {
    target: QUALITY_ROLES if target in QUALITY_TARGETS else PRODUCTION_ROLES
    for targets in OPERATION_TRANSITIONS.values()
    for target in targets
}
OPERATION_QUEUE_STATUSES = {
    OrderStatus.UNDER_INSPECTION, OrderStatus.AWAITING_PRICE_APPROVAL, OrderStatus.AWAITING_PAYMENT,
    OrderStatus.READY_FOR_DELIVERY, *OPERATION_TRANSITIONS,
}
