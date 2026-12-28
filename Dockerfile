FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS base
LABEL authors="Björn Pfoster"

# see https://github.com/astral-sh/uv-docker-example/blob/main/Dockerfile
# Setup a non-root user
RUN groupadd --system --gid 999 nonroot \
 && useradd --system --gid 999 --uid 999 --create-home nonroot

# LightGBM loads the OpenMP runtime (libgomp.so.1), which the slim base image leaves out
RUN apt-get update \
 && apt-get install --yes --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

# Install the project into `/app`
WORKDIR /app

# set timezone
RUN ln -sf /usr/share/zoneinfo/Europe/Zurich /etc/localtime

# Keeps Python from buffering stdout and stderr to avoid situations where
# the application crashes without emitting any logs due to buffering.
# UV_COMPILE_BYTECODE: Enable bytecode compilation
# UV_LINK_MODE: Copy from the cache instead of linking since it's a mounted volume
# UV_NO_DEV: Omit development dependencies
# UV_TOOL_BIN_DIR: Ensure installed tools can be executed out of the box
# GIT_PYTHON_REFRESH: MLflow looks for git to tag runs with the commit; the image has none, so no warnings.
ENV PYTHONUNBUFFERED=1 \
    GIT_PYTHON_REFRESH=quiet \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_TOOL_BIN_DIR=/usr/local/bin

# Install the project's dependencies using the lockfile and settings
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project

# Then, add the rest of the project source code and install it
# Installing separately from its dependencies allows optimal layer caching
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

# Place executables in the environment at the front of the path
ENV PATH="/app/.venv/bin:$PATH"

# The public UI's API (docs/plans/ui.md): the pipeline image plus the `api` dependency group.
FROM base AS api
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --group api
ARG GIT_SHA=local
ENV GIT_SHA=${GIT_SHA}
# A visitor waits on these calls: a hung MLflow gives a 503 within ~25 s, not after minutes of 120 s timeouts.
ENV MLFLOW_HTTP_REQUEST_TIMEOUT=10 MLFLOW_HTTP_REQUEST_MAX_RETRIES=1
# Fill the API's caches at start and every 30 minutes (winterload.api.warmup).
ENV WARMUP=1
RUN chown -R nonroot:nonroot /app
USER nonroot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]
CMD ["uvicorn", "winterload.api:app", "--host", "0.0.0.0", "--port", "8000"]

# Last stage, so `docker build .` and `docker compose build winterload` still produce the pipeline image.
FROM base AS pipeline

# The commit this image was built from. The image has no .git, so every MLflow run gets it from here
# (winterload.config: GIT_SHA). publish-image.yml passes it; local builds stay "local".
ARG GIT_SHA=local
ENV GIT_SHA=${GIT_SHA}

# nonroot needs to write into /app (e.g. requests_cache's sqlite file at the CWD)
RUN chown -R nonroot:nonroot /app

# Use the non-root user to run our application
USER nonroot

# Idle by default: `docker compose up` shouldn't trigger a pipeline run.
# Kestra (or `docker compose run winterload winterload <subcommand>`) overrides
# this command explicitly to invoke the CLI.
CMD ["sleep", "infinity"]