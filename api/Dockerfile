# Harita API (Django + gunicorn). deploy/docker-compose.yml ile çalışır; ayarlar ortam değişkeninden (deploy/.env).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# Yönetim paneli statik dosyaları (WhiteNoise sunar); derlemede gizli anahtar gerekmez
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput

RUN useradd --create-home --uid 10001 harita
USER harita

EXPOSE 8000
# Her açılışta bekleyen migration'lar uygulanır, sonra gunicorn
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn harita_api.wsgi -b 0.0.0.0:8000 -w 3 --timeout 60 --access-logfile -"]
