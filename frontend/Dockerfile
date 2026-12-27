FROM node:22-alpine AS build
WORKDIR /app

ARG VITE_COMMERCE_API_URL=http://localhost:8000
ARG VITE_AGENT_API_URL=http://localhost:8002
ENV VITE_COMMERCE_API_URL=$VITE_COMMERCE_API_URL
ENV VITE_AGENT_API_URL=$VITE_AGENT_API_URL

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
