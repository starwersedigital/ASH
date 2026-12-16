/*
  Django API istemcisi (GELISTIRME.md 3). Tarayıcıdaki bütün istekler buradan geçer; bileşenler ve diğer
  scriptler fetch çağırmaz. API aynı alan adında /api/ altındadır (nginx iletir; yerelde astro dev vekil olur).

  Kimlik: oturum çerezi (Django). Yazan istekler CSRF başlığı taşır; çerez yoksa önce /api/ben/ çağrılır.
  Canlı güncelleme yoklamayla: takipVerisi() ve firmalar() son ETag'i gönderir, değişiklik yoksa veri gelmez.
  Uç noktalar: api/takip/urls.py.
*/
import type { Durum } from "./ekip";

const API = "/api";
/** Django'nun giriş yapan ekip üyesine verdiği ipucu çerezi (takip/giris.py → IPUCU_CEREZI) */
const IPUCU_CEREZI = "harita_ekip";

// --- Veri biçimleri (api/takip/views.py'deki *_json fonksiyonları) ---------

export interface Ben {
  eposta: string | null;
  ad: string | null;
  ekipte: boolean;
}
export interface Takip {
  kayit: string;
  durum: Durum;
  sorumlu: string | null;
  sonraki_adim: string | null;
  sonraki_tarih: string | null;
  etiketler: string[];
  guncelleyen: string | null;
  guncellendi: string;
}
export type TakipDegisikligi = Partial<Pick<Takip, "durum" | "sorumlu" | "sonraki_adim" | "sonraki_tarih" | "etiketler">>;
export interface KayitNotu {
  id: number;
  kayit: string;
  yazar: string;
  metin: string;
  olusturuldu: string;
}
export interface FirmaNotu {
  id: number;
  firma_id: number;
  yazar: string;
  metin: string;
  olusturuldu: string;
}
export interface GecmisKaydi {
  id: number;
  kayit: string;
  alan: string;
  eski: string | null;
  yeni: string | null;
  kim: string | null;
  zaman: string;
}
export type ListeAdi = "sanayi" | "cop31" | "truezero" | "diger";
/** Bir site kaydına bağlı Excel firması (özet) */
export interface BagliFirma {
  id: number;
  liste: ListeAdi;
  ad: string;
  kayit: string;
}
export interface EkipUyesi {
  eposta: string;
  ad: string | null;
}
export interface Firma extends Omit<Takip, "kayit"> {
  id: number;
  liste: ListeAdi;
  ad: string;
  faaliyet: string | null;
  cozum_alani: string | null;
  eposta: string | null;
  kisi: string | null;
  sehir: string | null;
  web: string | null;
  ek_bilgi: string | null;
  telefon?: string | null;
  /** Sınıflandırma: sitenin kategori ve alan kimlikleri, seviye (1–3), tek cümlelik özet */
  kategori?: string | null;
  alanlar?: string[];
  seviye?: number | null;
  ozet?: string | null;
  /** Notlardan çıkarılıp ekipçe onaylanan ilişkiler ve yatırımlar */
  iliskiler?: Iliski[];
  yatirimlar?: YatirimNotu[];
  /** Eşleştiği site kaydı ("aktor:<id>") */
  kayit: string | null;
}
export interface TakipVerisi {
  takip: Takip[];
  notlar: KayitNotu[];
  gecmis: GecmisKaydi[];
  firmalar: BagliFirma[];
  firmaNotlari: FirmaNotu[];
  uyeler: EkipUyesi[];
}
export interface FirmaListesi {
  firmalar: Firma[];
  /** firma kimliği → not sayısı */
  notSayilari: Record<string, number>;
}
/** Excel toplu yüklemesinin özeti (deneme=true iken hiçbir şey kaydedilmemiştir) */
/** Sunucunun otomatik önerisi (api/takip/siniflandir.py); `sorular` ekibe sorulacak alanlar */
/** Notlardan çıkarılan ilişki: site kaydı (kayit: "aktor:<id>") ya da sitede olmayan kurum (kayit: "") */
export interface Iliski {
  ad: string;
  kayit: string;
  tur: "isbirligi" | "yatirim" | "musteri" | "kulucka" | "destek" | "iliski";
  aciklama: string;
}
export interface YatirimNotu {
  yatirimci: string;
  tutar: string;
  yil: number | null;
  tur: "on-tohum" | "tohum" | "seri-a" | "seri-b" | "melek" | "hibe" | "kredi" | "yatirim";
  aciklama: string;
}
export interface Siniflandirma {
  kategori: string;
  alanlar: string[];
  sehir: string;
  seviye: number | null;
  ozet: string;
  eposta: string;
  telefon: string;
  iliskiler: Iliski[];
  yatirimlar: YatirimNotu[];
  sorular: ("kategori" | "alanlar" | "sehir" | "seviye" | "ozet" | "eposta" | "telefon" | "iliskiler")[];
  /** Öneriyi kim yaptı: Claude (sunucuda anahtar varsa) ya da kurallar */
  kaynak?: "claude" | "kurallar";
}
export interface YuklemeOzeti {
  toplam: number;
  eklenen: string[];
  guncellenen: string[];
  ayni: number;
  siniflandirma: (Siniflandirma & { ad: string; liste: string; faaliyet: string; web: string })[];
}
/** Ekibin cevapladığı sınıflandırma */
export type SiniflandirmaCevabi = Partial<
  Pick<Siniflandirma, "kategori" | "alanlar" | "sehir" | "seviye" | "ozet" | "eposta" | "telefon" | "iliskiler" | "yatirimlar">
