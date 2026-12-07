# SmartDesk web: the built screens, served by Nginx over HTTPS.
FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:stable-alpine
# Our own configuration only; no default site.
RUN rm -f /etc/nginx/conf.d/*.conf
# Filled in at start: only ${PUBLIC_...} is replaced, never Nginx's own $host, $uri ...
COPY nginx/smartdesk.conf.template /etc/nginx/templates/smartdesk.conf.template
ENV PUBLIC_HTTPS_PORT=443 \
    NGINX_ENVSUBST_FILTER=^PUBLIC_
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80 443
