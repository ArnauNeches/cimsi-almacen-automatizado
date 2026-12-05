from prometheus_client import Counter, Gauge, Histogram

PROCESSED = Counter(
    "warehouse_robot_orders_processed_total", "Pedidos completados", ["robot"]
)
FAILED = Counter(
    "warehouse_robot_orders_failed_total", "Pedidos rechazados", ["robot", "reason"]
)
REQUEUED = Counter(
    "warehouse_robot_orders_requeued_total", "Pedidos reencolados", ["robot"]
)
IN_PROGRESS = Gauge(
    "warehouse_robot_order_in_progress", "Pedido en curso", ["robot"]
)
PROCESS_SECONDS = Histogram(
    "warehouse_robot_processing_seconds",
    "Tiempo de proceso de un pedido",
    ["robot"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
