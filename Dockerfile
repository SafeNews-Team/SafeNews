FROM node:24-bookworm-slim AS build
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_SUPABASE_URL
ARG VITE_SUPABASE_PUBLISHABLE_KEY
RUN test -n "$VITE_SUPABASE_URL" && test -n "$VITE_SUPABASE_PUBLISHABLE_KEY" && npm run build
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY backend/requirements-integration.txt backend/
COPY backend/database/requirements.txt backend/database/
RUN pip install --no-cache-dir -r backend/requirements-integration.txt
COPY backend/ backend/
COPY --from=build /ui/dist frontend/dist
USER 10001
CMD ["sh","-c","exec python -m uvicorn backend.cloud:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log"]
