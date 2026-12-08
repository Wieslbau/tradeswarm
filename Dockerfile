FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN useradd --system --uid 10001 --no-create-home tradeswarm
COPY --chown=10001:10001 tradeswarm/ ./tradeswarm/
COPY --chown=10001:10001 static/ ./static/
USER 10001:10001

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=2).read()" || exit 1

CMD ["python", "-m", "tradeswarm", "--host", "0.0.0.0", "--port", "8000"]
