FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM caddy:2-alpine AS production
COPY --from=build /app/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile

FROM build AS local
RUN mkdir -p node_modules/.vite-temp && chown node:node node_modules/.vite-temp
USER node
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "5173"]
