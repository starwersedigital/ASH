#!/bin/sh
# Siteyi derleyip Altun VDS'teki klasöre gönderir (nginx ayarı: deploy/nginx/).
#
#   HARITA_SUNUCU=kullanici@89.144.20.77 npm run yayinla
#
# İsteğe bağlı: HARITA_KLASOR (varsayılan /var/www/harita). --delete yalnızca bu klasörün içinde,
# sitede artık olmayan dosyaları siler; aynı sunucudaki diğer sitelere dokunmaz.
# İç veri çıktıları (dist/veri/) gönderilmez.
set -eu

: "${HARITA_SUNUCU:?Sunucuyu verin: HARITA_SUNUCU=kullanici@89.144.20.77 npm run yayinla}"
HEDEF="${HARITA_KLASOR:-/var/www/harita}"

# Yanlış klasöre --delete ile gönderip başka bir siteyi silmemek için: hedef "harita" ile bitmeli
case "$HEDEF" in
  */harita) ;;
  *) echo "Hedef klasör '$HEDEF' harita ile bitmiyor; güvenlik için durduruldu." >&2; exit 1 ;;
esac

npm run build
rsync -avz --delete --exclude 'veri/' --exclude '.DS_Store' dist/ "$HARITA_SUNUCU:$HEDEF/"
echo "Gönderildi: https://harita.netzerotekmer.com.tr/"
