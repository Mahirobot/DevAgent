# syntax=docker/dockerfile:1

# ---- builder: install DevAgent and its dependencies into an isolated prefix ----
FROM python:3.11-slim AS builder
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

# ---- runtime: copy only the installed package, no build toolchain ----
FROM python:3.11-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/usr/local/bin:$PATH
COPY --from=builder /install /usr/local
ENTRYPOINT ["devagent"]
