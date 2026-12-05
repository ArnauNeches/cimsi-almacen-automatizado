import logging
import time

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pydantic import ValidationError

from app.models import Order, SimulatedError
from app.consumer.config import ORDERS_QUEUE, RABBITMQ_URL, ROBOT_ID
from app.consumer.metrics import FAILED, IN_PROGRESS, PROCESSED, PROCESS_SECONDS, REQUEUED

LOGGER = logging.getLogger(__name__)


class RobotWorker:
    def __init__(self) -> None:
        self.stopped = False
        self.connection: pika.BlockingConnection | None = None
        self.channel: BlockingChannel | None = None

    def stop(self, _signal_number: int, _frame: object) -> None:
        LOGGER.info("Parada solicitada para %s", ROBOT_ID)
        self.stopped = True
        if self.connection and self.connection.is_open and self.channel:
            self.connection.add_callback_threadsafe(self.channel.stop_consuming)

    def process(
        self,
        channel: BlockingChannel,
        method: pika.spec.Basic.Deliver,
        _properties: object,
        body: bytes,
    ) -> None:
        try:
            order = Order.model_validate_json(body)
        except ValidationError as exc:
            LOGGER.error("Pedido inválido: %s", exc)
            FAILED.labels(ROBOT_ID, "validation").inc()
            channel.basic_reject(method.delivery_tag, requeue=False)
            return

        IN_PROGRESS.labels(ROBOT_ID).set(1)
        try:
            LOGGER.info("Procesando pedido=%s", order.order_id)
            with PROCESS_SECONDS.labels(ROBOT_ID).time():
                time.sleep(order.processing_ms / 1000)
            if order.simulate_error == SimulatedError.NONE:
                channel.basic_ack(method.delivery_tag)
                PROCESSED.labels(ROBOT_ID).inc()
                LOGGER.info("Pedido completado=%s", order.order_id)
            elif order.simulate_error == SimulatedError.TRANSIENT:
                channel.basic_reject(method.delivery_tag, requeue=True)
                REQUEUED.labels(ROBOT_ID).inc()
                LOGGER.warning("Fallo transitorio; pedido reencolado=%s", order.order_id)
            else:
                channel.basic_reject(method.delivery_tag, requeue=False)
                FAILED.labels(ROBOT_ID, "permanent").inc()
                LOGGER.warning("Pedido enviado a DLQ=%s", order.order_id)
        finally:
            IN_PROGRESS.labels(ROBOT_ID).set(0)

    def _consume(self) -> None:
        parameters = pika.URLParameters(RABBITMQ_URL)
        parameters.heartbeat = 30
        parameters.blocked_connection_timeout = 20
        self.connection = pika.BlockingConnection(parameters)
        self.channel = self.connection.channel()
        self.channel.basic_qos(prefetch_count=1)
        self.channel.basic_consume(ORDERS_QUEUE, self.process, auto_ack=False)
        LOGGER.info("Robot %s preparado", ROBOT_ID)
        self.channel.start_consuming()

    def run(self) -> None:
        delay = 1
        while not self.stopped:
            try:
                self._consume()
                delay = 1
            except (pika.exceptions.AMQPError, OSError) as exc:
                if self.stopped:
                    break
                LOGGER.error("Conexión AMQP interrumpida: %s; reintento en %ss", exc, delay)
                time.sleep(delay)
                delay = min(delay * 2, 30)
            finally:
                if self.connection and self.connection.is_open:
                    self.connection.close()

