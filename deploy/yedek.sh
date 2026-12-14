#!/bin/sh
# Harita veritabanının günlük yedeği (sunucuda cron: 30 3 * * * /opt/harita/deploy/yedek.sh).
# /opt/harita/yedekler/ altına sıkıştırılmış SQL yazar, 30 günden eskileri siler.
# Geri yükleme: gunzip -c yedek.sql.gz | docker compose exec -T db psql -U harita harita
set -eu
cd "$(dirname "$0")"
KLASOR=/opt/harita/yedekler
mkdir -p "$KLASOR"
# Kullanıcı/veritabanı adı konteynerin kendi ortamından okunur (.env kabukla okunamaz: "Ad <e-posta>" satırı)
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$KLASOR/harita-$(date +%Y-%m-%d).sql.gz"
find "$KLASOR" -name 'harita-*.sql.gz' -mtime +30 -delete
