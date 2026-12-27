FROM node:22-slim AS ui
WORKDIR /ui
COPY client/package*.json ./
RUN npm ci --no-audit --no-fund
COPY client/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev && uv run playwright install --with-deps chromium
COPY server ./server
COPY --from=ui /ui/dist ./client/dist
COPY testsites ./testsites
WORKDIR /app/server
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-sync litestar --app app.main:app run --host 0.0.0.0 --port ${PORT:-8000}"]
