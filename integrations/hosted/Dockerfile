# Build from a clean, reviewed source directory. No credentials or user data.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY requirements.txt /app/requirements.txt
COPY integrations/hosted/requirements.txt /app/hosted-requirements.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements.txt -r hosted-requirements.txt
COPY config/ /app/config/
COPY schemas/ /app/schemas/
COPY src/ /app/src/
COPY tools/hermes_reader.py /app/tools/hermes_reader.py
COPY integrations/hosted/*.py /app/integrations/hosted/
RUN chmod -R a+rX,a-w /app
USER 65532:65532
CMD ["gunicorn", "--no-control-socket", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "1", "--timeout", "1350", "--graceful-timeout", "10", "integrations.hosted.google:application()"]
