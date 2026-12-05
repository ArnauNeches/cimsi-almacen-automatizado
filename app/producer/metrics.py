from prometheus_client import Counter, Histogram

PUBLISHED = Counter(
    "warehouse_orders_published_total", "Pedidos confirmados por RabbitMQ"
)
PUBLISH_FAILED = Counter(
    "warehouse_order_publish_failures_total", "Publicaciones no confirmadas"
)
PUBLISH_LATENCY = Histogram(
    "warehouse_order_publish_seconds", "Latencia de publicación"
)
