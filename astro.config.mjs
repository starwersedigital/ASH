// @ts-check
import { defineConfig } from "astro/config";
import { loadEnv } from "vite";

// Statik çıktı (Astro varsayılanı): dist/ klasörü Altun VDS'te nginx ile sunulur (GELISTIRME.md 8).
// Site alt klasörde yayınlanacaksa BASE_PATH ortam değişkeniyle verilir. Yerelde ve
// Altun Hosting'de boş kalır, site kökte çalışır.
const base = process.env.BASE_PATH || "/";
// Yayın adresi: ortam değişkeni ya da .env'deki SITE_URL (Altun için .env'e yazılır, bkz. GELISTIRME.md)
const env = loadEnv(process.env.NODE_ENV ?? "production", process.cwd(), "");
const siteUrl = process.env.SITE_URL || env.SITE_URL || undefined;

/**
 * Markdown gövdelerindeki kökten yazılmış bağlantıları ("/netzero/") `base`
 * altına taşır; bileşenlerdeki bağlantılar src/lib/yol.ts'den geçer.
 * @param {string} kok
 */
const kokBaglantilariniTasi = (kok) => () => {
  const onek = kok.replace(/\/$/, "");
  /** @param {any} dugum */
  const gez = (dugum) => {
    const href = dugum.properties?.href;
    if (onek && typeof href === "string" && href.startsWith("/") && !href.startsWith("//")) {
      dugum.properties.href = onek + href;
    }
    dugum.children?.forEach(gez);
  };
  return gez;
};

export default defineConfig({
  // Alan adı belli olunca doldurulmalı (sitemap ve canonical URL'ler için).
  site: siteUrl,
  base,
  trailingSlash: "ignore",
  build: {
    // /tekmerler/ → /tekmerler/index.html; nginx try_files ile doğrudan sunar
    format: "directory",
  },
  markdown: {
    rehypePlugins: [kokBaglantilariniTasi(base)],
  },
  vite: {
    server: {
      // Yerelde ekip araçları: /api/ istekleri Django'ya (cd api && .venv/bin/python manage.py runserver).
      // Yayında aynı işi nginx yapar (deploy/nginx/).
      proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: false } },
    },
  },
});
