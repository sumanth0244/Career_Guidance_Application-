# Multi-stage Dockerfile for SkillForge AI (Frontend + FastAPI Backend)
FROM node:20-slim AS frontend-builder
WORKDIR /build/frontend
COPY workspace_SkillForgeAI/frontend/package*.json ./
RUN npm ci
COPY workspace_SkillForgeAI/frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY workspace_SkillForgeAI/backend/requirements.txt /app/workspace_SkillForgeAI/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/workspace_SkillForgeAI/backend/requirements.txt

COPY workspace_SkillForgeAI/backend /app/workspace_SkillForgeAI/backend
COPY workspace_SkillForgeAI/data /app/workspace_SkillForgeAI/data
COPY --from=frontend-builder /build/frontend/dist /app/workspace_SkillForgeAI/frontend/dist

WORKDIR /app/workspace_SkillForgeAI/backend
EXPOSE 8002
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8002}"]
