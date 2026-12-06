# Security scanning step (Trivy):
# Run Trivy vulnerability scan before deploying UI image:
#   trivy image --severity HIGH,CRITICAL idea-validator-ui:latest
# Scan notes:
# - Multi-stage build isolates Node.js build toolchain from final runtime
# - Minimal attack surface using nginx:alpine-slim

FROM node:20-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --silent
COPY . .
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine-slim
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
# Writes config.js from API_URL each time the container starts.
# config.js is rewritten at start, so the nginx user (101) must own the web root.
USER root
# The 1.27 base ships OpenSSL 3.3.3 (CVE-2026-31789, critical). Take the fixed build.
RUN apk upgrade --no-cache libcrypto3 libssl3
COPY write-config.sh /docker-entrypoint.d/40-write-config.sh
RUN sed -i 's/\r$//' /docker-entrypoint.d/40-write-config.sh && chmod +x /docker-entrypoint.d/40-write-config.sh
RUN chown -R 101:101 /usr/share/nginx/html
USER 101
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