>;
/** Firmanın Excel'den gelen, ekipçe düzenlenebilen bilgileri */
export type FirmaBilgisi = Partial<
  Pick<Firma, "liste" | "ad" | "faaliyet" | "cozum_alani" | "eposta" | "telefon" | "kisi" | "sehir" | "web" | "ek_bilgi" | "kategori" | "alanlar" | "seviye" | "ozet" | "iliskiler" | "yatirimlar">
>;
export interface FirmaAkisi {
  notlar: FirmaNotu[];
  kayitNotlari: KayitNotu[];
  gecmis: GecmisKaydi[];
}

// --- İstek altyapısı ---------------------------------------------------------

// --- Herkese açık: iklim ve su kartı (api/takip/iklim.py) ---
export interface YilDeger {
  yil: number;
  deger: number;
}
export interface IklimDurumu {
  sicaklik: {
    sonAy: { yil: number; ay: number; deger: number } | null;
    sonYil: YilDeger;
    enSicakYil: YilDeger;
    referans: string;
    kaynak: string;
    url: string;
  } | null;
  co2: { yil: number; ay: number; deger: number; yillikArtis: number | null; kaynak: string; url: string } | null;
  su: {
    turkiyeSuStresi: YilDeger | null;
    turkiyeKisiBasi: YilDeger | null;
    dunyaKisiBasi: YilDeger | null;
    kaynak: string;
    url: string;
  } | null;
}

// --- Askıda problem (api/takip/askida.py) ---
export interface AskidaProblem {
  id: number;
  baslik: string;
  aciklama: string;
  son_tarih: string | null;
}
export interface AskidaCozum {
  id: number;
  ad: string;
  eposta: string;
  kurum: string;
  aciklama: string;
  dosya_adi: string;
  boyut: number;
  incelendi: boolean;
  gonderildi: string;
}
export interface AskidaYonetimProblemi extends AskidaProblem {
  yayinda: boolean;
  acik: boolean;
  olusturan: string;
  olusturuldu: string;
  cozumler: AskidaCozum[];
}
export type ProblemBilgisi = Partial<Pick<AskidaYonetimProblemi, "baslik" | "aciklama" | "son_tarih" | "yayinda">>;

export class ApiHatasi extends Error {
  constructor(
    message: string,
    readonly durum: number,
  ) {
    super(message);
  }
}

const cerez = (ad: string) =>
  document.cookie
    .split("; ")
    .find((c) => c.startsWith(`${ad}=`))
    ?.slice(ad.length + 1);

async function csrfAnahtari(): Promise<string> {
  if (!cerez("csrftoken")) await ben();
  return cerez("csrftoken") ?? "";
}

