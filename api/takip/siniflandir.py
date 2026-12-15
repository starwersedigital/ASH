"""
Yeni firmanın (Excel satırı ya da elle girilen) otomatik sınıflandırılması: kategori, alanlar, il, seviye ve
tek cümlelik özet. Kurallar anahtar kelimeye dayanır; emin olunamayan ya da eksik bilgiler `sorular` listesinde
döner, önyüz (takip sayfası) yalnızca bunları ekibe sorar.

Kimlikler sitenin src/content/kategoriler.yaml ve alanlar.yaml anahtarlarıyla aynıdır.
Saf Python: Django'ya bağlı değil, tek başına test edilebilir.
"""

import re

KATEGORILER = ("girisim", "kobi", "sirket", "teknopark", "tekmer", "arastirma", "kamu", "platform", "topluluk", "yatirim", "destek")
ALANLAR = (
    "yenilenebilir-enerji", "enerji-depolama", "hidrojen", "enerji-verimliligi", "e-mobilite", "atik-dongusel",
    "karbon-iklim", "tarim-gida", "su-cevre", "biyoteknoloji-malzeme", "savunma-havacilik", "saglik", "egitim",
    "bilisim", "sanayi", "finans", "genel",
)

# Anahtar kelimeler (küçük harf, Türkçe karakterler korunur; kelimenin başıyla eşleşir)
ALAN_KELIMELERI = {
    "yenilenebilir-enerji": ["güneş", "gunes", "ges", "rüzgar", "rüzgâr", "res ", "jeotermal", "yenilenebilir", "solar", "fotovoltaik", "pv ", "biyogaz", "biyokütle", "hes "],
    "enerji-depolama": ["batarya", "depolama", "akü", "pil ", "lityum", "storage", "battery"],
    "hidrojen": ["hidrojen", "hydrogen", "yakıt hücresi", "elektrolizör"],
    "enerji-verimliligi": ["verimlilik", "verimliliği", "enerji yönetimi", "ısı pompası", "led", "yalıtım", "efficiency", "akıllı bina", "skada", "scada"],
    "e-mobilite": ["elektrikli araç", "şarj", "e-mobilite", "mobilite", "scooter", "ev şarj", "charging", "electric vehicle"],
    "atik-dongusel": ["atık", "geri dönüşüm", "geri kazanım", "döngüsel", "recycl", "circular", "kompost", "upcycl", "plastik", "ambalaj"],
    "karbon-iklim": ["karbon", "emisyon", "iklim", "sera gazı", "net sıfır", "net zero", "carbon", "climate", "esg", "sürdürülebilirlik raporu", "ayak izi"],
    "tarim-gida": ["tarım", "tarim", "gıda", "gida", "agri", "agro", "sera ", "hayvancılık", "çiftçi", "toprak", "food", "dikey tarım", "su ürünleri"],
    "su-cevre": ["su arıtma", "arıtma", "atıksu", "atık su", "su ", "çevre", "hava kalitesi", "water", "orman", "biyoçeşitlilik"],
    "biyoteknoloji-malzeme": ["biyotek", "biyo", "malzeme", "nano", "kompozit", "polimer", "kimya", "biomaterial", "material"],
    "savunma-havacilik": ["savunma", "havacılık", "uzay", "uydu", "defense", "aerospace", "drone", "iha"],
    "saglik": ["sağlık", "medikal", "tıbbi", "health", "medical", "ilaç"],
    "egitim": ["eğitim", "akademi", "danışmanlık", "education", "training", "kurs"],
    "bilisim": ["yazılım", "yapay zeka", "yapay zekâ", "iot", "platform", "veri", "dijital", "software", "saas", "uygulama", " ai ", "bulut", "blokzincir", "blockchain"],
    "sanayi": ["üretim", "imalat", "sanayi", "makine", "fabrika", "endüstri", "otomasyon", "döküm", "çelik", "tekstil", "manufactur"],
    "finans": ["finans", "yatırım", "fon", "kredi", "sigorta", "fintech", "finance", "bank"],
}

