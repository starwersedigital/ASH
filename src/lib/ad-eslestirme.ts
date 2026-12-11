/*
  Kurum adlarını karşılaştırma: Excel'deki firma adını sitedeki kayıtla eşleştirme önerisi için
  (/takip). Şirket türü ekleri ("A.Ş.", "Ltd. Şti.", "San. ve Tic.") ve noktalama yok sayılır.
*/
import { searchKey } from "./text";

const EKLER = new Set([
  "as", "anonim", "sirketi", "sirket", "sti", "ltd", "limited", "san", "sanayi", "ve", "tic", "ticaret",
  "inc", "co", "corp", "llc", "gmbh", "teknoloji", "teknolojileri", "muhendislik", "turkiye",
]);

/** "ABC Enerji San. ve Tic. A.Ş." → "abc enerji" */
export function adAnahtari(ad: string): string {
  return searchKey(ad)
    .replace(/[.,;:()&'"/\-–]/g, " ")
    .split(" ")
    .filter((k) => k.length > 1 && !EKLER.has(k))
    .join(" ");
}

/**
 * Ada en iyi uyan aday, sırayla: eklerden arınmış ad birebir; iki kelimeden uzun adlarda ilk iki
 * kelime aynı; aday tek ve ayırt edici (en az 5 harf) bir kelimeyse firmanın ilk kelimesiyle aynı
 * ("Aselsan" ↔ "ASELSAN Elektronik San. A.Ş."). Bulamazsa undefined: yanlış öneri, öneri
 * olmamasından kötüdür; öneri ekranda tıklanarak onaylanır.
 */
export function eslesmeOner<T extends { ad: string }>(ad: string, adaylar: readonly { anahtar: string; aday: T }[]): T | undefined {
  const a = adAnahtari(ad);
  if (a.length < 3) return undefined;
  const birebir = adaylar.find((x) => x.anahtar === a);
  if (birebir) return birebir.aday;
  const kelimeler = a.split(" ");
  if (kelimeler.length < 2) return undefined;
  const ilkIki = (s: string) => s.split(" ").slice(0, 2).join(" ");
  return (
    adaylar.find((x) => x.anahtar.split(" ").length >= 2 && ilkIki(x.anahtar) === ilkIki(a))?.aday ??
    adaylar.find((x) => !x.anahtar.includes(" ") && x.anahtar.length >= 5 && x.anahtar === kelimeler[0])?.aday
  );
}

/** eslesmeOner için adayların anahtarlarını bir kez hesaplar. */
export const adaylariHazirla = <T extends { ad: string }>(liste: readonly T[]) =>
  liste.map((aday) => ({ anahtar: adAnahtari(aday.ad), aday }));
