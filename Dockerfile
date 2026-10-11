# syntax=docker/dockerfile:1

# ---- base: manifest only, so dependency layers cache well ----
FROM node:22-alpine AS base
WORKDIR /usr/src/app
COPY package*.json ./

# ---- development: hot reload, source is bind-mounted by docker compose ----
FROM base AS development
RUN npm ci
COPY tsconfig*.json nest-cli.json ./
COPY src ./src
CMD ["npm", "run", "start:dev"]

# ---- build: compile and drop dev dependencies ----
FROM base AS build
RUN npm ci
COPY tsconfig*.json nest-cli.json ./
COPY src ./src
RUN npm run build && npm prune --omit=dev

# ---- production: compiled output and runtime dependencies only ----
FROM node:22-alpine AS production
ENV NODE_ENV=production
WORKDIR /usr/src/app
COPY --from=build --chown=node:node /usr/src/app/node_modules ./node_modules
COPY --from=build --chown=node:node /usr/src/app/dist ./dist
COPY --chown=node:node package*.json ./
USER node
EXPOSE 3100
CMD ["node", "dist/main"]
