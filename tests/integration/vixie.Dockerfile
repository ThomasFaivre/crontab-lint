FROM debian:trixie-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends cron faketime \
    && rm -rf /var/lib/apt/lists/*
