from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.enums.order_operations import OPERATION_ROLES_BY_STATUS
from app.enums.order_status import OrderStatus
from app.services.order_service import OrderService


@pytest.mark.parametrize(
    ("current_status", "new_status"),
    [
        (OrderStatus.PENDING, OrderStatus.PICKUP_SCHEDULED),
        (OrderStatus.PENDING, OrderStatus.CANCELLED),
        (OrderStatus.PICKUP_SCHEDULED, OrderStatus.PICKED_UP),
        (OrderStatus.PICKED_UP, OrderStatus.AT_FACILITY),
        (OrderStatus.AT_FACILITY, OrderStatus.UNDER_INSPECTION),
        (OrderStatus.PAID, OrderStatus.WASHING),
        (OrderStatus.WASHING, OrderStatus.WASHED),
        (OrderStatus.WASHED, OrderStatus.DRYING),
        (OrderStatus.DRYING, OrderStatus.QUALITY_CONTROL),
        (
            OrderStatus.QUALITY_CONTROL,
            OrderStatus.PACKAGED,
        ),
        (OrderStatus.PACKAGED, OrderStatus.READY_FOR_DELIVERY),
    ],
)
def test_allowed_order_status_transitions(
    current_status,
    new_status,
):
    order = MagicMock()
    order.id = 1
    order.items = [SimpleNamespace(id=1)]
    order.status = current_status.value
    session = MagicMock()
    session.scalar.return_value = order.id if new_status in OPERATION_ROLES_BY_STATUS else None

    with (
        patch("app.services.order_service.current_quality_results", return_value={1: "passed"}),
        patch(
            "app.services.order_service.OrderRepository.get_by_id",
            return_value=order,
        ),
        patch(
            "app.services.order_service.OrderRepository.update",
            side_effect=lambda session, updated_order: updated_order,
        ),
    ):
        result = OrderService.update_order_status(
            session,
            1,
            new_status,
        )

    assert result.status == new_status.value


@pytest.mark.parametrize(
    ("current_status", "new_status"),
    [
        (OrderStatus.DELIVERED, OrderStatus.WASHING),
        (OrderStatus.CANCELLED, OrderStatus.PICKUP_SCHEDULED),
        (OrderStatus.PRICE_REJECTED, OrderStatus.AWAITING_PAYMENT),
        (OrderStatus.UNDER_INSPECTION, OrderStatus.AWAITING_PRICE_APPROVAL),
        (OrderStatus.AWAITING_PRICE_APPROVAL, OrderStatus.PRICE_REJECTED),
        (
            OrderStatus.AWAITING_PRICE_APPROVAL,
            OrderStatus.AWAITING_PAYMENT,
        ),
        (OrderStatus.AWAITING_PAYMENT, OrderStatus.PAID),
        (OrderStatus.PAID, OrderStatus.DELIVERED),
        (OrderStatus.QUALITY_CONTROL, OrderStatus.OUT_FOR_DELIVERY),
        (OrderStatus.READY_FOR_DELIVERY, OrderStatus.OUT_FOR_DELIVERY),
        (OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED),
    ],
)
def test_forbidden_order_status_transitions(
    current_status,
    new_status,
):
    order = MagicMock()
    order.status = current_status.value

    with (
        patch(
            "app.services.order_service.OrderRepository.get_by_id",
            return_value=order,
        ),
        patch(
            "app.services.order_service.OrderRepository.update",
        ) as update_mock,
    ):
        with pytest.raises(ValueError, match="durumundan"):
            OrderService.update_order_status(
                MagicMock(),
                1,
                new_status,
            )

    update_mock.assert_not_called()
