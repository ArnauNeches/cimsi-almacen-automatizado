import os

RABBITMQ_URL = os.getenv(
    "RABBITMQ_URL", "amqp://warehouse:warehouse@localhost:5672/warehouse"
)
RABBITMQ_HTTP_URL = os.getenv("RABBITMQ_HTTP_URL", "http://localhost:15672")
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "warehouse")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "warehouse")
ORDERS_EXCHANGE = os.getenv("ORDERS_EXCHANGE", "orders.direct")
ORDERS_ROUTING_KEY = os.getenv("ORDERS_ROUTING_KEY", "order.created")
