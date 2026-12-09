# syntax=docker/dockerfile:1

# The Node line of the frontend build. This is the one place that names it: the CI job of
# the frontend reads this line. SvelteKit 3 needs Node 22.17 or later.
ARG NODE_VERSION=24
# The Home Assistant Python base image. Its tag names the Python and the Alpine line. The
# Python line must match requires-python in pyproject.toml and .python-version.
ARG PYTHON_BASE=ghcr.io/home-assistant/base-python:3.13-alpine3.24

# The frontend stage builds static files, so one build serves every platform.
FROM --platform=$BUILDPLATFORM node:${NODE_VERSION}-alpine AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend ./
RUN npm run build && test -f build/index.html

# The venv stage installs the locked dependencies and the package into /opt/venv. The path
# is the same in the final stage, because a venv holds absolute paths. Alpine has wheels
# (musllinux) for aiohttp, so no compiler is needed.
FROM ${PYTHON_BASE} AS venv
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON_PREFERENCE=only-system \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
WORKDIR /src
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

# The Home Assistant App image. The Supervisor reads io.hass.version to match the image to
# the version in the config.yaml of the App. The stable and the beta App run this image.
# No io.hass.arch: one manifest serves both platforms and the Supervisor takes the platform
# from the image itself.
FROM ${PYTHON_BASE}
COPY --from=venv /opt/venv /opt/venv
COPY --from=frontend /src/frontend/build /app/web
ENV PATH=/opt/venv/bin:$PATH \
    OAP_WEB=/app/web \
    PYTHONUNBUFFERED=1
# /data is the persistent volume of the App: options.json and the snapshots.
WORKDIR /data
ARG VERSION=dev
LABEL io.hass.type="app" io.hass.version="${VERSION}"
CMD ["python", "-m", "open_amica_prog.server"]
