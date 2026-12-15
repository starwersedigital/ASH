/*
  Haritanın veri kaynakları. Her kaynak bir içerik türünü ortak `HaritaDugumu`
  biçimine çevirir ve detay panelinde hangi bileşenin gösterileceğini söyler.
  Harita bileşeni yalnızca bu arayüzü tanır; düğümün aktör mü akademisyen mi
  olduğunu bilmez.

  Haritaya yeni bir içerik türü eklemek: bir kaynak fonksiyonu yazıp
  HARITA_KAYNAKLARI listesine eklemek. Harita kodu değişmez.
*/
import type { AstroComponentFactory } from "astro/runtime/server/index.js";
import {
  akademisyenAramaMetni,
  aktorAlanlari,
  birincilAlanId,
  aktorAramaMetni,
  aktorYolu,
  getAkademisyenler,
  getAktorGruplari,
  getKategoriler,
  getTakvim,
  getUniversiteler,
  getYatirimlar,
  getYatirimTurleri,
  getYurtDisi,
  getAlanlar,
  idSozlugu,
  kayitYolu,
  takvimAramaMetni,
  yatirimAramaMetni,
  type Kategori,
} from "../../lib/content";
import { KITALAR, type Bolge, type HaritaGorunumu } from "../../lib/bolgeler";
import type { Dil } from "../../lib/dil";
import { yol } from "../../lib/yol";
import { searchKey } from "../../lib/text";
import AkademisyenDetay from "../detay/AkademisyenDetay.astro";
import AktorDetay from "../detay/AktorDetay.astro";
import TakvimDetay from "../detay/TakvimDetay.astro";
import YatirimDetay from "../detay/YatirimDetay.astro";
import YurtDisiDetay from "../detay/YurtDisiDetay.astro";
import { metinler } from "../../i18n";
import { seviyeEtiketi } from "../../lib/seviye";
import { ilceBul } from "../../lib/ilceler";

export interface HaritaDugumu {
  /** Haritada benzersiz: "<kaynak>:<kayıt id>" */
  id: string;
  bolgeler: HaritaBolgesi[];
  /** kategoriler.yaml anahtarı: dilimi ve rengi belirler */
  kategori: string;
  ad: string;
  aramaMetni: string;
  /** Sayfa açıldığında seçili gelecek düğüm adayı */
  oneCikan?: boolean;
  /** Kategori görünümünde girdiği dilim. Yoksa kategorinin tamamı tek dilimdir. */
  altGrup?: { id: string; etiket: string; sira: number };
  /** Üçüncü kademe (yalnızca yurt dışı: kıta → ülke → tür): ülke seçilince girdiği dilim */
  ucuncuGrup?: { id: string; etiket: string; sira: number };
  /** Şehir haritalarında ilçe kademesi: ilçe adı, bulunamadıysa "" (yalnızca tek şehirli kurumlarda) */
  ilce?: string;
  /** Girişim aşaması / KOBİ-şirket büyüklüğü: şehir haritalarında alan dilimine tıklanınca açılan kademe */
  seviyeGrubu?: { id: string; etiket: string; sira: number };
  /** Şehir (Türkiye) ya da ülke (yurt dışı): harita altındaki listede gösterilir ve süzülür */
  yer?: string;
  detay: { Bilesen: AstroComponentFactory; props: Record<string, unknown> };
}

/** Şehir kapsamı; liste lib/bolgeler.ts'te */
export type HaritaBolgesi = Bolge;

type HaritaKaynagi = (dil: Dil) => Promise<HaritaDugumu[]>;

export const aktorDugumId = (aktorId: string) => `aktor:${aktorId}`;
/** Haritayı verilen düğüm seçili olarak açan adres. */
export const haritadaGosterYolu = (dugumId: string, dil: Dil) => yol(`/?secim=${encodeURIComponent(dugumId)}`, dil);

async function kategoriBul(id: string, dil: Dil): Promise<Kategori> {
  const kategori = (await getKategoriler(dil)).find((k) => k.id === id);
  if (!kategori) throw new Error(`Harita: "${id}" kategorisi kategoriler.yaml'da yok.`);
  return kategori;
}

