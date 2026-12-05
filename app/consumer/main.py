import logging
import os
import signal

from prometheus_client import start_http_server

from app.consumer.config import METRICS_PORT
from app.consumer.worker import RobotWorker

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logging.getLogger("pika").setLevel(logging.WARNING)


def main() -> None:
    start_http_server(METRICS_PORT)
    worker = RobotWorker()
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run()


if __name__ == "__main__":
    main()