KATEGORI_KELIMELERI = {
    "teknopark": ["teknopark", "teknokent", "teknoloji geliştirme bölgesi", "tgb"],
    "tekmer": ["tekmer", "kuluçka merkezi", "incubat"],
    "arastirma": ["araştırma merkezi", "enstitü", "laboratuvar", "research center", "ar-ge merkezi", "uygulama ve araştırma"],
    "kamu": ["bakanlığı", "belediye", "müdürlüğü", "ajansı", "kalkınma ajansı", "valiliği", "başkanlığı", "kurumu", "odası", "borsası", "osb"],
    "platform": ["platform", "hızlandırıcı", "accelerator", "ağı", "network", "ekosistem"],
    "topluluk": ["derneği", "dernek", "vakfı", "vakıf", "topluluk", "kulübü", "community", "inisiyatif"],
    "yatirim": ["girişim sermayesi", "venture", "capital", "melek yatırım", "gsyf", "fon ", "portföy"],
    "girisim": ["girişim", "startup", "start-up", "tohum yatırım", "kuluçka", "prototip", "mvp", "bigg", "ön kuluçka", "erken aşama"],
    "sirket": ["holding", "a.ş. grubu", "grubu", "halka açık", "borsada işlem", "çok uluslu", "multinational"],
    "kobi": ["ltd", "limited", "san. ve tic", "sanayi ve ticaret", "tic. ltd", "kobi"],
}

ILLER = (
    "Adana Adıyaman Afyonkarahisar Ağrı Amasya Ankara Antalya Artvin Aydın Balıkesir Bilecik Bingöl Bitlis Bolu Burdur Bursa "
    "Çanakkale Çankırı Çorum Denizli Diyarbakır Edirne Elazığ Erzincan Erzurum Eskişehir Gaziantep Giresun Gümüşhane Hakkari "
    "Hatay Isparta Mersin İstanbul İzmir Kars Kastamonu Kayseri Kırklareli Kırşehir Kocaeli Konya Kütahya Malatya Manisa "
    "Kahramanmaraş Mardin Muğla Muş Nevşehir Niğde Ordu Rize Sakarya Samsun Siirt Sinop Sivas Tekirdağ Tokat Trabzon Tunceli "
    "Şanlıurfa Uşak Van Yozgat Zonguldak Aksaray Bayburt Karaman Kırıkkale Batman Şırnak Bartın Ardahan Iğdır Yalova Karabük "
    "Kilis Osmaniye Düzce"
).split()
# İlçe ya da semt adından ile (sık geçenler)
ILCELER = {
    "çankaya": "Ankara", "yenimahalle": "Ankara", "ostim": "Ankara", "ivedik": "Ankara", "gölbaşı": "Ankara", "etimesgut": "Ankara",
    "sincan": "Ankara", "keçiören": "Ankara", "odtü": "Ankara", "bilkent": "Ankara", "beytepe": "Ankara", "sarıyer": "İstanbul",
    "maslak": "İstanbul", "kadıköy": "İstanbul", "beşiktaş": "İstanbul", "şişli": "İstanbul", "ataşehir": "İstanbul",
    "esenler": "İstanbul", "pendik": "İstanbul", "tuzla": "İstanbul", "ümraniye": "İstanbul", "kartal": "İstanbul",
    "bornova": "İzmir", "urla": "İzmir", "konak": "İzmir", "karşıyaka": "İzmir", "çiğli": "İzmir", "gebze": "Kocaeli",
    "nilüfer": "Bursa", "tepebaşı": "Eskişehir", "odunpazarı": "Eskişehir", "selçuklu": "Konya", "melikgazi": "Kayseri",
    "turkey": None, "türkiye": None,
}

EPOSTA = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
TELEFON = re.compile(r"(\+?90[\s-]?)?\(?0?\d{3}\)?[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}")


def _kucuk(s: str) -> str:
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def _metin(f: dict) -> str:
    return " " + _kucuk(" ".join(str(f.get(a) or "") for a in ("ad", "faaliyet", "cozum_alani", "ek_bilgi", "web"))) + " "


def _puanla(metin: str, sozluk: dict) -> list[tuple[str, int]]:
    puanlar = []
    for anahtar, kelimeler in sozluk.items():
        n = sum(metin.count(k) for k in kelimeler)
        if n:
            puanlar.append((anahtar, n))
    return sorted(puanlar, key=lambda x: -x[1])


def il_bul(*parcalar: str) -> str | None:
    metin = _kucuk(" ".join(p or "" for p in parcalar))
    for il in ILLER:
        if re.search(rf"(^|[^\w]){re.escape(_kucuk(il))}([^\w]|$)", metin):
            return il
    for ilce, il in ILCELER.items():
        if il and re.search(rf"(^|[^\w]){re.escape(ilce)}([^\w]|$)", metin):
            return il
    return None


