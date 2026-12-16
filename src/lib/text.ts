/*
  Arama için metin normalleştirme. Hem build sırasında (data-search değerleri)
  hem tarayıcıda (kullanıcının yazdığı sorgu) aynı fonksiyon kullanılır; ikisi
  aynı biçime indirgendiği için eşleşme tutarlı olur.
*/

const FOLD: Record<string, string> = { ç: "c", ğ: "g", ı: "i", ö: "o", ş: "s", ü: "u", â: "a", î: "i", û: "u" };

type Part = string | null | undefined | readonly string[];

/**
 * Arama anahtarı: Türkçe kurallarıyla küçük harf, Türkçe karakterler sadeleşir.
 * "ODTÜ Güneş" → "odtu gunes"; böylece "odtu" ya da "gunes" yazan da bulur.
 */
export function searchKey(...parts: Part[]): string {
  return parts
    .flat()
    .filter(Boolean)
    .join(" ")
    .toLocaleLowerCase("tr")
    .replace(/[çğıöşüâîû]/g, (c) => FOLD[c] ?? c)
    .replace(/\s+/g, " ")
    .trim();
}

/** Sorgudaki her kelime metinde geçiyorsa eşleşir. `query` searchKey'den geçmiş olmalı. */
export function matchesQuery(text: string, query: string): boolean {
  if (!query) return true;
  return query.split(" ").every((word) => text.includes(word));
}

/** Kısaltmalar cümle sonu sayılmaz (Dr. Ahmet, A.Ş. tarafından, vb. gibi) */
const KISALTMA = /(?:\b(?:Dr|Prof|Doç|Öğr|Üyesi|Av|vb|vs|St|Mr|Ms|Inc|Ltd|Co|No|Corp|Jr|Sr|yy|ör|bkz)|\b[A-ZÇĞİÖŞÜ])\.$/;

/**
  Markdown açıklamanın ilk cümlesi, düz metin olarak (liste satırlarında tek cümle gösterilir; tam metin
  kurum sayfasında kalır). Bağlantılar metnine indirgenir, yalnızca bağlantıdan oluşan parantezler atılır.
*/
export function ilkCumle(md: string | undefined): string {
  const duz = (md ?? "")
    .replace(/\(\s*\[[^\]]*\]\([^)]*\)\s*\)/g, "")
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[*_`>#]/g, "")
    .replace(/\s+/g, " ")
    .trim();
  const re = /[.!?](?=\s+["“'(]?[A-ZÇĞİÖŞÜ0-9])/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(duz))) {
    const once = duz.slice(0, m.index + 1);
    // "5. OSB", "2. el" gibi sıra sayıları cümle sonu değildir (yıllar ve büyük sayılar sayılır)
    if (!KISALTMA.test(once.slice(-8)) && !/(^|\s)\d{1,2}\.$/.test(once)) return once;
  }
  return duz;
}
