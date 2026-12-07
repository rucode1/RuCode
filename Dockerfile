FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir fastapi uvicorn websockets flask aiohttp
CMD ["python", "server.py"]
