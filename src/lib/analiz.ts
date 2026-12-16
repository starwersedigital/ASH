/*
  Ekosistem analizi (/analiz/): bütün sayılar ve bulgular derleme anında sitedeki kayıtlardan hesaplanır.
  Yeni kayıt eklendikçe matrisler, boşluk bulguları ve ilişkiler ağı kendiliğinden güncellenir.
  Bulgular kural tabanlıdır (aşağıdaki BULGU KURALLARI); yorum değil, verideki örüntülerin özeti.
*/
import {
  aktorYolu,
  getAkademisyenler,
  getAktorGruplari,
  getAlanlar,
  getIsbirlikleri,
  getIsbirligiTurleri,
  getUniversiteler,
  getYatirimTurleri,
  getYatirimlar,
  getYurtDisi,
  getDuzenlemeler,
} from "./content";
import { KITALAR } from "./bolgeler";
import { yol } from "./yol";

const DIL = "tr" as const;

/** Matris sütunları: şehir kapsamları + yurt dışı */
export const SEHIRLER = [
  { id: "ankara", ad: "Ankara" },
  { id: "istanbul", ad: "İstanbul" },
  { id: "izmir", ad: "İzmir" },
  { id: "turkiye", ad: "Diğer şehirler" },
] as const;

/** "Kim ne yapıyor" matrisinin sütunları: kurum türü grupları */
export const KITA_ADLARI: Record<(typeof KITALAR)[number], string> = {
  avrupa: "Avrupa",
  asya: "Asya",
  "kuzey-amerika": "K. Amerika",
  "guney-amerika": "G. Amerika",
  afrika: "Afrika",
  avustralya: "Okyanusya",
};

export const ROLLER = [
  { id: "girisim", ad: "Girişim", kategoriler: ["girisim"] },
  { id: "sanayi", ad: "KOBİ & şirket", kategoriler: ["kobi", "sirket"] },
  { id: "arastirma", ad: "Araştırma", kategoriler: ["arastirma"] },
  { id: "kulucka", ad: "Teknopark & TEKMER", kategoriler: ["teknopark", "tekmer"] },
  { id: "kamu", ad: "Kamu & küme", kategoriler: ["kamu"] },
  { id: "ag", ad: "Platform & topluluk", kategoriler: ["platform", "topluluk", "uygulama"] },
] as const;
type RolId = (typeof ROLLER)[number]["id"];

/**
  Yurt dışı tablosunun sütunları: Türkiye'deki rol gruplarıyla aynı ayrım (girişim, KOBİ & şirket,
  teknopark & kuluçka, araştırma), kamu/destek/yatırımcı birlikte, kişiler (akademisyen ve diğer kişiler) ayrı.
*/
export const DIS_ROLLER = [
  { id: "girisim", ad: "Girişim" },
  { id: "sanayi", ad: "KOBİ & şirket" },
  { id: "kulucka", ad: "Teknopark & kuluçka" },
  { id: "arastirma", ad: "Araştırma" },
  { id: "kamu", ad: "Kamu, destek & yatırım" },
  { id: "kisi", ad: "Kişi" },
  { id: "diger", ad: "Platform & topluluk" },
] as const;
type DisRol = (typeof DIS_ROLLER)[number]["id"];
function disRol(k: { data: { tur: string; kategori: string } }): DisRol {
  if (k.data.tur === "kisi" || k.data.kategori === "akademisyen") return "kisi";
  if (["kamu", "destek", "yatirim"].includes(k.data.kategori)) return "kamu";
  const rol = ROLLER.find((r) => (r.kategoriler as readonly string[]).includes(k.data.kategori))?.id;
  return rol === "girisim" || rol === "sanayi" || rol === "kulucka" || rol === "arastirma" ? rol : "diger";
}

export interface Bulgu {
  tur: "firsat" | "acik" | "risk" | "guclu";
  baslik: string;
  metin: string;
  puan: number; // sıralama için; büyük = daha dikkat çekici
  /** Tıklayınca açılan ayrıntıda gösterilecek listeler (anahtar: `listeler` sözlüğünde) */
  listeler?: { etiket: string; anahtar: string }[];
}

