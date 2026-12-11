FROM python:3.12-slim
WORKDIR /app
COPY requirements-prod.txt .
RUN pip install --no-cache-dir -r requirements-prod.txt
COPY api ./api
COPY src ./src
COPY artifacts/stacked_crf_v1 ./artifacts/stacked_crf_v1
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]