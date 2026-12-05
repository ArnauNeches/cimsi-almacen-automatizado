from fastapi import APIRouter, HTTPException

from app.models import BatchRequest, Order, SimulatedError
from app.producer.config import (
    ORDERS_EXCHANGE,
    ORDERS_ROUTING_KEY,
    RABBITMQ_URL,
)
from app.producer.management import QueueStats, get_queue_stats
from app.producer.rabbit import RabbitPublisher

router = APIRouter()
publisher = RabbitPublisher(RABBITMQ_URL, ORDERS_EXCHANGE, ORDERS_ROUTING_KEY)


@router.post("/api/orders", status_code=202)
def create_order(order: Order) -> dict[str, str]:
    if not publisher.publish(order):
        raise HTTPException(status_code=503, detail="No se pudo publicar el pedido")
    return {"order_id": str(order.order_id)}


@router.post("/api/orders/batch", status_code=202)
def create_batch(batch: BatchRequest) -> dict[str, int]:
    for index in range(batch.count):
        inject_error = batch.error_every > 0 and (index + 1) % batch.error_every == 0
        order = Order(
            processing_ms=batch.processing_ms,
            simulate_error=(
                SimulatedError.PERMANENT if inject_error else SimulatedError.NONE
            ),
        )
        if not publisher.publish(order):
            raise HTTPException(status_code=503, detail="No se pudo publicar el pedido")
    return {"accepted_count": batch.count}


@router.get("/api/stats")
def stats() -> dict[str, dict[str, QueueStats]]:
    return {"queues": get_queue_stats()}


@router.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
def readiness() -> dict[str, str]:
    if not publisher.is_ready():
        raise HTTPException(status_code=503, detail="RabbitMQ no disponible")
    return {"status": "ready"}
