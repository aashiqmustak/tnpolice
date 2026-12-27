FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev && uv run playwright install --with-deps chromium
COPY backend ./backend
COPY --from=ui /ui/dist ./frontend/dist
COPY testsites ./testsites
WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-sync litestar --app app.main:app run --host 0.0.0.0 --port ${PORT:-8000}"]
