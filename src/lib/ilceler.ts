/*
  Ankara, İstanbul ve İzmir'in ilçeleri; şehir haritalarında kategori → ilçe → alan kademesi için.
  Kurumun konum metninden ("ODTÜ Teknokent, Çankaya, Ankara") ilçe bulunur; kampüs/semt adları ilçeye çevrilir.
*/
const ILCELER: Record<string, string[]> = {
  ankara: ["Akyurt", "Altındağ", "Ayaş", "Bala", "Beypazarı", "Çamlıdere", "Çankaya", "Çubuk", "Elmadağ", "Etimesgut", "Evren", "Gölbaşı", "Güdül", "Haymana", "Kahramankazan", "Kalecik", "Keçiören", "Kızılcahamam", "Mamak", "Nallıhan", "Polatlı", "Pursaklar", "Sincan", "Şereflikoçhisar", "Yenimahalle"],
  istanbul: ["Adalar", "Arnavutköy", "Ataşehir", "Avcılar", "Bağcılar", "Bahçelievler", "Bakırköy", "Başakşehir", "Bayrampaşa", "Beşiktaş", "Beykoz", "Beylikdüzü", "Beyoğlu", "Büyükçekmece", "Çatalca", "Çekmeköy", "Esenler", "Esenyurt", "Eyüpsultan", "Fatih", "Gaziosmanpaşa", "Güngören", "Kadıköy", "Kağıthane", "Kartal", "Küçükçekmece", "Maltepe", "Pendik", "Sancaktepe", "Sarıyer", "Silivri", "Sultanbeyli", "Sultangazi", "Şile", "Şişli", "Tuzla", "Ümraniye", "Üsküdar", "Zeytinburnu"],
  izmir: ["Aliağa", "Balçova", "Bayındır", "Bayraklı", "Bergama", "Beydağ", "Bornova", "Buca", "Çeşme", "Çiğli", "Dikili", "Foça", "Gaziemir", "Güzelbahçe", "Karabağlar", "Karaburun", "Karşıyaka", "Kemalpaşa", "Kınık", "Kiraz", "Konak", "Menderes", "Menemen", "Narlıdere", "Ödemiş", "Seferihisar", "Selçuk", "Tire", "Torbalı", "Urla"],
};
/** Kampüs, teknokent ve semt adları → ilçe */
const SEMTLER: Record<string, Record<string, string>> = {
  ankara: { odtü: "Çankaya", metu: "Çankaya", bilkent: "Çankaya", beytepe: "Çankaya", hacettepe: "Çankaya", ostim: "Yenimahalle", ivedik: "Yenimahalle", "teknopark ankara": "Yenimahalle", gazi: "Yenimahalle", kızılay: "Çankaya", ulus: "Altındağ", "ankara üniversitesi teknokent": "Gölbaşı", tobb: "Çankaya", balgat: "Çankaya", "söğütözü": "Çankaya", "çukurambar": "Çankaya" },
  istanbul: { maslak: "Sarıyer", "itü ari": "Sarıyer", "itü": "Sarıyer", "boğaziçi": "Sarıyer", levent: "Beşiktaş", "yıldız teknopark": "Esenler", "yıldız": "Esenler", "teknopark istanbul": "Pendik", kurtköy: "Pendik", "gebze": "", "kozyatağı": "Kadıköy", "mecidiyeköy": "Şişli", "karaköy": "Beyoğlu", "galata": "Beyoğlu", "kavacık": "Beykoz", "ikitelli": "Başakşehir", "özyeğin": "Çekmeköy", "sabancı": "Tuzla" },
  izmir: { "teknopark izmir": "Urla", "iyte": "Urla", "ege teknopark": "Bornova", "ege üniversitesi": "Bornova", "deü": "Buca", "dokuz eylül": "Buca", alsancak: "Konak", "atatürk osb": "Çiğli", "itob": "Menderes", "ekonomi üniversitesi": "Balçova", "yaşar": "Bornova" },
};

const kucuk = (s: string) => s.toLocaleLowerCase("tr");

/** Konumdaki ilçe (yoksa null). `sehir`: "ankara" | "istanbul" | "izmir" */
export function ilceBul(konum: string, sehir: string): string | null {
  const metin = kucuk(konum);
  for (const ilce of ILCELER[sehir] ?? []) if (new RegExp(`(^|[^\\p{L}])${kucuk(ilce)}([^\\p{L}]|$)`, "u").test(metin)) return ilce;
  for (const [semt, ilce] of Object.entries(SEMTLER[sehir] ?? {})) if (ilce && metin.includes(semt)) return ilce;
  return null;
}
