#!/bin/sh
# Siteyi ve API'yi Altun VDS'e gönderir (kurulum ve ayrıntılar: GELISTIRME.md 8).
#
#   npm run yayinla                 # site + API
#   npm run yayinla -- --sadece-site
#
# Sunucu bilgisi .env'den ya da ortamdan: HARITA_SUNUCU=kullanici@89.144.20.77 (isteğe bağlı HARITA_SSH_PORT).
# Site /var/www/harita/'ya, API /opt/harita/'ya gider; API konteyneri yeniden derlenip başlatılır
# (bekleyen veritabanı değişiklikleri açılışta uygulanır). Aynı sunucudaki diğer sitelere dokunulmaz:
# --delete yalnızca bu iki klasörün içinde çalışır. İç veri çıktıları (dist/veri/) gönderilmez.
set -eu
cd "$(dirname "$0")/.."

ayar() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
HARITA_SUNUCU="${HARITA_SUNUCU:-$(ayar HARITA_SUNUCU)}"
HARITA_SSH_PORT="${HARITA_SSH_PORT:-$(ayar HARITA_SSH_PORT)}"
: "${HARITA_SUNUCU:?Sunucu tanımlı değil: .env dosyasına HARITA_SUNUCU=kullanici@89.144.20.77 satırını yazın}"
SSH="ssh -p ${HARITA_SSH_PORT:-22}"
SITE=/var/www/harita
API=/opt/harita

npm run build
# API'nin notlardan ilişki çıkarırken tanıdığı site kayıtları (kimlik, ad, kategori: sitede zaten herkese açık).
# İç veri paketinden üretilir; git'e girmez, imajla birlikte gider (takip/notlar.py okur).
python3 -I -c 'import json,sys; t=json.load(open(sys.argv[1]))["tablolar"]; json.dump([{"kayit":"aktor:"+k["id"],"ad":k["ad"],"kategori":k.get("kategori","")} for k in t["kurumlar"]]+[{"kayit":"universite:"+u["id"],"ad":u["ad"],"kategori":"universite"} for u in t["universiteler"]], open(sys.argv[2],"w"), ensure_ascii=False)' dist/veri/veri.json api/takip/bilinen_kayitlar.json
# Sitedeki bütün kayıt kimlikleri (sahipsiz_kayitlar komutu, kimliği değişen kayıtların ekip verisini yakalamak için okur).
# Yurt dışı veri paketinde yok; derlenmiş sayfalardaki data-iletisim kimliklerinden alınır.
python3 -I -c 'import json,sys,re,pathlib; t=json.load(open(sys.argv[1]))["tablolar"]
k={"aktor:"+x["id"] for x in t["kurumlar"]}|{"akademisyen:"+x["id"] for x in t["akademisyenler"]}|{"takvim:"+x["id"] for x in t["takvim"]}|{"yatirim:"+x["id"] for x in t["yatirimlar"]}|{"universite:"+x["id"] for x in t["universiteler"]}
for p in pathlib.Path(sys.argv[2]).rglob("*.html"): k|=set(re.findall(r"data-iletisim=\"([^\"]+)\"",p.read_text("utf-8")))
json.dump(sorted(k),open(sys.argv[3],"w"))' dist/veri/veri.json dist api/takip/gecerli_kayitlar.json
echo "→ site: $HARITA_SUNUCU:$SITE"
rsync -az --delete -e "$SSH" --exclude 'veri/' --exclude '.DS_Store' dist/ "$HARITA_SUNUCU:$SITE/"

if [ "${1:-}" != "--sadece-site" ]; then
  echo "→ API: $HARITA_SUNUCU:$API"
  rsync -az --delete -e "$SSH" --exclude '.venv/' --exclude 'db.sqlite3' --exclude 'staticfiles/' --exclude '__pycache__/' \
    api/ "$HARITA_SUNUCU:$API/api/"
  # deploy/.env sunucuda kalır (gizli değerler), buradan gönderilmez ve silinmez
  rsync -az -e "$SSH" --exclude '.env' deploy/ "$HARITA_SUNUCU:$API/deploy/"
  # nginx ayarı: yalnızca bu sitenin dosyası; `nginx -t` geçmezse eski hâli geri konur, diğer siteler etkilenmez
  $SSH "$HARITA_SUNUCU" "cp /etc/nginx/sites-available/harita /tmp/harita.nginx.eski \
    && cp $API/deploy/nginx/harita.netzerotekmer.com.tr.conf /etc/nginx/sites-available/harita \
    && if nginx -t 2>/dev/null; then systemctl reload nginx; \
       else cp /tmp/harita.nginx.eski /etc/nginx/sites-available/harita; echo 'nginx ayarı hatalı, eskisi korundu' >&2; exit 1; fi"
  $SSH "$HARITA_SUNUCU" "cd $API/deploy && docker compose up -d --build && docker compose ps"
  # Kimliği değişen kayıtlar yüzünden kopan ekip verisi var mı? (yalnızca rapor; taşımak için --duzelt elle çalıştırılır)
  echo "→ sahipsiz kayıt denetimi"
  $SSH "$HARITA_SUNUCU" "cd $API/deploy && sleep 3 && docker compose exec -T api python manage.py sahipsiz_kayitlar" || echo "UYARI: sahipsiz kayıt denetimi çalışmadı" >&2
fi
echo "Gönderildi: https://harita.netzerotekmer.com.tr/"
