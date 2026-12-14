/*
  Arayüz metinleri (Türkçe). Bileşen ve sayfalardaki sabit metinlerin tek kaynağı; içerik
  metinleri (kurum açıklamaları vb.) burada değil, src/content/'te. İngilizcesi en.ts'te ve
  aynı anahtarları taşımak zorunda (eksik anahtar derlemede hata verir).

  Sayıya bağlı metinler fonksiyondur; dilin çoğul kuralı burada kalır.
*/
export const tr = {
  siteAdi: "Sürdürülebilirlik Ekosistemi Haritası",
  siteAciklamasi:
    "Ankara, İstanbul ve İzmir'in sürdürülebilirlik ekosistemleri: kurumlar, araştırma merkezleri, girişimler ve destekler.",
  anaSayfaUst: "Şehir ekosistemleri",

  tema: { dugme: "Temayı değiştir", etiket: "Tema", acik: "Açık tema", koyu: "Koyu tema" },
  dil: { secici: "Dil", tr: "Türkçe", en: "English" },

  menu: {
    bolumler: "Bölümler",
    kurumKategorileri: "Kurum kategorileri",
    harita: "Harita",
    kurumlar: "Kurumlar",
    akademisyenler: "Akademisyenler",
    yatirimlar: "Yatırımlar",
    takvim: "Takvim",
    isbirlikleri: "İş Birlikleri",
    netzero: "NetZero TEKMER",
    yurtDisi: "Yurt Dışı",
    tumu: "Tümü",
  },

  birim: {
    kayit: (_n: number) => "kayıt",
    kisi: (_n: number) => "kişi",
    kurum: (_n: number) => "kurum",
    akademisyen: (_n: number) => "akademisyen",
    kategori: (_n: number) => "kategori",
    universite: (_n: number) => "üniversite",
    isbirligi: (_n: number) => "iş birliği",
    islem: (_n: number) => "işlem",
  },

  ortak: {
    tumu: "Tümü",
    ara: "Ara…",
    kaynak: "Kaynak",
    akademikProfil: "Akademik profil",
    tumAyrintilar: "Tüm ayrıntılar →",
    ile: "ile",
    tarihYok: "—",
  },

  filtre: {
    sehirFiltresi: "Şehir filtresi",
    dahaFazla: "Daha fazla filtre",
    sehir: "Şehir",
    kategoriFiltresi: "Kategori filtresi",
    kategori: "Kategori",
    alanFiltresi: "Alan filtresi",
    alan: "Alan",
    universiteFiltresi: "Üniversite filtresi",
    turFiltresi: "Tür filtresi",
    yatirimTuru: "Yatırım türü",
    isbirligiTuru: "İş birliği türü",
  },

  kurumlar: {
    ara: "Kurumlarda ara",
    araOrnek: "Ara: güneş, atık, ODTÜ, batarya…",
    excel: "Excel olarak indir",
    bos: "Bu filtreyle eşleşen kurum yok.",
  },
  kategoriSayfasi: {
    ara: (baslik: string) => `${baslik} içinde ara`,
    araOrnek: "Ara: ad, konu, konum…",
    bos: "Eşleşen kayıt yok. Farklı bir kelime deneyin.",
  },
  akademisyenler: {
    ara: "Akademisyen ara",
    araOrnek: "Ara: hidrojen, perovskit, CO₂…",
    bos: "Bu aramayla eşleşen akademisyen yok. Farklı bir anahtar kelime deneyin.",
  },
  yurtDisi: {
    baslik: "Yurt dışı",
    ozet: "Dünyada iklim, enerji ve sürdürülebilirlik alanında öne çıkan kişiler, kuruluşlar ve girişimler; kıtaya ve ülkeye göre.",
    ara: "Yurt dışında ara",
    araOrnek: "Ara: hidrojen, Almanya, karbon yakalama…",
    bos: "Eşleşen kayıt yok.",
    kitaFiltresi: "Kıta",
    turFiltresi: "Tür",
    kitalar: { avrupa: "Avrupa", asya: "Asya", "kuzey-amerika": "Kuzey Amerika", "guney-amerika": "Güney Amerika", afrika: "Afrika", avustralya: "Avustralya ve Okyanusya" },
    turler: { kisi: "Kişi", kurulus: "Kuruluş", girisim: "Girişim" },
    web: "Web",
    ulke: "ülke",
  },
  takvim: {
    ara: "Takvimde ara",
    araOrnek: "Ara: TÜBİTAK, hidrojen, KOBİ…",
    bos: "Eşleşen kayıt yok.",
    tarih: "Tarih",
    durum: "Durum",
    ayTakvimi: "Aylık takvim",
    oncekiAy: "Önceki ay",
    sonrakiAy: "Sonraki ay",
    buAy: "Bugün",
    basliyor: "başlıyor",
    sonGun: "son gün",
    dahaFazla: (n: number) => `+${n} daha`,
  },
  yatirimlar: {
    ara: "Yatırımlarda ara",
    araOrnek: "Ara: Evreka, TÜBİTAK, fon…",
    bos: "Eşleşen yatırım yok.",
    tutar: "Tutar",
    rapor: "Rapor",
  },
  isbirlikleri: {
    ara: "İş birliklerinde ara",
    araOrnek: "Ara: ODTÜ, hidrojen, fon…",
    bos: "Eşleşen iş birliği yok.",
  },

  aktor: {
    alan: "Alan",
    uzmanlik: "Uzmanlık",
    surdurulebilirlik: "Sürdürülebilirlik",
    yonetim: "Yönetim",
    yoneticiYok: "Yönetici bilgisi açık kaynaklarda bulunamadı.",
    capaFirmalar: "Çapa firmalar",
    firmaYok: "Kaynaklarda sürdürülebilirlik alanında isim bazında firma bulunamadı.",
    kisiler: "Kişiler",
    kisi: "Kişi:",
    surdurulebilirlikSatir: "Sürdürülebilirlik:",
    alanBaglantisi: (alan: string) => `${alan} alanındaki tüm kurumlar`,
    ikincilAlan: "İkincil alan",
  },

  iliskiler: {
    yatirimlar: "Yatırımlar",
    isbirlikleri: "İş birlikleri",
    takvim: "Etkinlikler ve çağrılar",
    arastirmacilar: "Araştırmacılar",
  },

  kurumSayfasi: { dizinKaydi: "Dizindeki kaydı", haritadaGor: "Haritada gör" },

  sayilar: {
    kurumHaritada: "kurum haritada",
    akademisyen: (universite: number) => `akademisyen · ${universite} üniversite`,
  },

  harita: {
    tumu: "Türkiye",
    merkezTumu: "TÜRKİYE",
    ankara: "Ankara",
    istanbul: "İstanbul",
    izmir: "İzmir",
    turkiye: "Diğer şehirler",
    merkezAnkara: "ANKARA",
    merkezIstanbul: "İSTANBUL",
    merkezIzmir: "İZMİR",
    merkezTurkiye: "DİĞER İLLER",
    istanbulBaslik: "İstanbul Sürdürülebilirlik Ekosistemi Haritası",
    istanbulAciklama: "İstanbul'da sürdürülebilirlik ve yeşil dönüşüm alanında çalışan kurumlar, araştırma merkezleri ve ekosistem aktörleri.",
    izmirBaslik: "İzmir Sürdürülebilirlik Ekosistemi Haritası",
    izmirAciklama: "İzmir'de sürdürülebilirlik ve yeşil dönüşüm alanında çalışan teknoparklar, TEKMER'ler, üniversiteler, kamu kurumları ve ekosistem aktörleri.",
    turkiyeBaslik: "Diğer Şehirler Sürdürülebilirlik Ekosistemi Haritası",
    turkiyeAciklama: "Ankara, İstanbul ve İzmir dışındaki illerde teknoloji geliştirme bölgeleri (teknoparklar), TEKMER'ler ve ekosistem aktörleri.",
    tumuBaslik: "Türkiye Sürdürülebilirlik Ekosistemi Haritası",
    tumuAciklama: "Ankara, İstanbul, İzmir ve diğer şehirlerdeki bütün kurumlar, akademisyenler, etkinlikler ve yatırımlar tek haritada.",
    bolgeSecici: "Şehir kapsamı",
    ara: "Haritada ara",
    araOrnek: "Haritada ara: hidrojen, ODTÜ, atık…",
    svg: (sehir: string) => `Kategori dilimlerine ayrılmış ${sehir} ekosistem haritası`,
    lejant: "Harita dilimleri",
  },

  durum: {
    etkinlik: { yaklasiyor: "Yaklaşıyor", acik: "Sürüyor", kapandi: "Gerçekleşti" },
    destek: { yaklasiyor: "Açılacak", acik: "Başvuruya açık", kapandi: "Kapandı" },
    yillik: "Yıllık · gelecek dönem",
  },
};

export type Metinler = typeof tr;