def tek_cumle(*metinler: str, sinir: int = 220) -> str:
    """İlk dolu metnin ilk cümlesi; uzunsa kelime sınırında kısaltılır."""
    metin = next((re.sub(r"\s+", " ", m).strip() for m in metinler if m and m.strip()), "")
    if not metin:
        return ""
    ilk = re.split(r"(?<=[.!?])\s+", metin)[0]
    if len(ilk) > sinir:
        ilk = ilk[:sinir].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    if ilk and ilk[-1] not in ".!?…":
        ilk += "."
    return ilk[0].upper() + ilk[1:]


def seviye_tahmini(kategori: str, metin: str) -> int | None:
    """Girişimde aşama, KOBİ/şirkette büyüklük; metinde ipucu yoksa None (sorulur)."""
    if kategori == "girisim":
        if re.search(r"a serisi|series a|seri a|b serisi|series b|ihracat|uluslararası müşteri|\d{2,}\s*(ülke|country)", metin):
            return 3
        if re.search(r"tohum|seed|melek|müşteri|satış|pazarda", metin):
            return 2
        if re.search(r"prototip|mvp|bigg|kuluçka|fikir|pilot|ön kuluçka|1512", metin):
            return 1
        return None
    calisan = re.search(r"(\d[\d.]*)\s*\+?\s*(çalışan|personel|employee)", metin)
    if calisan:
        n = int(calisan.group(1).replace(".", ""))
        if kategori == "kobi":
            return 1 if n < 10 else 2 if n < 50 else 3
        if kategori == "sirket":
            return 1 if n < 1000 else 2 if n < 10000 else 3
    if kategori == "sirket" and re.search(r"holding|grubu|çok uluslu|multinational", metin):
        return 3
    return None


def siniflandir(f: dict) -> dict:
    """
    f: ad, faaliyet, cozum_alani, ek_bilgi, web, sehir, eposta, telefon (hepsi isteğe bağlı, ad dışında).
    Dönen: öneriler + `sorular` (önyüzün sorması gereken alanlar) + `guven` (alan başına 0–1).
    """
    metin = _metin(f)
    sorular: list[str] = []
    guven: dict[str, float] = {}

    k = _puanla(metin, KATEGORI_KELIMELERI)
    if k:
        kategori = k[0][0]
        guven["kategori"] = 0.9 if len(k) == 1 or k[0][1] > k[1][1] else 0.5
    else:
        kategori, guven["kategori"] = "kobi", 0.3  # firmaların çoğu KOBİ; yine de sorulur
    if guven["kategori"] < 0.8:
        sorular.append("kategori")

    a = _puanla(metin, ALAN_KELIMELERI)
    alanlar = [x for x, n in a[:3] if n * 2 >= a[0][1]] or ["genel"]
    guven["alanlar"] = 0.9 if a and a[0][1] >= 2 else 0.6 if a else 0.2
    if guven["alanlar"] < 0.8:
        sorular.append("alanlar")

    il = il_bul(f.get("sehir") or "", f.get("ek_bilgi") or "", f.get("faaliyet") or "")
    guven["sehir"] = 1.0 if il and f.get("sehir") else 0.6 if il else 0.0
    if not il:
        sorular.append("sehir")

    seviye = seviye_tahmini(kategori, metin) if kategori in ("girisim", "kobi", "sirket") else None
    if kategori in ("girisim", "kobi", "sirket") and seviye is None:
        sorular.append("seviye")

    ozet = tek_cumle(f.get("faaliyet") or "", f.get("cozum_alani") or "", f.get("ek_bilgi") or "")
    if not ozet or len(ozet) < 25:
        sorular.append("ozet")

    eposta = f.get("eposta") or ""
    if not eposta:
        m = EPOSTA.search(metin)
        eposta = m.group(0) if m else ""
    if not eposta:
        sorular.append("eposta")
    telefon = f.get("telefon") or ""
    if not telefon:
        m = TELEFON.search(" ".join(str(f.get(x) or "") for x in ("ek_bilgi", "faaliyet")))
        telefon = m.group(0).strip() if m else ""
    if not telefon:
        sorular.append("telefon")

    return {
        "kategori": kategori,
        "alanlar": alanlar,
        "sehir": il or "",
        "seviye": seviye,
        "ozet": ozet,
        "eposta": eposta,
        "telefon": telefon,
        "guven": guven,
        "sorular": sorular,
    }
