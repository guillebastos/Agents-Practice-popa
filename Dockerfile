FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EXPENSE_TRACKER_STORAGE=/data/store.json

COPY expense_tracker/ ./expense_tracker/
COPY tests/ ./tests/

VOLUME ["/data"]

ENTRYPOINT ["python", "-m", "expense_tracker"]
