FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir 'mt5linux==1.0.11' \
    && useradd --system --uid 10001 --no-create-home observer
COPY mt5_observer/ ./mt5_observer/
USER 10001:10001
EXPOSE 8084
CMD ["python", "-m", "mt5_observer.server"]
