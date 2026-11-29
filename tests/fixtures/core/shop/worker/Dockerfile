FROM python:3.11-slim
RUN useradd -m app
USER app
COPY worker.py .
CMD ["python", "worker.py"]