/** Sayıya tıklayınca açılan listelerin satırı */
export interface Varlik {
  ad: string;
  alt: string;
  yol?: string;
}

export interface AgDugumu {
  id: string;
  ad: string;
  tur: "kurum" | "universite" | "dis";
  kategori?: string;
  derece: number;
  yol?: string;
  /** Süzgeç için yer anahtarları: şehir kapsamları (ankara, istanbul…) ya da `ulke:Almanya` */
  yerler: string[];
  x: number;
  y: number;
}

export interface AgKenari {
  a: string;
  b: string;
  tur: "isbirligi" | "yatirim" | "akademi";
}

const yuzde = (pay: number, payda: number) => (payda ? Math.round((pay / payda) * 100) : 0);

export async function analizEt() {
  const [gruplar, alanlar, yurtdisi, yatirimlar, yatirimTurleri, isbirlikleri, isbirligiTurleri, akademisyenler, universiteler, duzenlemeler] =
    await Promise.all([
      getAktorGruplari(DIL),
      getAlanlar(DIL),
      getYurtDisi(),
      getYatirimlar(DIL),
      getYatirimTurleri(DIL),
      getIsbirlikleri(DIL),
      getIsbirligiTurleri(DIL),
      getAkademisyenler(DIL),
      getUniversiteler(),
      getDuzenlemeler(),
    ]);

  const aktorler = gruplar.flatMap((g) => g.aktorler.map((a) => ({ aktor: a, kategori: g.kategori })));
  const aktorBilgi = new Map(aktorler.map((x) => [x.aktor.id, x]));
  const rolu = (kategori: string): RolId | undefined => ROLLER.find((r) => (r.kategoriler as readonly string[]).includes(kategori))?.id;

  // --- Tıklanabilir sayılar: her sayının arkasındaki kayıtlar (varlık dizisine indeksle) ----------------
  const varliklar: Varlik[] = [];
  const varlikNo = new Map<string, number>();
  const listeler: Record<string, number[]> = {};
  const varlik = (anahtar: string, v: () => Varlik) => {
    if (!varlikNo.has(anahtar)) varlikNo.set(anahtar, varliklar.push(v()) - 1);
    return varlikNo.get(anahtar)!;
  };
  const listeye = (liste: string, no: number) => {
    const l = (listeler[liste] ??= []);
    if (!l.includes(no)) l.push(no);
  };
  const aktorNo = (x: (typeof aktorler)[number]) =>
    varlik(`a:${x.aktor.id}`, () => ({ ad: x.aktor.data.ad, alt: `${x.kategori.data.ad} · ${x.aktor.data.kapsamlar.map((k) => SEHIRLER.find((s) => s.id === k)?.ad ?? k).join(", ")}`, yol: aktorYolu(x.kategori, x.aktor, DIL) }));
  const disNo = (k: (typeof yurtdisi)[number]) =>
    varlik(`y:${k.id}`, () => ({ ad: k.data.ad, alt: `${k.data.ulke} · ${KITA_ADLARI[k.data.kita as keyof typeof KITA_ADLARI] ?? k.data.kita}`, yol: yol(`/yurt-disi/#${k.id}`, DIL) }));
  const yatNo = (y: (typeof yatirimlar)[number]) =>
    varlik(`i:${y.id}`, () => ({ ad: y.data.ad, alt: `${y.data.yatirimci} · ${y.data.tutar}`, yol: yol(`/yatirimlar/#${y.id}`, DIL) }));

  // --- Alan × şehir ve alan × rol matrisleri -----------------------------------------------------
  // Bir kurum en çok 3 alana yazılır; her alanında bir kez sayılır (birincil alan ayrımı yapılmaz).
  const bos = () => Object.fromEntries(alanlar.map((a) => [a.id, 0])) as Record<string, number>;
  const sehirMatrisi = Object.fromEntries(SEHIRLER.map((s) => [s.id, bos()])) as Record<string, Record<string, number>>;
  const rolMatrisi = Object.fromEntries(ROLLER.map((r) => [r.id, bos()])) as Record<string, Record<string, number>>;
  const yurtdisiAlan = bos();
  const yatirimAlan = bos();
  const yerelToplam = bos();

  for (const x of aktorler) {
    const { aktor } = x;
    const rol = rolu(aktor.data.kategori);
    const no = aktorNo(x);
    listeye("t:kurum", no);
    if (aktor.data.kategori === "girisim") listeye("t:girisim", no);
    for (const alan of aktor.data.alanlar) {
      yerelToplam[alan]++;
      listeye(`a:${alan}`, no);
      for (const s of aktor.data.kapsamlar) {
        sehirMatrisi[s][alan]++;
        listeye(`sa:${s}:${alan}`, no);
      }
      if (rol) {
        rolMatrisi[rol][alan]++;
        listeye(`ra:${rol}:${alan}`, no);
      }
    }
  }
  for (const k of yurtdisi) {
    listeye("t:yurtdisi", disNo(k));
    for (const alan of k.data.alanlar) {
      yurtdisiAlan[alan]++;
      listeye(`yd:${alan}`, disNo(k));
    }
  }
  // Yatırımın alanı: yatırımı alan kurumların alanları
  for (const y of yatirimlar) {
    const alanSet = new Set(y.data.aktorler.flatMap((id) => aktorBilgi.get(id)?.aktor.data.alanlar ?? []));
    listeye("t:yatirim", yatNo(y));
    for (const alan of alanSet) {
      yatirimAlan[alan]++;
      listeye(`ya:${alan}`, yatNo(y));
    }
  }

  const alanSatirlari = alanlar
    .filter((a) => a.id !== "genel")
    .map((a) => ({
      id: a.id,
      ad: a.data.ad,
      sehir: Object.fromEntries(SEHIRLER.map((s) => [s.id, sehirMatrisi[s.id][a.id]])) as Record<string, number>,
      rol: Object.fromEntries(ROLLER.map((r) => [r.id, rolMatrisi[r.id][a.id]])) as Record<string, number>,
      yurtdisi: yurtdisiAlan[a.id],
      yatirim: yatirimAlan[a.id],
      toplam: yerelToplam[a.id],
    }))
    .sort((x, y) => y.toplam - x.toplam);

  // --- BULGU KURALLARI -----------------------------------------------------------------------------
  const bulgular: Bulgu[] = [];
  const yerelGenel = alanSatirlari.reduce((n, a) => n + a.toplam, 0);
  const disGenel = alanSatirlari.reduce((n, a) => n + a.yurtdisi, 0);

  for (const a of alanSatirlari) {
    const { girisim, arastirma, sanayi, kamu, ag } = a.rol;

    // 1. Araştırma var, girişim yok/az: teknoloji transferi fırsatı
    if (arastirma >= 2 && girisim <= arastirma / 2) {
      bulgular.push({
        tur: "firsat",
        baslik: `${a.ad}: teknoloji transferi fırsatı`,
        metin: `${arastirma} araştırma merkezine karşılık yalnızca ${girisim} girişim var. Merkezlerden spin-off çıkarmaya ve kuluçka programına yönlendirmeye uygun alan.`,
        puan: 60 + arastirma * 4 - girisim * 3,
        listeler: [{ etiket: "Araştırma merkezleri", anahtar: `ra:arastirma:${a.id}` }, { etiket: "Girişimler", anahtar: `ra:girisim:${a.id}` }],
      });
    }
    // 2. Girişim yoğun, yatırım kaydı az: finansman açığı
    if (girisim >= 4 && a.yatirim <= girisim / 4) {
      bulgular.push({
        tur: "acik",
        baslik: `${a.ad}: finansman açığı`,
        metin: `${girisim} girişime karşılık bu alanda ${a.yatirim} yatırım kaydı var. Yatırımcı buluşmaları, melek ağları ve hibe eşleştirmesi için öncelikli alan.`,
        puan: 55 + girisim * 3 - a.yatirim * 5,
        listeler: [{ etiket: "Girişimler", anahtar: `ra:girisim:${a.id}` }, { etiket: "Yatırım kayıtları", anahtar: `ya:${a.id}` }],
      });
    }
    // 3. Dünyada payı belirgin şekilde yüksek, Türkiye'de düşük: küresel trend, yerel boşluk
    const disPay = yuzde(a.yurtdisi, disGenel);
    const yerelPay = yuzde(a.toplam, yerelGenel);
    if (a.yurtdisi >= 3 && disPay >= yerelPay * 1.8) {
      bulgular.push({
        tur: "firsat",
        baslik: `${a.ad}: küresel trend, yerel boşluk`,
        metin: `Yurt dışı kayıtlarının %${disPay}'i bu alanda, Türkiye kayıtlarının ise %${yerelPay}'i. Dünyada hızla büyüyen bir alan; yerel girişim ve iş birliği için açık alan.`,
        puan: 50 + (disPay - yerelPay) * 2,
        listeler: [{ etiket: "Yurt dışı kayıtları", anahtar: `yd:${a.id}` }, { etiket: "Türkiye kayıtları", anahtar: `a:${a.id}` }],
      });
    }
    // 4. Tek şehre bağımlılık
    const sehirToplam = SEHIRLER.reduce((n, s) => n + a.sehir[s.id], 0);
    const enCok = SEHIRLER.map((s) => ({ ...s, n: a.sehir[s.id] })).sort((x, y) => y.n - x.n)[0];
    if (sehirToplam >= 6 && enCok.n / sehirToplam >= 0.7) {
      bulgular.push({
        tur: "risk",
        baslik: `${a.ad}: ${enCok.ad}'da yoğunlaşma`,
        metin: `Bu alandaki kayıtların %${yuzde(enCok.n, sehirToplam)}'i ${enCok.ad}'da. Diğer şehirlerde aynı alana yönelik çağrı ve programlar boşluğu doldurabilir.`,
        puan: 40 + yuzde(enCok.n, sehirToplam) / 2,
        listeler: SEHIRLER.map((s) => ({ etiket: s.ad, anahtar: `sa:${s.id}:${a.id}` })),
      });
    }
    // 5. Girişim var ama destek (kamu/platform) yok
    if (girisim >= 3 && kamu + ag === 0) {
      bulgular.push({
        tur: "acik",
        baslik: `${a.ad}: destek mekanizması eksik`,
        metin: `${girisim} girişim var ama bu alana odaklanan kamu kurumu, küme ya da platform kaydı yok. Sektörel ağ veya hızlandırıcı kurulabilir.`,
        puan: 45 + girisim * 2,
        listeler: [{ etiket: "Girişimler", anahtar: `ra:girisim:${a.id}` }],
      });
    }
    // 6. Sanayi talebi var, girişim arzı yok: kurumsal açık inovasyon fırsatı
    if (sanayi >= 4 && girisim <= 1) {
      bulgular.push({
        tur: "firsat",
        baslik: `${a.ad}: açık inovasyon fırsatı`,
        metin: `${sanayi} KOBİ/şirket bu alanda çalışıyor, girişim sayısı ${girisim}. Sanayinin problemlerini girişimlerle eşleştiren bir açık inovasyon çağrısı (ör. Askıda problem) değerli olur.`,
        puan: 45 + sanayi * 2,
        listeler: [{ etiket: "KOBİ ve şirketler", anahtar: `ra:sanayi:${a.id}` }, { etiket: "Girişimler", anahtar: `ra:girisim:${a.id}` }],
      });
    }
    // 7. Güçlü alan: her rolde temsil ve yatırım
    const doluRol = ROLLER.filter((r) => a.rol[r.id] > 0).length;
    if (doluRol >= 5 && a.yatirim >= 2) {
      bulgular.push({
        tur: "guclu",
        baslik: `${a.ad}: olgun ekosistem`,
        metin: `${doluRol}/${ROLLER.length} kurum türünde temsil ve ${a.yatirim} yatırım kaydı var. Ölçeklenme, ihracat ve uluslararası iş birliği aşamasına uygun.`,
        puan: 30 + doluRol * 3 + a.yatirim,
        listeler: [...ROLLER.map((r) => ({ etiket: r.ad, anahtar: `ra:${r.id}:${a.id}` })), { etiket: "Yatırım kayıtları", anahtar: `ya:${a.id}` }],
      });
    }
    // 8. Neredeyse boş alan
    if (a.toplam <= 2) {
      bulgular.push({
        tur: "acik",
        baslik: `${a.ad}: beyaz alan`,
        metin: `Haritada bu alanda yalnızca ${a.toplam} kurum var. Ya gerçekten boş bir alan ya da veri eksik; iki durumda da öncelikli tarama gerektirir.`,
        puan: 35,
        listeler: [{ etiket: "Kurumlar", anahtar: `a:${a.id}` }],
      });
    }
  }

  // Şehir düzeyi: girişim başına kuluçka kapasitesi
  const sehirOzetleri = SEHIRLER.map((s) => {
    const burada = aktorler.filter((x) => (x.aktor.data.kapsamlar as readonly string[]).includes(s.id));
    for (const x of burada) {
      listeye(`s:${s.id}:toplam`, aktorNo(x));
      const r = rolu(x.aktor.data.kategori);
      if (r) listeye(`s:${s.id}:${r}`, aktorNo(x));
    }
    for (const y of yatirimlar) if ((y.data.kapsamlar as readonly string[]).includes(s.id)) listeye(`s:${s.id}:yatirim`, yatNo(y));
    const say = (rol: RolId) => burada.filter((x) => rolu(x.aktor.data.kategori) === rol).length;
    return {
      ...s,
      toplam: burada.length,
      girisim: say("girisim"),
      kulucka: say("kulucka"),
      arastirma: say("arastirma"),
      sanayi: say("sanayi"),
      yatirim: yatirimlar.filter((y) => (y.data.kapsamlar as readonly string[]).includes(s.id)).length,
    };
  });
  for (const s of sehirOzetleri) {
    if (s.kulucka >= 5 && s.girisim < s.kulucka) {
      bulgular.push({
        tur: "firsat",
        baslik: `${s.ad}: kuluçka kapasitesi boşta`,
        metin: `${s.kulucka} teknopark/TEKMER'e karşılık ${s.girisim} sürdürülebilirlik girişimi kayıtlı. Bu kuluçka altyapısı yeşil girişim çağrılarıyla doldurulabilir.`,
        puan: 50 + (s.kulucka - s.girisim),
        listeler: [{ etiket: "Teknopark ve TEKMER'ler", anahtar: `s:${s.id}:kulucka` }, { etiket: "Girişimler", anahtar: `s:${s.id}:girisim` }],
      });
    }
  }

  // --- Yurt dışı: kıta × alan, ülkeler, Türkiye–dünya karşılaştırması ---------------------------------
  const kitaMatrisi = Object.fromEntries(KITALAR.map((k) => [k, bos()])) as Record<string, Record<string, number>>;
  for (const k of yurtdisi) {
    listeye(`k:${k.data.kita}:toplam`, disNo(k));
    listeye(`k:${k.data.kita}:${disRol(k)}`, disNo(k));
    listeye(`u:${k.data.ulke}`, disNo(k));
    for (const alan of k.data.alanlar) {
      kitaMatrisi[k.data.kita][alan]++;
      listeye(`ka:${k.data.kita}:${alan}`, disNo(k));
    }
  }
  const kitaOzetleri = KITALAR.map((k) => {
    const burada = yurtdisi.filter((x) => x.data.kita === k);
    const say = (rol: DisRol) => burada.filter((x) => disRol(x) === rol).length;
    return {
      id: k,
      ad: KITA_ADLARI[k],
      toplam: burada.length,
      ...(Object.fromEntries(DIS_ROLLER.map((r) => [r.id, say(r.id)])) as Record<DisRol, number>),
      ulke: new Set(burada.map((x) => x.data.ulke)).size,
    };
  });
  const ulkeSayaci = new Map<string, number>();
  for (const k of yurtdisi) ulkeSayaci.set(k.data.ulke, (ulkeSayaci.get(k.data.ulke) ?? 0) + 1);
  const enCokUlkeler = [...ulkeSayaci.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10);
  const kitaAlanSatirlari = alanSatirlari.map((a) => ({
    id: a.id,
    ad: a.ad,
    kita: Object.fromEntries(KITALAR.map((k) => [k, kitaMatrisi[k][a.id]])) as Record<string, number>,
    yerelPay: yuzde(a.toplam, yerelGenel),
    disPay: yuzde(a.yurtdisi, disGenel),
  }));

  // Dünyada girişim ağırlıklı alan, Türkiye'de girişimi zayıf: model alınacak örnekler
  for (const a of alanSatirlari) {
    const disGirisim = yurtdisi.filter((x) => x.data.kategori === "girisim" && x.data.alanlar.includes(a.id)).length;
    if (disGirisim >= 4 && a.rol.girisim <= 3) {
      const ornekler = yurtdisi
        .filter((x) => x.data.kategori === "girisim" && x.data.alanlar.includes(a.id))
        .slice(0, 3)
        .map((x) => `${x.data.ad} (${x.data.ulke})`)
        .join(", ");
      bulgular.push({
        tur: "firsat",
        baslik: `${a.ad}: yurt dışında model girişimler var`,
        metin: `Yurt dışında bu alanda ${disGirisim} girişim kayıtlı, Türkiye'de ${a.rol.girisim}. Örnekler: ${ornekler}. Yerel uyarlama ya da ortaklık fırsatı.`,
        puan: 48 + disGirisim * 2 - a.rol.girisim * 3,
        listeler: [{ etiket: "Yurt dışı kayıtları", anahtar: `yd:${a.id}` }, { etiket: "Türkiye'deki girişimler", anahtar: `ra:girisim:${a.id}` }],
      });
    }
  }

  bulgular.sort((a, b) => b.puan - a.puan);

  // --- İlişkiler ağı -------------------------------------------------------------------------------
  const dugumler = new Map<string, Omit<AgDugumu, "x" | "y">>();
  const kenarlar: AgKenari[] = [];
  const kenarAnahtari = new Set<string>();
  const universiteAd = new Map(universiteler.map((u) => [u.id, u.data.ad]));
  const universiteYeri = new Map(universiteler.map((u) => [u.id, [...u.data.kapsamlar] as string[]]));
  // Haritada olmayan taraflar: adı yurt dışı rehberindeki bir kayda uyuyorsa ülkesi bilinir
  const sade = (s: string) => s.toLocaleLowerCase("tr").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  const yurtDisiAdlari = yurtdisi.map((d) => ({ ad: sade(d.data.ad), ulke: d.data.ulke })).filter((d) => d.ad.length >= 4);
  // Rehberde olmayan ama yabancı olduğu bilinen taraflar
  const BILINEN_YABANCILAR: [RegExp, string][] = [
    [/^macaristan/i, "Macaristan"],
    [/farasis/i, "Çin"],
    [/emirates nbd/i, "BAE"],
    [/ppf grubu/i, "Çekya"],
    [/digital realty/i, "ABD"],
    [/dünya bankası|nato diana/i, "Uluslararası"],
    [/^ab ipa|avrupa birliği|horizon/i, "Avrupa Birliği"],
  ];
  const disUlkesi = (ad: string) => {
    const bilinen = BILINEN_YABANCILAR.find(([r]) => r.test(ad));
    if (bilinen) return bilinen[1];
    const s = sade(ad);
    return yurtDisiAdlari.find((d) => d.ad === s || (s.length >= 6 && (` ${s} `.includes(` ${d.ad} `) || ` ${d.ad} `.includes(` ${s} `))))?.ulke;
  };

  const dugum = (id: string): string => {
    if (!dugumler.has(id)) {
      const [tur, anahtar] = id.split(":", 2) as [AgDugumu["tur"], string];
      if (tur === "kurum") {
        const x = aktorBilgi.get(anahtar)!;
        dugumler.set(id, { id, ad: x.aktor.data.ad, tur, kategori: x.kategori.id, derece: 0, yol: aktorYolu(x.kategori, x.aktor, DIL), yerler: [...x.aktor.data.kapsamlar] });
      } else if (tur === "universite") {
        dugumler.set(id, { id, ad: universiteAd.get(anahtar) ?? anahtar, tur, derece: 0, yol: `/akademisyenler/?universite=${anahtar}`, yerler: universiteYeri.get(anahtar) ?? [] });
      } else {
        const ulke = disUlkesi(anahtar);
        dugumler.set(id, { id, ad: anahtar, tur, derece: 0, yerler: ulke ? [`ulke:${ulke}`] : [] });
      }
    }
    return id;
  };
  const bagla = (a: string, b: string, tur: AgKenari["tur"]) => {
    if (a === b) return;
    const k = [a, b].sort().join("|");
    if (kenarAnahtari.has(k)) return;
    kenarAnahtari.add(k);
    kenarlar.push({ a: dugum(a), b: dugum(b), tur });
    dugumler.get(a)!.derece++;
    dugumler.get(b)!.derece++;
  };
  const tarafId = (t: { aktor?: string; universite?: string; ad?: string }) =>
    t.aktor ? `kurum:${t.aktor}` : t.universite ? `universite:${t.universite}` : `dis:${t.ad}`;

  for (const ib of isbirlikleri) {
    const t = ib.data.taraflar.map(tarafId);
    for (let i = 0; i < t.length; i++) for (let j = i + 1; j < t.length; j++) bagla(t[i], t[j], "isbirligi");
  }
  for (const y of yatirimlar) {
    for (const id of y.data.aktorler) if (aktorBilgi.has(id)) bagla(`dis:${y.data.yatirimci}`, `kurum:${id}`, "yatirim");
  }
  for (const a of akademisyenler) {
    for (const id of a.data.aktorler) if (aktorBilgi.has(id)) bagla(`universite:${a.data.universite}`, `kurum:${id}`, "akademi");
  }

  const ag = yerlestir([...dugumler.values()], kenarlar);
  const enBagli = [...ag].sort((a, b) => b.derece - a.derece).slice(0, 12);
  // Ağ süzgecinin seçenekleri: şehirler, sonra ağda düğümü olan ülkeler (düğüm sayısıyla)
  const yerSayisi = new Map<string, number>();
  for (const d of ag) for (const y of d.yerler) yerSayisi.set(y, (yerSayisi.get(y) ?? 0) + 1);
  const agYerleri = [
    ...SEHIRLER.filter((s) => yerSayisi.has(s.id)).map((s) => ({ id: s.id, ad: s.ad, n: yerSayisi.get(s.id)! })),
    ...[...yerSayisi]
      .filter(([y]) => y.startsWith("ulke:"))
      .map(([y, n]) => ({ id: y, ad: y.slice(5), n }))
      .sort((a, b) => a.ad.localeCompare(b.ad, "tr")),
  ];

  // --- Yatırım akışı -------------------------------------------------------------------------------
  const yatirimTuruSayilari = yatirimTurleri
    .map((t) => ({ ad: t.data.ad, n: yatirimlar.filter((y) => y.data.tur === t.id).length }))
    .filter((t) => t.n > 0);
  const yatirimcilar = new Map<string, number>();
  for (const y of yatirimlar) for (const ad of y.data.yatirimci.split(/,| ve |;/).map((s) => s.trim()).filter(Boolean)) yatirimcilar.set(ad, (yatirimcilar.get(ad) ?? 0) + 1);
  const enAktifYatirimcilar = [...yatirimcilar.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);
  const isbirligiTuruSayilari = isbirligiTurleri
    .map((t) => ({ ad: t.data.ad, n: isbirlikleri.filter((x) => x.data.tur === t.id).length }))
    .filter((t) => t.n > 0);

  return {
    toplamlar: {
      kurum: aktorler.length,
      girisim: aktorler.filter((x) => x.aktor.data.kategori === "girisim").length,
      akademisyen: akademisyenler.length,
      yatirim: yatirimlar.length,
      isbirligi: isbirlikleri.length,
      yurtdisi: yurtdisi.length,
      duzenleme: duzenlemeler.length,
      baglanti: kenarlar.length,
    },
    alanSatirlari,
    sehirOzetleri,
    kitaOzetleri,
    kitaAlanSatirlari,
    enCokUlkeler,
    bulgular,
    ag,
    kenarlar,
    enBagli,
    agYerleri,
    yatirimTuruSayilari,
    enAktifYatirimcilar,
    isbirligiTuruSayilari,
    varliklar,
    listeler,
  };
}

