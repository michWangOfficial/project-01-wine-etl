# Base runtime: use the same Python minor version as the local project.
FROM python:3.13-slim

# Dependencies: install the exact packages recorded in the project lock file.
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv
RUN useradd --create-home app
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

# Application: include fixed samples, expected outputs, and all automated checks.
COPY src/ ./src/
COPY data/sample/ ./data/sample/
COPY expected/ ./expected/
COPY tests/ ./tests/

# Environment: use the installed interpreter and make source imports available.
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/src"
ENV PYTHONDONTWRITEBYTECODE=1

# Execution: run as an ordinary user with default sample input and mounted output.
USER app
ENTRYPOINT ["python", "/app/src/pipeline.py"]
CMD ["/app/data/sample/winequality-red.csv", "/app/data/sample/winequality-white.csv", "/app/output"]
