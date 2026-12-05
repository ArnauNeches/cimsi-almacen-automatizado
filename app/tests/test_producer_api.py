import pytest
from fastapi import HTTPException

from app.models import BatchRequest, Order
from app.producer import routes
from app.producer.rabbit import RabbitPublisher


class FakePublisher:
    def __init__(self, succeeds: bool = True) -> None:
        self.orders: list[Order] = []
        self.succeeds = succeeds

    def publish(self, order: Order) -> bool:
        self.orders.append(order)
        return self.succeeds


class ConfirmingChannel:
    def __init__(self) -> None:
        self.published = False

    def basic_publish(self, **_kwargs) -> None:
        self.published = True


def test_publisher_treats_no_exception_as_confirmation(monkeypatch) -> None:
    publisher = RabbitPublisher("amqp://unused", "exchange", "routing-key")
    channel = ConfirmingChannel()
    monkeypatch.setattr(publisher, "_connect", lambda: channel)

    publisher.publish(Order())

    assert channel.published is True


def test_publisher_handles_network_error(monkeypatch) -> None:
    publisher = RabbitPublisher("amqp://unused", "exchange", "routing-key")

    def connection_fails() -> None:
        raise OSError

    monkeypatch.setattr(publisher, "_connect", connection_fails)
    monkeypatch.setattr("app.producer.rabbit.time.sleep", lambda _: None)

    assert publisher.publish(Order()) is False


def test_create_order_publishes_message(monkeypatch) -> None:
    fake = FakePublisher()
    monkeypatch.setattr(routes, "publisher", fake)
    response = routes.create_order(Order(processing_ms=100))

    assert "order_id" in response
    assert len(fake.orders) == 1
    assert fake.orders[0].processing_ms == 100


def test_create_order_returns_503_when_publish_fails(monkeypatch) -> None:
    monkeypatch.setattr(routes, "publisher", FakePublisher(succeeds=False))

    with pytest.raises(HTTPException) as error:
        routes.create_order(Order())

    assert error.value.status_code == 503


def test_batch_generates_requested_number_of_orders(monkeypatch) -> None:
    fake = FakePublisher()
    monkeypatch.setattr(routes, "publisher", fake)
    response = routes.create_batch(BatchRequest(count=4, processing_ms=100))

    assert response["accepted_count"] == 4
    assert len(fake.orders) == 4

