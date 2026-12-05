import pytest

from app.models import Order, SimulatedError
from app.consumer.worker import RobotWorker


class FakeChannel:
    def __init__(self) -> None:
        self.acked = False
        self.requeue = None

    def basic_ack(self, _delivery_tag) -> None:
        self.acked = True

    def basic_reject(self, _delivery_tag, requeue: bool) -> None:
        self.requeue = requeue


class Delivery:
    delivery_tag = 1


@pytest.mark.parametrize(
    ("error", "acked", "requeue"),
    [
        (SimulatedError.NONE, True, None),
        (SimulatedError.TRANSIENT, False, True),
        (SimulatedError.PERMANENT, False, False),
    ],
)
def test_robot_acknowledgement(error, acked, requeue, monkeypatch) -> None:
    monkeypatch.setattr("app.consumer.worker.time.sleep", lambda _: None)
    order = Order(simulate_error=error)
    channel = FakeChannel()

    RobotWorker().process(channel, Delivery(), None, order.model_dump_json().encode())

    assert channel.acked is acked
    assert channel.requeue is requeue