async function istek<T>(yontem: "GET" | "POST" | "PUT" | "PATCH" | "DELETE", yol: string, govde?: unknown): Promise<T> {
  const basliklar: Record<string, string> = { Accept: "application/json" };
  if (yontem !== "GET") {
    basliklar["X-CSRFToken"] = await csrfAnahtari();
    // Dosya yüklemede (FormData) tarayıcı kendi multipart başlığını koyar
    if (!(govde instanceof FormData)) basliklar["Content-Type"] = "application/json";
  }
  const yanit = await fetch(API + yol, {
    method: yontem,
    headers: basliklar,
    body: govde === undefined ? undefined : govde instanceof FormData ? govde : JSON.stringify(govde),
    credentials: "same-origin",
  });
  if (!yanit.ok) {
    const hata = await yanit.json().catch(() => ({}));
    throw new ApiHatasi((hata as { hata?: string }).hata ?? `Sunucu hatası (${yanit.status})`, yanit.status);
  }
  return (yanit.status === 204 ? undefined : await yanit.json()) as T;
}

export interface Yoklama<T> {
  /** Veri değişmediyse undefined */
  veri?: T;
  etag?: string;
}

async function yokla<T>(yol: string, etag?: string): Promise<Yoklama<T>> {
  const yanit = await fetch(API + yol, {
    headers: { Accept: "application/json", ...(etag ? { "If-None-Match": etag } : {}) },
    credentials: "same-origin",
    cache: "no-cache",
  });
  if (yanit.status === 304) return { etag };
  if (!yanit.ok) throw new ApiHatasi(`Sunucu hatası (${yanit.status})`, yanit.status);
  return { veri: (await yanit.json()) as T, etag: yanit.headers.get("ETag") ?? undefined };
}

// --- Oturum ------------------------------------------------------------------

/** Bu tarayıcıda ekip oturumu olabilir mi? (yalnızca ipucu; asıl kontrol ben()) */
export const ekipOturumuOlabilir = () => cerez(IPUCU_CEREZI) === "1";

export const ben = () => istek<Ben>("GET", "/ben/");
export const iklimDurumu = () => istek<IklimDurumu>("GET", "/iklim/");

export const askidaProblemler = () => istek<{ problemler: AskidaProblem[] }>("GET", "/askida/");
/** FormData: ad, eposta, kurum, aciklama, dosya, onay ("1"), web (bot tuzağı, boş) */
export const cozumGonder = (problemId: number, form: FormData) => istek<{ alindi: boolean }>("POST", `/askida/${problemId}/cozum/`, form);
export const askidaYonetim = () => istek<{ problemler: AskidaYonetimProblemi[] }>("GET", "/askida/yonetim/");
export const problemOlustur = (bilgi: ProblemBilgisi) => istek<AskidaYonetimProblemi>("POST", "/askida/yonetim/", bilgi);
export const problemGuncelle = (id: number, bilgi: ProblemBilgisi) => istek<AskidaYonetimProblemi>("PATCH", `/askida/yonetim/${id}/`, bilgi);
export const problemSil = (id: number) => istek<void>("DELETE", `/askida/yonetim/${id}/`);
export const cozumIncelendi = (id: number, incelendi: boolean) => istek<AskidaCozum>("PATCH", `/askida/cozum/${id}/`, { incelendi });
export const cozumDosyaAdresi = (id: number) => `${API}/askida/cozum/${id}/dosya/`;
/** Ekipteyse e-postaya giriş bağlantısı gider; ekipte olmayana da aynı yanıt döner. */
export const girisBaglantisiIste = (eposta: string) => istek<{ gonderildi: boolean }>("POST", "/giris/", { eposta });
export const girisiDogrula = (anahtar: string) => istek<Ben>("POST", "/giris/dogrula/", { anahtar });
export const parolaIleGiris = (eposta: string, parola: string) => istek<Ben>("POST", "/giris/parola/", { eposta, parola });
export const cikis = () => istek<{ cikildi: boolean }>("POST", "/cikis/");

// --- Site kayıtlarının takibi ------------------------------------------------

export const takipVerisi = (etag?: string) => yokla<TakipVerisi>("/takip/", etag);
export const takipKaydet = (kayit: string, degisiklik: TakipDegisikligi) =>
  istek<Takip>("PUT", `/takip/${encodeURIComponent(kayit)}/`, degisiklik);
export const kayitNotuEkle = (kayit: string, metin: string) =>
  istek<KayitNotu>("POST", `/takip/${encodeURIComponent(kayit)}/notlar/`, { metin });
