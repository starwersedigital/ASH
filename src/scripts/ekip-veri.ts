/*
  Site kayıtlarının (kurumlar, akademisyenler) ekip takibi verisi: yükleme, canlı güncelleme, kaydetme.
  Liste paneli, kurum sayfası (ekip-panel.ts) ve harita (ekip-harita.ts) aynı veriyi buradan alır.

  Bir site kaydına Excel'deki firmalar bağlanmış olabilir (firmalar.kayit). Durum, sorumlu ve sonraki
  adım veritabanında eşitlenir (supabase/takip-sema.sql); notlar ve geçmiş ise burada birleştirilir.
*/
import { supabaseIstemcisi, type Durum } from "./ekip";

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

interface KayitNotu {
  id: number;
  kayit: string;
  yazar: string;
  metin: string;
  olusturuldu: string;
}
interface FirmaNotu {
  id: number;
  firma_id: number;
  yazar: string;
  metin: string;
  olusturuldu: string;
}
interface GecmisKaydi {
  id: number;
  kayit: string;
  alan: string;
  eski: string | null;
  yeni: string | null;
  kim: string | null;
  zaman: string;
}
/** Bir site kaydına bağlı Excel firması */
export interface BagliFirma {
  id: number;
  liste: "sanayi" | "cop31" | "truezero";
  ad: string;
  kayit: string;
}

/** Kaydın zaman akışındaki bir öğe: not ya da değişiklik */
export type AkisOgesi =
  | { tur: "not"; id: number; yazar: string; metin: string; zaman: string; kaynak?: string; silinebilir: boolean }
  | { tur: "degisiklik"; alan: string; eski: string | null; yeni: string | null; kim: string | null; zaman: string; kaynak?: string };

export const LISTE_ADLARI: Record<BagliFirma["liste"], string> = { sanayi: "Sanayi", cop31: "COP31", truezero: "TrueZero" };
const VARSAYILAN: Durum = "gecilecek";
const GECMIS_SINIRI = 5000;

export interface EkipUyesi {
  eposta: string;
  ad: string | null;
}

export class EkipVerisi {
  readonly ben: string;
  /** Sorumlu atanabilecek kişiler (ekip tablosu) */
  uyeler: EkipUyesi[] = [];
  private takip = new Map<string, Takip>();
  private notlar: KayitNotu[] = [];
  private firmalar: BagliFirma[] = [];
  private firmaNotlari: FirmaNotu[] = [];
  private gecmis: GecmisKaydi[] = [];
  private sb = supabaseIstemcisi()!;

  private constructor(ben: string) {
    this.ben = ben;
  }

  /**
   * Oturum varsa ve kullanıcı ekipteyse veriyi yükler, değişiklikleri dinler.
   * `degisti`, ilgili kayıtla (bilinmiyorsa kayıtsız) her değişiklikte çağrılır.
   */
  static async baslat(degisti: (kayit?: string) => void): Promise<EkipVerisi | undefined> {
    const sb = supabaseIstemcisi();
    if (!sb) return undefined;
    const {
      data: { session },
    } = await sb.auth.getSession();
    if (!session) return undefined;
    const { data: ekipte } = await sb.rpc("ekipte");
    if (!ekipte) return undefined;
    const v = new EkipVerisi(session.user.email?.toLowerCase() ?? "");
    await v.yukle();
    v.dinle(degisti);
    return v;
  }

  private async yukle() {
    const [t, n, g, f, u] = await Promise.all([
      this.sb.from("kayit_takip").select("*"),
      this.sb.from("kayit_notlari").select("*").order("olusturuldu", { ascending: false }),
      this.sb.from("takip_gecmisi").select("*").order("zaman", { ascending: false }).limit(GECMIS_SINIRI),
      this.sb.from("firmalar").select("id, liste, ad, kayit").not("kayit", "is", null),
      this.sb.from("ekip").select("eposta, ad").order("eposta"),
    ]);
    if (t.error) throw new Error(t.error.message);
    this.takip = new Map((t.data as Takip[]).map((x) => [x.kayit, x]));
    this.notlar = (n.data ?? []) as KayitNotu[];
    this.gecmis = (g.data ?? []) as GecmisKaydi[];
    this.firmalar = (f.data ?? []) as BagliFirma[];
    this.uyeler = (u.data ?? []) as EkipUyesi[];
    await this.firmaNotlariniYukle();
  }

