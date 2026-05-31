FROM python:3.11-slim
WORKDIR /app
COPY backend/app ./app
COPY data ./data
RUN mkdir -p /app/storage
CMD ["sh", "-c", "python -m app.seed && tail -f /dev/null"]
