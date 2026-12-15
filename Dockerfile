# Flexoryn AI: one image that serves the website AND the API from a single address.
#   docker build -t flexoryn-ai .
#   docker run -p 8000:8000 --env-file backend/.env.production flexoryn-ai
# Stage 1 builds the React app; stage 2 is Django + gunicorn with the built app copied in.

FROM node:20-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Same-origin: leave VITE_API_BASE_URL empty so the app calls /api on whatever address it is served from.
ENV VITE_API_BASE_URL=""
RUN npm run build

FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    DJANGO_DEBUG=false FRONTEND_DIST=/app/web PRIVATE_MEDIA_ROOT=/data/private_media MEDIA_ROOT=/data/media PORT=8000
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY --from=web /web/dist /app/web
RUN useradd --create-home --uid 10001 flexoryn && mkdir -p /data/media /data/private_media && chown -R flexoryn /data /app
USER flexoryn
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/health/' % os.environ.get('PORT','8000'), timeout=4)" || exit 1
CMD ["bash", "startup.sh"]
