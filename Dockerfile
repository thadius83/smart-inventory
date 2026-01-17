# Stage 1: Build frontend
FROM node:20-alpine AS frontend-builder

WORKDIR /app/frontend

# Build argument for frontend API key (passed from docker-compose)
ARG VITE_FRONTEND_API_KEY=sk_frontend_dev_key
ENV VITE_FRONTEND_API_KEY=$VITE_FRONTEND_API_KEY

# Copy package files
COPY frontend/package*.json ./

# Install dependencies
RUN npm ci --legacy-peer-deps

# Copy frontend source
COPY frontend/ ./

# Build for production (VITE_ env vars are baked in at build time)
RUN npm run build

# Stage 2: Runtime with nginx + python
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies including nginx
RUN apt-get update && apt-get install -y \
    curl \
    nginx \
    supervisor \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements
COPY backend/requirements.txt ./backend/

# Install Python dependencies
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy backend code
COPY backend/ ./backend/

# Copy frontend build from stage 1 to nginx directory
COPY --from=frontend-builder /app/frontend/build /var/www/html

# Create data directory
RUN mkdir -p /app/data /app/backend/uploads

# Configure nginx to proxy API requests to backend
RUN echo 'server {\n\
    listen 8080;\n\
    root /var/www/html;\n\
    index index.html;\n\
\n\
    # Proxy API requests to backend\n\
    location /api/ {\n\
        proxy_pass http://localhost:8081;\n\
        proxy_set_header Host $host;\n\
        proxy_set_header X-Real-IP $remote_addr;\n\
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n\
        proxy_set_header X-Forwarded-Proto $scheme;\n\
    }\n\
\n\
    # Proxy uploads to backend\n\
    location /uploads/ {\n\
        proxy_pass http://localhost:8081/uploads/;\n\
    }\n\
\n\
    # Proxy docs to backend\n\
    location /docs {\n\
        proxy_pass http://localhost:8081/docs;\n\
    }\n\
\n\
    location /redoc {\n\
        proxy_pass http://localhost:8081/redoc;\n\
    }\n\
\n\
    location /openapi.json {\n\
        proxy_pass http://localhost:8081/openapi.json;\n\
    }\n\
\n\
    # Health check\n\
    location /health {\n\
        proxy_pass http://localhost:8081/health;\n\
    }\n\
\n\
    # Frontend SPA - serve index.html for all other routes\n\
    location / {\n\
        try_files $uri $uri/ /index.html;\n\
    }\n\
}\n' > /etc/nginx/sites-available/default

# Configure supervisord to run both processes
RUN echo '[supervisord]\n\
nodaemon=true\n\
logfile=/var/log/supervisord.log\n\
pidfile=/var/run/supervisord.pid\n\
\n\
[program:nginx]\n\
command=nginx -g "daemon off;"\n\
stdout_logfile=/dev/stdout\n\
stdout_logfile_maxbytes=0\n\
stderr_logfile=/dev/stderr\n\
stderr_logfile_maxbytes=0\n\
autorestart=true\n\
\n\
[program:backend]\n\
command=uvicorn app.main:app --host 127.0.0.1 --port 8081\n\
directory=/app/backend\n\
stdout_logfile=/dev/stdout\n\
stdout_logfile_maxbytes=0\n\
stderr_logfile=/dev/stderr\n\
stderr_logfile_maxbytes=0\n\
autorestart=true\n' > /etc/supervisor/conf.d/supervisord.conf

# Environment defaults
ENV DATABASE_URL=sqlite:////app/data/inventory.db
ENV PYTHONUNBUFFERED=1

# Expose only nginx port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Run supervisord to manage both processes
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
