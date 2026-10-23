FROM node:22-slim
RUN corepack enable
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
ARG DOSEFRAME_API_URL
ENV DOSEFRAME_API_URL=$DOSEFRAME_API_URL
RUN pnpm build
EXPOSE 3000
CMD ["pnpm", "start", "-p", "3000"]
