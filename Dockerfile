FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . /app

ENV DATA_MODE=real
ENV PORT=8000

CMD python scripts/build_dashboard_json.py && \
    python -m http.server ${PORT} --directory web_kpi
