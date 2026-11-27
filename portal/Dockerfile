FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
ENV PORT=8080
ENV HOSTNAME=0.0.0.0
RUN adduser -D -u 10001 clouddesk
COPY --from=build --chown=clouddesk:clouddesk /app/.next/standalone ./
COPY --from=build --chown=clouddesk:clouddesk /app/.next/static ./.next/static
USER 10001
EXPOSE 8080
CMD ["node", "server.js"]
