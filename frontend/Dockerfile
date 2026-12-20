FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt
COPY app.py .
COPY templates ./templates
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
RUN useradd --system --uid 10001 shop
USER 10001
EXPOSE 5000
# One process with threads, so /metrics counts every request the pod served.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "--timeout", "90", "app:app"]