const SEHIR_ADLARI: Record<string, string> = { ankara: "Ankara", istanbul: "İstanbul", izmir: "İzmir" };
const IL_DUZELT: Record<string, string> = { Afyon: "Afyonkarahisar" };
/** Kurumun ili: tek büyükşehir kapsamındaysa o şehir, değilse konumun son parçası ("Gebze, Kocaeli" → Kocaeli) */
export function aktorIli(kapsamlar: readonly string[], konum: string): string {
  const sehirler = kapsamlar.filter((k) => SEHIR_ADLARI[k]);
  if (sehirler.length === 1 && !kapsamlar.includes("turkiye")) return SEHIR_ADLARI[sehirler[0]];
  const son = konum.split(",").at(-1)!.trim();
  if (!son || /çevrim|türkiye|\(/i.test(son)) return sehirler.length === 1 ? SEHIR_ADLARI[sehirler[0]] : "Türkiye geneli";
  return IL_DUZELT[son] ?? son;
}

const aktorler: HaritaKaynagi = async (dil) =>
  Promise.all(
    (await getAktorGruplari(dil)).flatMap(({ kategori, aktorler }) =>
      aktorler.map(async (aktor) => {
        const alanlar = await aktorAlanlari(aktor, dil);
        const birincil = alanlar.find((a) => a.id === birincilAlanId(aktor))!;
        return {
          id: aktorDugumId(aktor.id),
          bolgeler: aktor.data.kapsamlar,
          kategori: kategori.id,
          ad: aktor.data.ad,
          aramaMetni: aktorAramaMetni(aktor, alanlar),
          oneCikan: aktor.data.oneCikan,
          yer: aktorIli(aktor.data.kapsamlar, aktor.data.konum),
          ilce: aktor.data.kapsamlar.length === 1 && SEHIR_ADLARI[aktor.data.kapsamlar[0]] ? (ilceBul(aktor.data.konum, aktor.data.kapsamlar[0]) ?? "") : undefined,
          altGrup: { id: birincil.id, etiket: birincil.data.ad, sira: birincil.data.sira },
          seviyeGrubu: (() => {
            const e = seviyeEtiketi(kategori.id, aktor.data.seviye, dil);
            return e ? { id: `seviye-${e.seviye}`, etiket: `${e.seviye} · ${e.ad}`, sira: e.seviye } : undefined;
          })(),
          detay: { Bilesen: AktorDetay, props: { aktor, kategori, sayfaYolu: aktorYolu(kategori, aktor, dil), ozet: true } },
        };
      }),
    ),
  );

const akademisyenler: HaritaKaynagi = async (dil) => {
  const [liste, universiteler, kategori] = await Promise.all([
    getAkademisyenler(dil),
    getUniversiteler().then(idSozlugu),
    kategoriBul("akademisyen", dil),
  ]);
  return liste.map((akademisyen) => {
    const universite = universiteler.get(akademisyen.data.universite)!;
    return {
      id: `akademisyen:${akademisyen.id}`,
      bolgeler: universite.data.kapsamlar,
      kategori: kategori.id,
      ad: akademisyen.data.ad,
      aramaMetni: akademisyenAramaMetni(akademisyen, universite),
      altGrup: { id: universite.id, etiket: universite.data.ad, sira: universite.data.sira },
      yer: universite.data.kapsamlar.length === 1 ? SEHIR_ADLARI[universite.data.kapsamlar[0]] : undefined,
      detay: {
        Bilesen: AkademisyenDetay,
        props: { akademisyen, universite, kategori, sayfaYolu: kayitYolu(kategori, akademisyen.id, dil) },
      },
    };
  });
};

const takvim: HaritaKaynagi = async (dil) => {
  const [liste, kategoriler] = await Promise.all([getTakvim(dil), getKategoriler(dil).then(idSozlugu)]);
  // Yurt dışı etkinlikler Türkiye haritalarında gösterilmez
  return liste.filter((kayit) => !(kayit.data.kapsamlar as string[]).includes("yurtdisi")).map((kayit) => {
    const kategori = kategoriler.get(kayit.data.tur);
    if (!kategori) throw new Error(`Harita: takvim türü "${kayit.data.tur}" kategoriler.yaml'da yok.`);
    return {
      id: `takvim:${kayit.id}`,
      bolgeler: kayit.data.kapsamlar as HaritaBolgesi[],
      kategori: kategori.id,
      ad: kayit.data.ad,
      aramaMetni: takvimAramaMetni(kayit),
      detay: {
        Bilesen: TakvimDetay,
        props: { kayit, kategori, sayfaYolu: kayitYolu(kategori, kayit.id, dil) },
      },
    };
  });
};

const yatirimlar: HaritaKaynagi = async (dil) => {
  const [liste, turler, kategori] = await Promise.all([
    getYatirimlar(dil),
    getYatirimTurleri(dil).then(idSozlugu),
    kategoriBul("yatirim", dil),
  ]);
  return liste.map((yatirim) => {
    const tur = turler.get(yatirim.data.tur)!;
    return {
      id: `yatirim:${yatirim.id}`,
      bolgeler: yatirim.data.kapsamlar,
      kategori: kategori.id,
      ad: yatirim.data.ad,
      aramaMetni: yatirimAramaMetni(yatirim, tur),
      altGrup: { id: tur.id, etiket: tur.data.ad, sira: tur.data.sira },
      detay: {
        Bilesen: YatirimDetay,
        props: { yatirim, tur, kategori, sayfaYolu: kayitYolu(kategori, yatirim.id, dil) },
      },
    };
  });
};

const HARITA_KAYNAKLARI: HaritaKaynagi[] = [aktorler, akademisyenler, takvim, yatirimlar];

/** "tumu": bütün şehirlerin kayıtları birlikte (Türkiye haritası). */
export async function haritaDugumleri(dil: Dil, bolge: HaritaGorunumu): Promise<HaritaDugumu[]> {
  return (await Promise.all(HARITA_KAYNAKLARI.map((kaynak) => kaynak(dil))))
    .flat()
    .filter((dugum) => bolge === "tumu" || dugum.bolgeler.includes(bolge));
}

/**
 * Yurt dışı haritası: dilimler kıtalar (kategori "kita-<kıta>", renk --c-kita-<kıta>), bir kıta seçilince
 * ülkelere göre dilimlenir. Kıtalar kategoriler.yaml'da olmadığı için sözde kategori olarak üretilir.
 */
export async function yurtDisiHaritasi(dil: Dil): Promise<{ kategoriler: Kategori[]; dugumler: HaritaDugumu[] }> {
  const [kayitlar, alanlar, siteKategorileri] = await Promise.all([getYurtDisi(), getAlanlar(dil), getKategoriler(dil).then(idSozlugu)]);
  const t = metinler(dil).yurtDisi;
  const alanAdi = new Map(alanlar.map((a) => [a.id, a.data.ad]));
  const kategoriler = KITALAR.map(
    (k, i) =>
      ({
        id: `kita-${k}`,
        collection: "kategoriler",
        data: { ad: t.kitalar[k], kisaAd: t.kitalar[k], sira: i + 1, yol: "yurt-disi" },
      }) as unknown as Kategori,
  );
  const ulkeSirasi = (kita: string) => {
    const sayac = new Map<string, number>();
    for (const k of kayitlar.filter((x) => x.data.kita === kita)) sayac.set(k.data.ulke, (sayac.get(k.data.ulke) ?? 0) + 1);
    return [...sayac.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "tr")).map(([u]) => u);
  };
  const siralar = new Map(KITALAR.map((k) => [k, ulkeSirasi(k)]));
  const dugumler = kayitlar.map((kayit): HaritaDugumu => {
    const d = kayit.data;
    return {
      id: `yurtdisi:${kayit.id}`,
      bolgeler: [],
      kategori: `kita-${d.kita}`,
      ad: d.ad,
      aramaMetni: searchKey(d.ad, d.ulke, d.sehir, d.rol, kayit.body, d.etiketler, d.alanlar.map((a) => alanAdi.get(a) ?? a)),
      altGrup: { id: `${d.kita}:${d.ulke}`, etiket: d.ulke, sira: siralar.get(d.kita)!.indexOf(d.ulke) },
      yer: d.ulke,
      ucuncuGrup: { id: d.kategori, etiket: siteKategorileri.get(d.kategori)?.data.ad ?? d.kategori, sira: siteKategorileri.get(d.kategori)?.data.sira ?? 99 },
      detay: {
        Bilesen: YurtDisiDetay,
        props: {
          kayit,
          kategoriId: `kita-${d.kita}`,
          kitaAdi: t.kitalar[d.kita],
          kategoriAdi: siteKategorileri.get(d.kategori)?.data.ad ?? d.kategori,
          alanAdlari: d.alanlar.map((a) => alanAdi.get(a) ?? a),
          sayfaYolu: yol(`/yurt-disi/#${kayit.id}`, dil),
        },
      },
    };
  });
  return { kategoriler, dugumler };
}
