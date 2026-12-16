# Veri Yol Haritası

Haritadaki kayıtları nasıl çoğaltacağımızı ve güncel tutacağımızı anlatır. Her aşamanın hedefi, kaynağı ve kalite kuralı yazılıdır.
Bir aşama bitince "Durum" tablosu güncellenir.

---

## 1. Bugünkü durum (2026-12-16)

| Bölge | Kayıt | Güçlü yanı | Eksik |
|---|---|---|---|
| Türkiye | 891 | girişim (313), KOBİ (140), teknopark (115), kamu (108) | şirket (42), araştırma (34); yönetici bilgisi yalnızca 12 kurumda |
| Avrupa | 322 (155 → 322) | girişim (100), teknopark (59), şirket (54), KOBİ (38), kamu (16) | Çekya, Macaristan, Slovakya, Bulgaristan, Kıbrıs, Malta hâlâ boş; Hollanda ve Estonya'da KOBİ yok |
| Kuzey Amerika | 95 | girişim (64) | teknopark (0), KOBİ (0) |
| Asya | 117 | girişim (50), şirket (25) | teknopark (1), KOBİ (0) |
| Afrika, Güney Amerika, Avustralya | 161 | girişim | kurumsal katman (teknopark, şirket) zayıf |
| Akademisyen | 143 | Ankara, İstanbul ve İzmir üniversiteleri | Anadolu üniversiteleri, yurt dışındaki Türk akademisyenler |

İletişim bilgisi (yalnızca ekip görür): kurumların %85'i, akademisyenlerin %98'i ve yurt dışı kayıtların %73'ü e-postalı.

---

## 2. Aşamalar

### Aşama 1: Avrupa'nın kurumsal katmanı (2026-12-16'da yapıldı: +167 kayıt)

Hedef: Avrupa'yı Türkiye'deki ayrıma yaklaştırmak. Bu, ortaklık ve ihracat görüşmelerinde ekibin en çok ihtiyaç duyduğu katman.

| Kategori | Hedef | Seçim ölçütü |
|---|---|---|
| Teknopark / bilim parkı | +60 | Enerji, iklim ya da temiz teknoloji odağı olan veya bu alanda kayda değer firma barındıran parklar. Ülkelere yayılmış olmalı; Güney ve Doğu Avrupa dahil. |
| Girişim | +40 | Son 3 yılda yatırım almış ya da ödül kazanmış iklim teknolojisi girişimleri. Haritada zaten olanlar eklenmez. |
| KOBİ | +35 | 10–249 çalışanlı, ürünü pazarda olan temiz teknoloji üreticileri ve mühendislik firmaları. |
| Şirket | +30 | Enerji dönüşümünde belirleyici büyük şirketler: kamu hizmeti, rüzgâr, güneş, batarya, hidrojen, çimento/çelik dönüşümü. |

Her kaydın özetinde **yönetim** de yazılır: CEO ya da genel müdür, kurucular, teknoparklarda direktör. Bilgi kurumun kendi "ekip/yönetim" sayfasından alınır ve bu sayfa `kaynak` alanına yazılır.

### Aşama 2: Kuzey Amerika ve Asya'nın kurumsal katmanı

- ABD ve Kanada'daki temiz teknoloji kuluçka merkezleri ve araştırma parkları: Greentown Labs, NREL çevresi, MaRS ve benzerleri.
- Japonya, Kore, Singapur, Hindistan ve Çin'deki bilim parkları ve büyük enerji şirketleri.
- Hedef: bölge başına +40 kayıt; bunların yarısı teknopark, şirket ve KOBİ olmalı.

### Aşama 3: Türkiye'yi derinleştirme

- **Yönetici bilgisi:** Teknoparklar ve TEKMER'lerde yönetim beklendiği halde çoğunda yok (`yonetimBekleniyor`). Önce bu 172 kurumun genel müdür ve direktör bilgisi toplanacak.
- **Şirketler:** Enerji, çimento, çelik, otomotiv ve kimya sektörlerindeki ilk 100 sanayi kuruluşundan karbon azaltımında öne çıkanlar (İSO 500 ve sürdürülebilirlik raporları).
- **KOBİ'ler:** Organize sanayi bölgeleri ve teknoparklardaki firma listelerinden temiz teknoloji üreticileri.
- **Akademisyenler:** Anadolu üniversitelerindeki enerji, iklim ve çevre bölümleri; yurt dışındaki Türk akademisyenler.

