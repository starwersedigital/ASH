/*
  Site kayıtlarının (kurumlar, akademisyenler) ekip takibi verisi: yükleme, canlı güncelleme, kaydetme.
  Liste paneli, kurum sayfası (ekip-panel.ts) ve harita (ekip-harita.ts) aynı veriyi buradan alır.
  Sunucuyla konuşma api.ts'tedir.

  Bir site kaydına Excel'deki firmalar bağlanmış olabilir (firmalar.kayit). Durum, sorumlu, sonraki adım ve
  etiketler sunucuda eşitlenir (api/takip/services.py); notlar ve geçmiş ise burada birleştirilir.
*/
import * as api from "./api";
import type { BagliFirma, EkipUyesi, FirmaNotu, GecmisKaydi, KayitNotu, Takip, TakipDegisikligi } from "./api";
import type { Durum } from "./ekip";

export type { BagliFirma, Takip, TakipDegisikligi } from "./api";

/** Kaydın zaman akışındaki bir öğe: not ya da değişiklik */
export type AkisOgesi =
  | { tur: "not"; id: number; yazar: string; metin: string; zaman: string; kaynak?: string; silinebilir: boolean }
  | { tur: "degisiklik"; alan: string; eski: string | null; yeni: string | null; kim: string | null; zaman: string; kaynak?: string };

export const LISTE_ADLARI: Record<BagliFirma["liste"], string> = { sanayi: "Sanayi", cop31: "COP31", truezero: "TrueZero", diger: "Diğer" };
const VARSAYILAN: Durum = "gecilecek";
/** Ekipten biri değiştirince diğer ekranlara yansıma süresi */
const YOKLAMA_ARALIGI = 15_000;

export class EkipVerisi {
  readonly ben: string;
  /** Sorumlu atanabilecek kişiler (ekip üyeleri) */
  uyeler: EkipUyesi[] = [];
  private takip = new Map<string, Takip>();
  private notlar: KayitNotu[] = [];
  private firmalar: BagliFirma[] = [];
  private firmaNotlari: FirmaNotu[] = [];
  private gecmis: GecmisKaydi[] = [];
  private etag?: string;
  private simdiYokla: () => void = () => {};

  private constructor(ben: string) {
    this.ben = ben;
  }

  /**
   * Oturum varsa ve kullanıcı ekipteyse veriyi yükler ve değişiklikleri yoklar.
   * `degisti`, veri sunucuda değişince (kayıtsız: hepsini yeniden çiz) çağrılır.
   */
  static async baslat(degisti: (kayit?: string) => void): Promise<EkipVerisi | undefined> {
    const b = await api.ben().catch(() => undefined);
    if (!b?.ekipte || !b.eposta) return undefined;
    const v = new EkipVerisi(b.eposta);
    await v.yukle();
    v.simdiYokla = api.yoklamaBaslat(async () => {
      if (await v.yukle()) degisti();
    }, YOKLAMA_ARALIGI);
    return v;
  }

  /** Sunucudan son hali alır; değiştiyse true. */
  private async yukle(): Promise<boolean> {
    const { veri, etag } = await api.takipVerisi(this.etag);
    this.etag = etag;
    if (!veri) return false;
    this.takip = new Map(veri.takip.map((x) => [x.kayit, x]));
    this.notlar = veri.notlar;
    this.gecmis = veri.gecmis;
    this.firmalar = veri.firmalar;
    this.firmaNotlari = veri.firmaNotlari;
    this.uyeler = veri.uyeler;
    return true;
  }

  // --- Okuma ---------------------------------------------------------------

  takipBilgisi(kayit: string): Takip | undefined {
    return this.takip.get(kayit);
  }
  durum(kayit: string): Durum {
    return this.takip.get(kayit)?.durum ?? VARSAYILAN;
  }
  etiketler(kayit: string): string[] {
    return this.takip.get(kayit)?.etiketler ?? [];
  }
  /** Kullanılan bütün etiketler (öneri listesi ve süzme çipleri için), sıralı */
  tumEtiketler(): string[] {
    return [...new Set([...this.takip.values()].flatMap((t) => t.etiketler ?? []))].sort((a, b) => a.localeCompare(b, "tr"));
  }
  bagliFirmalar(kayit: string): BagliFirma[] {
    return this.firmalar.filter((f) => f.kayit === kayit);
  }
  notSayisi(kayit: string): number {
    return this.akis(kayit).filter((o) => o.tur === "not").length;
  }

  /** Kaydın ve bağlı firmalarının notları ile değişiklikleri, en yeni başta. */
  akis(kayit: string): AkisOgesi[] {
    const firmalar = this.bagliFirmalar(kayit);
    const kaynak = (firmaId: number) => {
      const f = firmalar.find((x) => x.id === firmaId);
      return f ? `Excel · ${LISTE_ADLARI[f.liste]}` : undefined;
    };
    const firmaIdleri = new Set(firmalar.map((f) => f.id));
    const firmaAnahtarlari = new Set(firmalar.map((f) => `firma:${f.id}`));
    const ogeler: AkisOgesi[] = [
      ...this.notlar
        .filter((n) => n.kayit === kayit)
        .map((n): AkisOgesi => ({ tur: "not", id: n.id, yazar: n.yazar, metin: n.metin, zaman: n.olusturuldu, silinebilir: n.yazar === this.ben })),
      ...this.firmaNotlari
        .filter((n) => firmaIdleri.has(n.firma_id))
        .map((n): AkisOgesi => ({ tur: "not", id: n.id, yazar: n.yazar, metin: n.metin, zaman: n.olusturuldu, kaynak: kaynak(n.firma_id), silinebilir: false })),
      ...this.gecmis
        .filter((g) => g.kayit === kayit || firmaAnahtarlari.has(g.kayit))
        .map((g): AkisOgesi => ({
          tur: "degisiklik",
          alan: g.alan,
          eski: g.eski,
          yeni: g.yeni,
          kim: g.kim,
          zaman: g.zaman,
          kaynak: g.kayit.startsWith("firma:") ? kaynak(Number(g.kayit.slice(6))) : undefined,
        })),
    ];
    return ogeler.sort((a, b) => Date.parse(b.zaman) - Date.parse(a.zaman));
  }

  // --- Yazma ---------------------------------------------------------------
  // Yanıt hemen yerel veriye işlenir; geçmiş ve eşitlenen firmalar için hemen ardından yoklanır.

  async kaydet(kayit: string, degisiklik: TakipDegisikligi) {
    this.takip.set(kayit, await api.takipKaydet(kayit, degisiklik));
    this.simdiYokla();
  }

  async notEkle(kayit: string, metin: string) {
    const not = await api.kayitNotuEkle(kayit, metin);
    if (!this.notlar.some((n) => n.id === not.id)) this.notlar = [not, ...this.notlar];
    this.simdiYokla();
  }

  async notSil(id: number) {
    await api.kayitNotuSil(id);
    this.notlar = this.notlar.filter((n) => n.id !== id);
    this.simdiYokla();
  }
}
