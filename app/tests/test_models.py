import pytest
from pydantic import ValidationError

from app.models import BatchRequest, Order


def test_order_defaults_are_valid() -> None:
    order = Order()
    assert order.processing_ms == 1000


def test_order_rejects_invalid_processing_time() -> None:
    with pytest.raises(ValidationError):
        Order(processing_ms=0)


def test_batch_has_safe_limit() -> None:
    with pytest.raises(ValidationError):
        BatchRequest(count=1001)

