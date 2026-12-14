/*
  Arayüz metinleri (İngilizce). Anahtarlar tr.ts ile aynı olmak zorunda.
  Özel isimler (NetZero TEKMER, ODTÜ, TÜBİTAK…) Türkçe kalır.
*/
import type { Metinler } from "./tr";

const cogul = (tekil: string, cok: string) => (n: number) => (n === 1 ? tekil : cok);

export const en: Metinler = {
  siteAdi: "Sustainability Ecosystem Map",
  siteAciklamasi:
    "Sustainability ecosystems in Ankara, Istanbul and Izmir: institutions, research centres, startups and support programmes.",
  anaSayfaUst: "City ecosystems",

  tema: { dugme: "Change theme", etiket: "Theme", acik: "Light theme", koyu: "Dark theme" },
  dil: { secici: "Language", tr: "Türkçe", en: "English" },

  menu: {
    bolumler: "Sections",
    kurumKategorileri: "Institution categories",
    harita: "Map",
    kurumlar: "Institutions",
    akademisyenler: "Academics",
    yatirimlar: "Investments",
    takvim: "Calendar",
    isbirlikleri: "Collaborations",
    netzero: "NetZero TEKMER",
    yurtDisi: "International",
    duzenlemeler: "Regulations",
    tumu: "All",
  },

  birim: {
    kayit: cogul("record", "records"),
    kisi: cogul("person", "people"),
    kurum: cogul("institution", "institutions"),
    akademisyen: cogul("academic", "academics"),
    kategori: cogul("category", "categories"),
    universite: cogul("university", "universities"),
    isbirligi: cogul("collaboration", "collaborations"),
    islem: cogul("deal", "deals"),
  },

  ortak: {
    tumu: "All",
    ara: "Search…",
    kaynak: "Source",
    akademikProfil: "Academic profile",
    tumAyrintilar: "Full details →",
    ile: "with",
    tarihYok: "—",
  },

  filtre: {
    dahaFazla: "More filters",
    sehirFiltresi: "City filter",
    sehir: "City",
    kategoriFiltresi: "Category filter",
    kategori: "Category",
    alanFiltresi: "Field filter",
    alan: "Field",
    universiteFiltresi: "University filter",
    turFiltresi: "Type filter",
    yatirimTuru: "Investment type",
    isbirligiTuru: "Collaboration type",
  },

  kurumlar: {
    ara: "Search institutions",
    araOrnek: "Search: solar, waste, ODTÜ, battery…",
    excel: "Download as Excel",
    bos: "No institutions match this filter.",
  },
  kategoriSayfasi: {
    ara: (baslik: string) => `Search ${baslik}`,
    araOrnek: "Search: name, topic, location…",
    bos: "No matching records. Try a different word.",
  },
  akademisyenler: {
    ara: "Search academics",
    araOrnek: "Search: hydrogen, perovskite, CO₂…",
    bos: "No academics match this search. Try a different keyword.",
  },
  yurtDisi: {
    baslik: "International",
    ozet: "Leading people, organisations and start-ups in climate, energy and sustainability around the world, by continent and country.",
    ara: "Search international",
    araOrnek: "Search: hydrogen, Germany, carbon capture…",
    bos: "No matching records.",
    kitaFiltresi: "Continent",
    turFiltresi: "Type",
    kitalar: { avrupa: "Europe", asya: "Asia", "kuzey-amerika": "North America", "guney-amerika": "South America", afrika: "Africa", avustralya: "Australia & Oceania" },
    turler: { kisi: "Person", kurulus: "Organisation", girisim: "Start-up" },
    web: "Website",
    ulke: "countries",
  },
  duzenlemeler: {
    baslik: "Regulations and laws",
    ozet: "Turkish legislation, EU regulations, international agreements and notable climate laws of other countries shaping the sustainability ecosystem, with their targets and current status.",
    ara: "Search regulations",
    araOrnek: "Search: technopark, CBAM, 2053, reporting…",
    bos: "No matching regulations.",
    kapsamFiltresi: "Scope",
    turFiltresi: "Type",
    kapsamlar: { turkiye: "Türkiye", ab: "European Union", uluslararasi: "International", diger: "Other countries" },
    turler: { kanun: "Law", yonetmelik: "Regulation (national)", strateji: "Strategy / plan", anlasma: "Agreement", "ab-tuzugu": "EU regulation", "ab-direktifi": "EU directive", standart: "Standard" },
    durumlar: { yururlukte: "In force", gecis: "Phasing in", muzakere: "Amendment under negotiation" },
    hedefler: "Targets and dates",
    metin: "Official text / source",
  },
  takvim: {
    ara: "Search the calendar",
    araOrnek: "Search: TÜBİTAK, hydrogen, SME…",
    bos: "No matching records.",
    tarih: "Date",
    durum: "Status",
    ayTakvimi: "Monthly calendar",
    oncekiAy: "Previous month",
    sonrakiAy: "Next month",
    buAy: "Today",
    basliyor: "starts",
    sonGun: "last day",
    dahaFazla: (n: number) => `+${n} more`,
  },
  yatirimlar: {
    ara: "Search investments",
    araOrnek: "Search: Evreka, TÜBİTAK, fund…",
    bos: "No matching investments.",
    tutar: "Amount",
    rapor: "Report",
  },
  isbirlikleri: {
    ara: "Search collaborations",
    araOrnek: "Search: ODTÜ, hydrogen, fund…",
    bos: "No matching collaborations.",
  },

  aktor: {
    alan: "Field",
    uzmanlik: "Expertise",
    surdurulebilirlik: "Sustainability",
    yonetim: "Management",
    yoneticiYok: "No management information was found in open sources.",
    capaFirmalar: "Anchor companies",
    firmaYok: "No named companies in the sustainability field were found in the sources.",
    kisiler: "People",
    kisi: "Contact:",
    surdurulebilirlikSatir: "Sustainability:",
    alanBaglantisi: (alan: string) => `All institutions in ${alan}`,
    ikincilAlan: "Secondary field",
  },

  iliskiler: {
    yatirimlar: "Investments",
    isbirlikleri: "Collaborations",
    takvim: "Events and calls",
    arastirmacilar: "Researchers",
  },

  kurumSayfasi: { dizinKaydi: "Directory entry", haritadaGor: "Show on map" },

  sayilar: {
    kurumHaritada: "institutions on the map",
    akademisyen: (universite: number) => `academics · ${universite} universities`,
  },

  harita: {
    tumu: "Türkiye",
    merkezTumu: "TÜRKIYE",
    ankara: "Ankara",
    istanbul: "Istanbul",
    izmir: "Izmir",
    turkiye: "Other cities",
    merkezAnkara: "ANKARA",
    merkezIstanbul: "ISTANBUL",
    merkezIzmir: "IZMIR",
    merkezTurkiye: "OTHER CITIES",
    ankaraBaslik: "Ankara Sustainability Ecosystem Map",
    ankaraAciklama: "Technoparks, TEKMERs, start-ups, research centres, academics and ecosystem actors working on sustainability and green transition in Ankara.",
    istanbulBaslik: "Istanbul Sustainability Ecosystem Map",
    istanbulAciklama: "Institutions, research centres and ecosystem actors working on sustainability and green transition in Istanbul.",
    izmirBaslik: "Izmir Sustainability Ecosystem Map",
    izmirAciklama: "Technoparks, TEKMERs, universities, public institutions and ecosystem actors working on sustainability and green transition in Izmir.",
    turkiyeBaslik: "Other Cities Sustainability Ecosystem Map",
    turkiyeAciklama: "Technology development zones (technoparks), TEKMERs and ecosystem actors in provinces outside Ankara, Istanbul and Izmir.",
    tumuBaslik: "Türkiye Sustainability Ecosystem Map",
    tumuAciklama: "All organisations, academics, events and investments in Ankara, Istanbul, Izmir and other cities on one map.",
    bolgeSecici: "City scope",
    ara: "Search the map",
    araOrnek: "Search the map: hydrogen, ODTÜ, waste…",
    svg: (city: string) => `Map of the ${city} ecosystem divided into category slices`,
    lejant: "Map slices",
  },

  iklim: {
    baslik: "Climate and water: current status",
    aciklama: "Updated automatically from open data sources.",
    sicaklik: "Global temperature anomaly · {ay}",
    sicaklikNot: "relative to {ref} · {yil} average {yilDeger}, warmest year {enSicakYil} ({enSicakDeger})",
    co2: "Atmospheric CO₂ · {ay}",
    co2Not: "+{artis} ppm in a year · ~280 ppm before industrialisation",
    suStresi: "Water stress in Türkiye · {yil}",
    suStresiNot: "freshwater withdrawal as a share of available resources; above 25% counts as water stress (FAO)",
    kisiBasi: "Renewable freshwater per person · Türkiye, {yil}",
    kisiBasiNot: "world average {dunya} m³ · below 1,700 m³ is the water-stress threshold",
    kaynak: "Source",
  },

  durum: {
    etkinlik: { yaklasiyor: "Upcoming", acik: "Ongoing", kapandi: "Took place" },
    destek: { yaklasiyor: "Opening soon", acik: "Open for applications", kapandi: "Closed" },
    yillik: "Annual · next round",
  },
};
