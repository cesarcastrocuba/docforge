FROM mcr.microsoft.com/devcontainers/python:1-3.12-bookworm

# Install OS dependencies for PDF, DOCX, and typography rendering
RUN apt-get update && export DEBIAN_FRONTEND=noninteractive \
    && apt-get install -y --no-install-recommends \
        poppler-utils \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libcairo2 \
        libgdk-pixbuf-2.0-0 \
        libffi-dev \
        shared-mime-info \
        libreoffice-writer-nogui \
        libreoffice-impress-nogui \
        libreoffice-calc-nogui \
        fonts-liberation \
        fonts-dejavu-core \
        hunspell-en-us \
        hunspell-es \
        tesseract-ocr \
        tesseract-ocr-spa \
        tesseract-ocr-eng \
    && apt-get clean -y && rm -rf /var/lib/apt/lists/*

# Install uv for fast deterministic dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy
