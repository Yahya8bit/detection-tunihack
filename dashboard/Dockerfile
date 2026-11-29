# Build from the repository root:  docker build -f dashboard/Dockerfile -t tunance-dashboard .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DASHBOARD_DATA_DIR=/var/lib/tunance

WORKDIR /app

COPY dashboard/requirements.txt dashboard/requirements.txt
RUN pip install --no-cache-dir -r dashboard/requirements.txt

COPY tunance/ tunance/
COPY data/ data/
COPY scripts/ scripts/
COPY dashboard/ dashboard/

RUN useradd --system --uid 10001 tunance \
    && mkdir -p /var/lib/tunance \
    && chown tunance /var/lib/tunance
USER tunance

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health', timeout=2)" || exit 1

CMD ["uvicorn", "dashboard.api:app", "--host", "0.0.0.0", "--port", "8000"]
