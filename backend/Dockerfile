FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 unisport
COPY --chown=unisport:unisport app ./app
COPY --chown=unisport:unisport alembic ./alembic
COPY --chown=unisport:unisport alembic.ini ./alembic.ini
COPY --chown=unisport:unisport ops ./ops
USER unisport
# No migrations, seeding, policy changes or worker starts.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-proxy-headers"]
