FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -e .
CMD ["uvicorn", "redpill_dpi.mock_upi:app", "--host", "0.0.0.0", "--port", "8001"]
