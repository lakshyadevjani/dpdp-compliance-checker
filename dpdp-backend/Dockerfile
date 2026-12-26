FROM node:22-slim AS frontend
WORKDIR /src
COPY dpdp-frontend/package*.json ./
RUN npm ci
COPY dpdp-frontend/ ./
ENV VITE_API_URL=/api
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR=/tmp/matplotlib \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 DPDP_MODEL_DIR=/opt/dpdp-model
COPY dpdp-backend/requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY dpdp-backend/. .
COPY data ./data
COPY --from=frontend /src/dist /app/frontend
RUN python -m services.semantic_model && useradd --create-home --uid 10001 reviewer \
    && mkdir -p /app/runtime && chown -R reviewer:reviewer /app/runtime /home/reviewer
USER reviewer
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
