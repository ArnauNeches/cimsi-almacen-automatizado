FROM python:3.12.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

COPY producer/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --requirement /tmp/requirements.txt

COPY __init__.py /workspace/app/__init__.py
COPY models.py /workspace/app/models.py
COPY producer/*.py /workspace/app/producer/
COPY producer/web /workspace/app/producer/web

USER 10001:10001
CMD ["uvicorn", "app.producer.app:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]