  private async firmaNotlariniYukle() {
    const idler = this.firmalar.map((f) => f.id);
    if (!idler.length) return void (this.firmaNotlari = []);
    const { data } = await this.sb.from("notlar").select("*").in("firma_id", idler).order("olusturuldu", { ascending: false });
    this.firmaNotlari = (data ?? []) as FirmaNotu[];
  }

  private dinle(degisti: (kayit?: string) => void) {
    const firmaKaydi = (firmaId: number) => this.firmalar.find((f) => f.id === firmaId)?.kayit;
    this.sb
      .channel("ekip-veri")
      .on("postgres_changes", { event: "*", schema: "public", table: "kayit_takip" }, (p) => {
        const yeni = p.new as Takip;
        if (!yeni?.kayit) return;
        this.takip.set(yeni.kayit, yeni);
        degisti(yeni.kayit);
      })
      .on("postgres_changes", { event: "INSERT", schema: "public", table: "kayit_notlari" }, (p) => {
        const yeni = p.new as KayitNotu;
        if (this.notlar.some((n) => n.id === yeni.id)) return;
        this.notlar = [yeni, ...this.notlar];
        degisti(yeni.kayit);
      })
      .on("postgres_changes", { event: "DELETE", schema: "public", table: "kayit_notlari" }, (p) => {
        // Silinen satırdan yalnızca birincil anahtar gelir
        const silinen = this.notlar.find((n) => n.id === (p.old as Partial<KayitNotu>).id);
        if (!silinen) return;
        this.notlar = this.notlar.filter((n) => n !== silinen);
        degisti(silinen.kayit);
      })
      .on("postgres_changes", { event: "INSERT", schema: "public", table: "takip_gecmisi" }, (p) => {
        const yeni = p.new as GecmisKaydi;
        this.gecmis = [yeni, ...this.gecmis];
        const firmaId = yeni.kayit.startsWith("firma:") ? Number(yeni.kayit.slice(6)) : undefined;
        degisti(firmaId === undefined ? yeni.kayit : firmaKaydi(firmaId));
      })
      .on("postgres_changes", { event: "*", schema: "public", table: "firmalar" }, async (p) => {
        // Eşleştirme eklendi ya da kaldırıldı: bağlı firma listesini ve notlarını yenile
        const eski = (p.old as Partial<BagliFirma>)?.id;
        const yeni = p.new as Partial<BagliFirma>;
        const once = this.firmalar.find((f) => f.id === (yeni?.id ?? eski));
        if ((once?.kayit ?? null) === (yeni?.kayit ?? null) && p.eventType !== "DELETE") return;
        const { data } = await this.sb.from("firmalar").select("id, liste, ad, kayit").not("kayit", "is", null);
        this.firmalar = (data ?? []) as BagliFirma[];
        await this.firmaNotlariniYukle();
        degisti();
      })
      .on("postgres_changes", { event: "*", schema: "public", table: "notlar" }, async () => {
        await this.firmaNotlariniYukle();
        degisti();
      })
      .subscribe();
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
    return ogeler.sort((a, b) => b.zaman.localeCompare(a.zaman));
  }

  // --- Yazma ---------------------------------------------------------------

  async kaydet(kayit: string, degisiklik: TakipDegisikligi) {
    const { data, error } = await this.sb.from("kayit_takip").upsert({ kayit, ...degisiklik }).select().single();
    if (error) throw new Error(error.message);
    this.takip.set(kayit, data as Takip);
  }

  async notEkle(kayit: string, metin: string) {
    const { data, error } = await this.sb.from("kayit_notlari").insert({ kayit, metin }).select().single();
    if (error) throw new Error(error.message);
    if (!this.notlar.some((n) => n.id === (data as KayitNotu).id)) this.notlar = [data as KayitNotu, ...this.notlar];
  }

  async notSil(id: number) {
    const { error } = await this.sb.from("kayit_notlari").delete().eq("id", id);
    if (error) throw new Error(error.message);
    this.notlar = this.notlar.filter((n) => n.id !== id);
  }
}
