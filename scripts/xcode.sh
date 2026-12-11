#!/bin/bash
# Kısayol: `scripts/xcode.sh` → npm run build, `clean` → dist/ silinir, `dev` → npm run dev.
# Xcode / Finder kısıtlı bir PATH ile çalıştığı için Node'u burada buluyoruz.
cd "$(dirname "$0")/.." || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v node >/dev/null 2>&1 && [ -s "$HOME/.nvm/nvm.sh" ]; then
  . "$HOME/.nvm/nvm.sh"
fi
if ! command -v node >/dev/null 2>&1; then
  echo "error: Node.js bulunamadı. nodejs.org'dan LTS sürümünü kur (22.12 veya üstü)."
  exit 1
fi

if [ ! -d node_modules ]; then
  echo "npm paketleri kuruluyor…"
  npm install || exit 1
fi

case "${1:-build}" in
  clean)
    rm -rf dist .astro
    ;;
  dev)
    # Sunucu hazır olunca tarayıcıyı aç
    (sleep 3 && open "http://localhost:4321") &
    exec npm run dev
    ;;
  *)
    npm run build
    ;;
esac
