/*
  Kurum seviyesi (aktör frontmatter'ında `seviye: 1|2|3`):
  - girişim: aşama (1 erken · 2 gelişen · 3 büyüyen)
  - KOBİ: büyüklük, KOSGEB tanımı (1 mikro <10 · 2 küçük 10–49 · 3 orta 50–249 çalışan)
  - şirket: büyüklük (1 büyük 250–999 · 2 çok büyük 1.000–9.999 · 3 dev/grup 10.000+)
*/
import type { Dil } from "./dil";

export const SEVIYELI_KATEGORILER = ["girisim", "kobi", "sirket"] as const;

const ADLAR: Record<string, Record<Dil, [string, string, string, string]>> = {
  // [ölçüt adı, seviye 1, 2, 3]
  girisim: { tr: ["Aşama", "Erken", "Gelişen", "Büyüyen"], en: ["Stage", "Early", "Growing", "Scaling"] },
  kobi: { tr: ["Büyüklük", "Mikro", "Küçük", "Orta"], en: ["Size", "Micro", "Small", "Medium"] },
  sirket: { tr: ["Büyüklük", "Büyük", "Çok büyük", "Dev / grup"], en: ["Size", "Large", "Very large", "Giant / group"] },
};

const ACIKLAMALAR: Record<string, Record<Dil, [string, string, string]>> = {
  girisim: {
    tr: ["fikir, prototip ya da pilot; hibe/kuluçka", "ürün pazarda, ilk müşteriler, tohum yatırım", "A serisi ve sonrası, ölçekleniyor"],
    en: ["idea, prototype or pilot; grants/incubation", "product on the market, first customers, seed", "Series A+, scaling"],
  },
  kobi: {
    tr: ["10'dan az çalışan", "10–49 çalışan", "50–249 çalışan"],
    en: ["fewer than 10 employees", "10–49 employees", "50–249 employees"],
  },
  sirket: {
    tr: ["250–999 çalışan", "1.000–9.999 çalışan", "10.000+ çalışan ya da büyük grup"],
    en: ["250–999 employees", "1,000–9,999 employees", "10,000+ employees or large group"],
  },
};

export const seviyeliMi = (kategori: string) => (SEVIYELI_KATEGORILER as readonly string[]).includes(kategori);

/** "Aşama 2/3 · Gelişen" gibi etiket parçaları; seviyesi olmayan kategoride null */
export function seviyeEtiketi(kategori: string, seviye: number | undefined, dil: Dil) {
  const a = ADLAR[kategori]?.[dil];
  if (!a || !seviye) return null;
  return { olcut: a[0], ad: a[seviye], aciklama: ACIKLAMALAR[kategori][dil][seviye - 1], seviye };
}