### Aşama 4: İlişkiler

Kayıt sayısı kadar kayıtlar arasındaki bağlar da değerli: hangi girişim hangi teknoparkta, kim kime yatırım yaptı, hangi şirket hangi üniversiteyle çalışıyor.

- Yurt dışı teknoparklarda bulunan firmalar, teknopark kaydına bağlanacak.
- Türk firmalarının Avrupa'daki ortak, müşteri ve yatırımcıları (haberlerden ve basın bültenlerinden).

---

## 3. Kaynaklar

| Ne için | Kaynak |
|---|---|
| Bilim parkları | IASP üye listesi, ülkelerin bilim parkı birlikleri (BVIZ Almanya, UKSPA İngiltere, APTE İspanya, Swedish Incubators & Science Parks, Retis Fransa, APIT İtalya) |
| Girişimler | Cleantech Group Global Cleantech 100, EIT InnoEnergy portföyü, Breakthrough Energy Fellows, Sifted ve EU-Startups haberleri |
| KOBİ'ler | Fraunhofer, TNO ve VTT ortak listeleri; ulusal temiz teknoloji kümeleri |
| Şirketler | Yıllık ve sürdürülebilirlik raporları, Science Based Targets (SBTi) listesi |
| Yönetim | Kurumun kendi "Team / Leadership / Management" sayfası; yoksa resmi basın bülteni |
| Türkiye | sanayi.gov.tr TGB listesi, KOSGEB TEKMER listesi, teknopark firma rehberleri, TTGV ve TÜBİTAK portföyleri |

---

## 4. Kalite kuralları

1. **Kaynaksız kayıt yok.** Her kayıtta `web`, ayrıca yönetim ve özet bilgisi için `kaynak` bulunur. Çarpıcı bilginin kendi kaynağı `carpiciKaynak` alanına yazılır.
2. **Uydurma yok.** Bulunamayan bilgi yazılmaz. Yönetici adı yalnızca resmi sayfada görüldüyse yazılır.
3. **Tekrar yok.** Eklemeden önce ad ve alan adı mevcut kayıtlarda aranır.
4. **Tarih.** Yönetim zamanla değişir; özette "2025 itibarıyla" gibi bir zaman ifadesi bulunur.
5. **Kimlik sabit.** Dosya adı kaydın kimliğidir; yayımlandıktan sonra değiştirilmez. Değişirse yayın betiğindeki `sahipsiz_kayitlar` denetimi uyarır.
6. **Biçim.** Özet Türkçe 2–4 cümledir: kurum ne yapar, iklim ve sürdürülebilirlikle ilgisi ne, kimler yönetiyor.

---

## 5. Düzenli bakım

| Ne | Ne sıklıkla | Nasıl |
|---|---|---|
| Ölü bağlantılar | Ayda bir | `npm run baglanti-denetimi` → `baglanti-raporu.md` |
| Uydurma bilgi denetimi | Her büyük veri eklemesinden sonra | `npm run kaynak-dogrulama` → `kaynak-raporu.md`: öne çıkan isim ve çarpıcı sayılar kendi kaynak sayfasında aranır; bulunamayanlar elle ya da tarayıcıyla kontrol edilir |
| Kopan ekip verisi | Her yayında (kendiliğinden) | `sahipsiz_kayitlar` |
| İletişim bilgisi | Yeni kayıt eklendikten sonra | Eksik kayıtlar için arama, ardından `manage.py iletisim_yukle` |
| Yönetim bilgisi | Altı ayda bir | Teknopark ve şirketlerin yönetim sayfaları yeniden kontrol edilir |

---

## 6. Durum

| Aşama | Durum | Tarih |
|---|---|---|
| İletişim bilgisi toplama (2 tur) | Tamam | 2026-12-16 |
| Bağlantı denetimi ve düzeltmeler | Tamam | 2026-12-16 |
| Aşama 1: Avrupa kurumsal katmanı (+58 teknopark, +6 kuluçka, +40 girişim, +34 KOBİ, +29 şirket; özetlerde yönetim) | Tamam | 2026-12-16 |
| Aşama 1b: Avrupa'da eksik kalan ülkeler (Orta-Doğu Avrupa, Balkanlar) | Bekliyor | |
| Aşama 2: Kuzey Amerika ve Asya | Bekliyor | |
| Aşama 3: Türkiye derinleştirme | Bekliyor | |
| Aşama 4: İlişkiler | Bekliyor | |
