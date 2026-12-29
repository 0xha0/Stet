# Two images from one file: `full` brings TeX Live along; `light` uses one that is mounted at /texlive.
#   docker build .                                docker build --build-arg VARIANT=light .
# Base images are pinned by digest: with the layers below cached, a rebuild after a code change is offline.
ARG VARIANT=full

FROM node:26-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS pages
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM texlive/texlive:latest@sha256:f6230672f0f2dacc4d1a1393dfb6e70a43ee5713276d6863fb3f2197ac1ba1ef AS full
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils python3 python3-venv tzdata \
    && rm -rf /var/lib/apt/lists/*

# What TeX Live's programs expect from the system: Perl for latexmk, fontconfig for xetex, Ghostscript for EPS figures.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS light
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        fontconfig ghostscript perl poppler-utils python3 python3-venv tzdata \
    && rm -rf /var/lib/apt/lists/*
ENV PATH=/texlive/bin/x86_64-linux:/texlive/bin/aarch64-linux:$PATH

FROM ${VARIANT}
COPY --from=ghcr.io/astral-sh/uv:latest@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /usr/local/bin/uv

ENV UV_PYTHON=/usr/bin/python3 UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /app
COPY pyproject.toml uv.lock LICENSE ./
# The package is installed editable, so it only points at /app/src and code changes stop at the COPY below.
RUN mkdir -p src/stet && touch src/stet/__init__.py README.md && uv sync --frozen --no-dev
COPY src ./src
COPY --from=pages /app/src/stet/web/dist ./src/stet/web/dist

ENV PATH=/app/.venv/bin:$PATH STET_HOME=/state
EXPOSE 6281
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:6281/api/home', timeout=3)"
CMD ["stet", "serve", "--host", "0.0.0.0"]
