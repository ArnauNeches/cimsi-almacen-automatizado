import logging
import threading
import time

import pika
from pika.adapters.blocking_connection import BlockingChannel

from app.models import Order
from app.producer.metrics import PUBLISHED, PUBLISH_FAILED, PUBLISH_LATENCY

LOGGER = logging.getLogger(__name__)


class RabbitPublisher:
    """Publicador AMQP con confirmación y reconexión controlada."""

    def __init__(self, url: str, exchange: str, routing_key: str) -> None:
        self.url = url
        self.exchange = exchange
        self.routing_key = routing_key
        self._connection: pika.BlockingConnection | None = None
        self._channel: BlockingChannel | None = None
        self._lock = threading.Lock()

    def _connect(self) -> BlockingChannel:
        if (
            self._connection
            and self._connection.is_open
            and self._channel
            and self._channel.is_open
        ):
            return self._channel
        parameters = pika.URLParameters(self.url)
        parameters.heartbeat = 30
        parameters.blocked_connection_timeout = 20
        self._connection = pika.BlockingConnection(parameters)
        self._channel = self._connection.channel()
        self._channel.confirm_delivery()
        return self._channel

    def publish(self, order: Order) -> bool:
        body = order.model_dump_json().encode("utf-8")
        with PUBLISH_LATENCY.time(), self._lock:
            for attempt in range(1, 4):
                try:
                    channel = self._connect()
                    channel.basic_publish(
                        exchange=self.exchange,
                        routing_key=self.routing_key,
                        body=body,
                        properties=pika.BasicProperties(
                            content_type="application/json",
                            delivery_mode=pika.DeliveryMode.Persistent,
                        ),
                        mandatory=True,
                    )
                    PUBLISHED.inc()
                    return True
                except (pika.exceptions.AMQPError, OSError) as exc:
                    LOGGER.warning(
                        "Publicación fallida, intento %s/3: %s", attempt, exc
                    )
                    self._close()
                    if attempt < 3:
                        time.sleep(attempt)

        PUBLISH_FAILED.inc()
        return False

    def _close(self) -> None:
        try:
            if self._connection and self._connection.is_open:
                self._connection.close()
        except (pika.exceptions.AMQPError, OSError):
            LOGGER.exception("Error al cerrar la conexión AMQP")
        finally:
            self._channel = None
            self._connection = None

    def is_ready(self) -> bool:
        with self._lock:
            try:
                if self._connection and self._connection.is_open:
                    self._connection.process_data_events(time_limit=0)
                self._connect()
                return True
            except (pika.exceptions.AMQPError, OSError):
                self._close()
                return False

