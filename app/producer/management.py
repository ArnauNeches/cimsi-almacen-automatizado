import httpx

from app.producer.config import (
    RABBITMQ_HTTP_URL,
    RABBITMQ_PASSWORD,
    RABBITMQ_USER,
)

QueueStats = dict[str, int | str]


def get_queue_stats() -> dict[str, QueueStats]:
    queues: dict[str, QueueStats] = {}
    with httpx.Client(auth=(RABBITMQ_USER, RABBITMQ_PASSWORD), timeout=4.0) as client:
        for queue in ("orders.ready", "orders.dead"):
            try:
                response = client.get(f"{RABBITMQ_HTTP_URL}/api/queues/warehouse/{queue}")
                response.raise_for_status()
                data = response.json()
                queues[queue] = {
                    "ready": data.get("messages_ready", 0),
                    "unacked": data.get("messages_unacknowledged", 0),
                    "consumers": data.get("consumers", 0),
                    "total": data.get("messages", 0),
                }
            except (httpx.HTTPError, ValueError) as exc:
                queues[queue] = {"error": str(exc)}
    return queues
