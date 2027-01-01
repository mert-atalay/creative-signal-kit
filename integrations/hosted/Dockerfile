# Build from a clean, reviewed source directory. No credentials or user data.
# The plain build makes the image for main reviews. Add --target with-hermes for advice.
FROM python:3.13-slim AS review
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

# The adviser has its own Python and its own locked packages, like a local install.
FROM python:3.13-slim AS hermes
ARG HERMES_TAG=v1.1.2
ARG HERMES_COMMIT=d8778557d325ba4ad5c7da02ec9717c7e7b72e66
ENV UV_PYTHON_INSTALL_DIR=/opt/hermes/python UV_PYTHON_PREFERENCE=only-managed UV_LINK_MODE=copy
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir --no-deps uv==0.10.0
RUN git clone --depth 1 --branch "$HERMES_TAG" https://github.com/NousResearch/hermes-agent.git /opt/hermes/src \
  && test "$(git -C /opt/hermes/src rev-parse HEAD)" = "$HERMES_COMMIT" \
  && cd /opt/hermes/src && uv sync --locked --python 3.14 --no-dev \
  && rm -rf /opt/hermes/src/.git && chmod -R a+rX,a-w /opt/hermes

FROM review AS with-hermes
COPY --from=hermes /opt/hermes /opt/hermes
ENV CSK_HERMES_ROOT=/opt/hermes/src CSK_HERMES_PYTHON=/opt/hermes/src/.venv/bin/python

# Last on purpose. A build command from before this file had targets makes the same image.
FROM review
