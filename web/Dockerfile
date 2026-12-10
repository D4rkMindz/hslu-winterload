# syntax=docker/dockerfile:1
ARG NODE_VERSION=24

# Pinned to the build host platform: native toolchains (Tailwind oxide, rollup, esbuild) crash under QEMU.
FROM --platform=$BUILDPLATFORM node:${NODE_VERSION}-alpine AS base
WORKDIR /app
COPY package.json package-lock.json ./

FROM base AS dev
RUN npm install
EXPOSE 3000
CMD ["npm", "run", "dev"]

FROM base AS build
RUN npm ci
COPY . .
RUN npm run build

FROM node:${NODE_VERSION}-alpine AS production
WORKDIR /app
RUN addgroup --system --gid 1001 appuser && adduser --system --uid 1001 --ingroup appuser appuser
COPY --from=build /app/.output ./.output
ENV NODE_ENV=production NITRO_PORT=3000 NITRO_HOST=0.0.0.0
USER appuser
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- http://127.0.0.1:3000/api/healthz || exit 1
CMD ["node", ".output/server/index.mjs"]
