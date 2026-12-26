FROM python:3.11-slim
WORKDIR /app
COPY dpdp-backend/requirements*.txt ./
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch && pip install --no-cache-dir -r requirements.txt
COPY dpdp-backend/. .
COPY data ./data
RUN useradd --create-home --uid 10001 reviewer && mkdir -p /app/reports /app/runtime && chown -R reviewer:reviewer /app
USER reviewer
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
