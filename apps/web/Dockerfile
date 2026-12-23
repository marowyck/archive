# syntax=docker/dockerfile:1.7
FROM node:24-alpine AS build
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
# Next.js writes the address of the API into the build.
ARG ARCHIVE_API_URL=http://api:8000
ENV NEXT_TELEMETRY_DISABLED=1 ARCHIVE_API_URL=$ARCHIVE_API_URL
RUN pnpm build

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
COPY forwarded.cjs ./
USER node
CMD ["node", "--require", "./forwarded.cjs", "server.js"]
