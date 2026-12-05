FROM python:3.12.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

COPY consumer/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --requirement /tmp/requirements.txt

COPY __init__.py /workspace/app/__init__.py
COPY models.py /workspace/app/models.py
COPY consumer/*.py /workspace/app/consumer/

USER 10001:10001
CMD ["python", "-m", "app.consumer.main"]

