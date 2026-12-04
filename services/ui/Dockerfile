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

FROM nginx:alpine-slim
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