/**
 * Ağ yerleşimi: derleme anında çalışan basit kuvvet benzetimi (itme + yay + merkeze çekim).
 * Rastgelelik yok (başlangıç konumu düğüm sırasından), her derlemede aynı çizim çıkar.
 */
function yerlestir(dugumler: Omit<AgDugumu, "x" | "y">[], kenarlar: AgKenari[], G = 1000, Y = 640): AgDugumu[] {
  const n = dugumler.length;
  const sira = new Map(dugumler.map((d, i) => [d.id, i]));
  // Başlangıç: altın açılı sarmal, çerçevenin içinde
  const x = dugumler.map((_, i) => G / 2 + Math.cos(i * 2.399) * 420 * Math.sqrt((i + 0.5) / Math.max(n, 1)));
  const y = dugumler.map((_, i) => Y / 2 + Math.sin(i * 2.399) * 270 * Math.sqrt((i + 0.5) / Math.max(n, 1)));
  const menzil = 25 * 25 * 16; // itme yalnızca yakın düğümler arasında (aksi halde toplam itme merkeze çekimi yener)
  const k = Math.sqrt((G * Y) / Math.max(n, 1)) * 0.45;
  for (let adim = 0; adim < 400; adim++) {
    const sicaklik = 14 * (1 - adim / 400) + 0.3;
    const dx = new Array(n).fill(0);
    const dy = new Array(n).fill(0);
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        let ex = x[i] - x[j];
        let ey = y[i] - y[j];
        const d2 = ex * ex + ey * ey + 0.01;
        if (d2 > menzil) continue;
        const f = (k * k) / d2;
        ex *= f;
        ey *= f;
        dx[i] += ex; dy[i] += ey; dx[j] -= ex; dy[j] -= ey;
      }
    }
    for (const e of kenarlar) {
      const i = sira.get(e.a)!;
      const j = sira.get(e.b)!;
      const ex = x[i] - x[j];
      const ey = y[i] - y[j];
      const d = Math.sqrt(ex * ex + ey * ey) + 0.01;
      const f = d / k;
      dx[i] -= ex * f; dy[i] -= ey * f; dx[j] += ex * f; dy[j] += ey * f;
    }
    for (let i = 0; i < n; i++) {
      // Merkeze çekim: bağlantısız küçük kümelerin kenarlara savrulmasını önler
      dx[i] += (G / 2 - x[i]) * 0.03;
      dy[i] += (Y / 2 - y[i]) * 0.05;
      const d = Math.sqrt(dx[i] * dx[i] + dy[i] * dy[i]) + 0.01;
      x[i] = Math.min(G - 20, Math.max(20, x[i] + (dx[i] / d) * Math.min(d, sicaklik)));
      y[i] = Math.min(Y - 20, Math.max(20, y[i] + (dy[i] / d) * Math.min(d, sicaklik)));
    }
  }
  return dugumler.map((d, i) => ({ ...d, x: Math.round(x[i]), y: Math.round(y[i]) }));
}
