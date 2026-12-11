/*
  Ekip araçlarının ortak parçası: Supabase istemcisi ve takip durumları.
  /takip sayfası ve liste sayfalarındaki ekip paneli (ekip-panel.ts) kullanır.
  Bu modül supabase-js'i yükler; herkese açık sayfalarda yalnızca oturum varken
  dinamik olarak içe aktarılır (ekip-yukle.ts).
*/
import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export type Durum = "gecilecek" | "mail_atildi" | "donus_oldu" | "gorusuldu" | "ilgilenmiyor";

export const DURUMLAR: Record<Durum, string> = {
  gecilecek: "İletişime geçilecek",
  mail_atildi: "Mail atıldı",
  donus_oldu: "Dönüş oldu",
  gorusuldu: "Görüşüldü",
  ilgilenmiyor: "İlgilenmiyor",
};

let istemci: SupabaseClient | undefined;

/** Ortam değişkenleri tanımlı değilse undefined döner. */
export function supabaseIstemcisi(): SupabaseClient | undefined {
  const url = import.meta.env.PUBLIC_SUPABASE_URL as string | undefined;
  const anahtar = import.meta.env.PUBLIC_SUPABASE_ANON_KEY as string | undefined;
  if (!url || !anahtar) return undefined;
  return (istemci ??= createClient(url, anahtar));
}

export const kacis = (s: unknown) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
export const tarih = (s: string) => new Date(s).toLocaleString("tr-TR", { dateStyle: "short", timeStyle: "short" });
/** "2027-01-12" → "12.01.2027" (saat dilimi kaydırmadan) */
export const gun = (iso: string) => iso.split("-").reverse().join(".");
export const kisaAd = (eposta: string) => eposta.split("@")[0];

/** Takip edilebilen kayıt kimliği mi ("aktor:<id>", "akademisyen:<id>"; bkz. content.ts takipKimligi) */
export const takipKimligiMi = (id: string) => /^(aktor|akademisyen):/.test(id);

/** Yerel takvime göre bugünün ISO tarihi */
export const bugunIso = (simdi = new Date()) =>
  `${simdi.getFullYear()}-${String(simdi.getMonth() + 1).padStart(2, "0")}-${String(simdi.getDate()).padStart(2, "0")}`;

/** Sonraki adım tarihine göre hatırlatma: geciken, bugün ya da 7 gün içinde. Kapanmış işler (görüşüldü, ilgilenmiyor) hatırlatılmaz. */
export type Hatirlatma = "geciken" | "bugun" | "hafta";
export const HATIRLATMALAR: Record<Hatirlatma, string> = { geciken: "Gecikenler", bugun: "Bugün", hafta: "7 gün içinde" };
export function hatirlatma(sonrakiTarih: string | null | undefined, durum: Durum, simdi = new Date()): Hatirlatma | undefined {
  if (!sonrakiTarih || durum === "gorusuldu" || durum === "ilgilenmiyor") return undefined;
  const bugun = bugunIso(simdi);
  if (sonrakiTarih < bugun) return "geciken";
  if (sonrakiTarih === bugun) return "bugun";
  const hafta = new Date(simdi);
  hafta.setDate(hafta.getDate() + 7);
  return sonrakiTarih <= bugunIso(hafta) ? "hafta" : undefined;
}

/** Geçmiş kaydındaki alanların okunur adı ve değerin gösterimi */
const ALAN_ADLARI: Record<string, string> = {
  durum: "Durum",
  sorumlu: "Sorumlu",
  sonraki_adim: "Sonraki adım",
  sonraki_tarih: "Sonraki tarih",
  kayit: "Site eşleşmesi",
  etiketler: "Etiketler",
};
export const alanAdi = (alan: string) => ALAN_ADLARI[alan] ?? alan;
export function alanDegeri(alan: string, deger: string | null): string {
  if (!deger) return "—";
  if (alan === "durum") return DURUMLAR[deger as Durum] ?? deger;
  if (alan === "sorumlu") return kisaAd(deger);
  if (alan === "sonraki_tarih") return gun(deger);
  if (alan === "etiketler") {
    try {
      const liste = JSON.parse(deger) as string[];
      return liste.length ? liste.map((e) => `#${e}`).join(" ") : "—";
    } catch {
      return deger;
    }
  }
  return deger;
}

/**
 * Etiketler: ekibin serbestçe eklediği sınıflandırma (cop31, truezero…). Süzmede boşlukla ayrılmış
 * değer listesi olarak kullanıldığı için küçük harf ve boşluksuz tutulur: "COP 31" → "cop-31".
 */
export const etiketDuzelt = (s: string) =>
  s
    .trim()
    .replace(/^#+/, "")
    .toLocaleLowerCase("tr")
    .replace(/\s+/g, "-")
    .replace(/[^\p{L}\p{N}_-]/gu, "");
/** Virgül ya da boşlukla yazılmış etiketleri ayırır, düzeltir, tekrarları atar. */
export const etiketleriAyir = (s: string) => [...new Set(s.split(/[,\s]+/).map(etiketDuzelt).filter(Boolean))];
export const etiketlerHtml = (etiketler: readonly string[] | null | undefined) =>
  (etiketler ?? []).map((e) => `<span class="ekip-etiket">#${kacis(e)}</span>`).join("");

/** Görünen satırları Excel'in Türkçe karakterleri doğru açacağı (BOM'lu, ; ayraçlı) CSV olarak indirir. */
export function csvIndir(dosyaAdi: string, basliklar: string[], satirlar: unknown[][]) {
  const hucre = (v: unknown) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const metin = [basliklar, ...satirlar].map((s) => s.map(hucre).join(";")).join("\r\n");
  const blob = new Blob(["\uFEFF" + metin], { type: "text/csv;charset=utf-8" });
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: dosyaAdi });
  a.click();
  URL.revokeObjectURL(a.href);
}
