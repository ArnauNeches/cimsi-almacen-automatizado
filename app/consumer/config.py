import os
import socket

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL", "amqp://warehouse:warehouse@localhost:5672/warehouse"
)
ORDERS_QUEUE = os.getenv("ORDERS_QUEUE", "orders.ready")
ROBOT_ID = os.getenv("ROBOT_ID", socket.gethostname())
METRICS_PORT = int(os.getenv("METRICS_PORT", "8000"))
