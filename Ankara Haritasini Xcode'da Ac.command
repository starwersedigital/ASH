#!/bin/bash
# Ankara Sürdürülebilirlik Ekosistemi Haritası: npm paketlerini kurar ve projeyi Xcode'da açar.
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
bekle() { echo; echo "Kapatmak için bir tuşa bas."; read -r -n1; }

echo "== Ankara Haritası · Xcode hazırlığı =="

if ! command -v node >/dev/null 2>&1 && [ -s "$HOME/.nvm/nvm.sh" ]; then
  . "$HOME/.nvm/nvm.sh"
fi
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js bulunamadı. nodejs.org'dan LTS sürümünü kur, sonra bu dosyayı tekrar aç."
  bekle; exit 1
fi

if [ ! -d node_modules ]; then
  echo "npm paketleri kuruluyor (birkaç dakika sürebilir)…"
  npm install || { echo "npm install başarısız oldu."; bekle; exit 1; }
fi

echo "Xcode açılıyor…"
open AnkaraHarita.xcworkspace
echo
echo "Siteyi yerelde görmek için: scripts/xcode.sh dev  (http://localhost:4321)"
bekle