export const kayitNotuSil = (id: number) => istek<void>("DELETE", `/kayit-notlari/${id}/`);

// --- Excel firmaları (/takip) ------------------------------------------------

export const firmaListesi = (etag?: string) => yokla<FirmaListesi>("/firmalar/", etag);
export const firmaEkle = (veri: Partial<Firma>) => istek<Firma>("POST", "/firmalar/", veri);
/** Takip alanları, eşleştirme (kayit; null = ayır) ve/veya firma bilgileri */
export const firmaGuncelle = (id: number, degisiklik: TakipDegisikligi & FirmaBilgisi & { kayit?: string | null }) =>
  istek<Firma>("PATCH", `/firmalar/${id}/`, degisiklik);
/** Firmayı notlarıyla siler; kimin sildiği geçmişte kalır */
export const firmaSil = (id: number) => istek<void>("DELETE", `/firmalar/${id}/`);
/** Excel'den toplu yükleme. deneme=true: yalnızca ne olacağını söyler, kaydetmez. */
export function firmaExcelYukle(dosya: File, deneme: boolean, secenek: { liste?: string; duzeltmeler?: Record<string, SiniflandirmaCevabi> } = {}) {
  const form = new FormData();
  form.append("dosya", dosya);
  if (secenek.liste) form.append("liste", secenek.liste);
  if (secenek.duzeltmeler) form.append("duzeltmeler", JSON.stringify(secenek.duzeltmeler));
  return istek<YuklemeOzeti>("POST", `/firmalar/yukle/${deneme ? "?deneme=1" : ""}`, form);
}
/** Tek firma için sınıflandırma önerisi (kaydetmez) */
export const firmaSiniflandir = (bilgi: FirmaBilgisi) => istek<Siniflandirma>("POST", "/firmalar/siniflandir/", bilgi);
/** Boş yükleme şablonu (.xlsx); giriş gerektirir, bağlantı olarak kullanılır */
export const FIRMA_SABLONU_ADRESI = `${API}/firmalar/sablon/`;
export const firmaAkisi = (id: number) => istek<FirmaAkisi>("GET", `/firmalar/${id}/akis/`);
export const firmaNotuEkle = (id: number, metin: string) => istek<FirmaNotu>("POST", `/firmalar/${id}/notlar/`, { metin });
export const firmaNotuSil = (id: number) => istek<void>("DELETE", `/firma-notlari/${id}/`);

// --- Yoklama döngüsü ---------------------------------------------------------

/**
 * `fn`'i belirli aralıkla çağırır; sekme görünmüyorken durur, görünür olunca hemen çağırır.
 * Dönen fonksiyon bir sonraki turu beklemeden hemen çağırır (ör. kaydettikten sonra).
 */
export function yoklamaBaslat(fn: () => Promise<void>, aralikMs = 15_000): () => void {
  let calisiyor = false;
  const tur = async () => {
    if (calisiyor || document.hidden) return;
    calisiyor = true;
    try {
      await fn();
    } catch {
      // Ağ kesintisi: bir sonraki turda yeniden denenir
    } finally {
      calisiyor = false;
    }
  };
  setInterval(tur, aralikMs);
  document.addEventListener("visibilitychange", () => void (document.hidden || tur()));
  return () => void tur();
}

/** Kayıtların iletişim bilgileri (yalnızca ekip; giriş yoksa 401) */
export interface IletisimBilgisi {
  eposta: string;
  telefon: string;
  kaynak: string;
  elle: boolean;
  /** Toplu toplanan adres için ekibe uyarılar (ücretsiz servis, basın/destek, kişisel); elle düzeltilende boş */
  uyari: string[];
}
let iletisimSozu: Promise<Record<string, IletisimBilgisi>> | undefined;
/** Sayfada bir kez istenir; liste paneli (ekip-panel.ts) ve iletişim kutuları (ekip-iletisim.ts) aynı nesneyi paylaşır */
export const iletisimBilgileri = () => (iletisimSozu ??= istek<Record<string, IletisimBilgisi>>("GET", "/iletisim/"));
export const iletisimGuncelle = (kayit: string, eposta: string, telefon: string) =>
  istek<IletisimBilgisi>("PUT", `/iletisim/${encodeURIComponent(kayit)}/`, { eposta, telefon });
