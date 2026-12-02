FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY config ./config
COPY run.py .
ENV ATELIER_DB=/data/atelier.db
VOLUME ["/data"]
EXPOSE 5000
CMD ["python", "run.py", "--host", "0.0.0.0", "--port", "5000"]
