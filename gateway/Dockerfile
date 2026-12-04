FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY egress_gateway ./egress_gateway
COPY upstreams.json .

RUN useradd --system --uid 10002 gateway
USER gateway

ENV PYTHONUNBUFFERED=1 \
    UPSTREAMS_FILE=/app/upstreams.json

# Docker lets unprivileged processes bind low ports inside the container.
EXPOSE 80
CMD ["python", "-m", "egress_gateway"]
