# Sürdürülebilirlik Ekosistemi Haritası

**NetZero TEKMER** için hazırlanan; Türkiye'de (Ankara, İstanbul, İzmir ve diğer şehirler) ve dünyada iklim,
enerji ve sürdürülebilirlik alanında çalışan kurumları, girişimleri, akademisyenleri, etkinlikleri, destekleri
ve yatırımları tek yerde gösteren harita ve rehber.

**Yayında:** https://harita.netzerotekmer.com.tr · **Kod yedeği:** [starwersedigital/ASH](https://github.com/starwersedigital/ASH)

---

## İçindekiler

1. [Neler var](#neler-var)
2. [Mimari](#mimari)
3. [Hızlı başlangıç](#hızlı-başlangıç)
4. [İçerik ekleme](#içerik-ekleme)
5. [Ekip takibi (giriş, firmalar, Excel)](#ekip-takibi)
6. [Yayına alma](#yayına-alma)
7. [Veriyi incelemek](#veriyi-incelemek)
8. [Klasör yapısı](#klasör-yapısı)
9. [Diğer belgeler](#diğer-belgeler)

---

## Neler var

| Bölüm | Adres | İçerik |
|---|---|---|
| Harita | `/` (Ankara), `/istanbul/`, `/izmir/`, `/diger-sehirler/`, `/turkiye/` | Kategorilere dilimlenmiş radyal ekosistem haritası. **Türkiye** bütün şehirleri birlikte gösterir. |
| Kurumlar | `/kurumlar/` ve kategori sayfaları | Teknoparklar (resmî listedeki 115 TGB'nin tamamı), TEKMER'ler, girişimler, şirketler, KOBİ'ler, araştırma merkezleri, kamu, platformlar, topluluklar |
| Akademisyenler | `/akademisyenler/` | Üniversitelere göre araştırmacı rehberi |
| Yatırımlar | `/yatirimlar/` | Fon, hibe ve yatırım turları |
| Takvim | `/takvim/` | Aylık takvim görünümü ve liste: etkinlikler ve destek çağrıları, durumu tarihten hesaplanır |
| İş birlikleri | `/isbirlikleri/` | Kurumlar ve üniversiteler arası iş birlikleri |
| Yurt dışı | `/yurt-disi/` | Kıtalara (Avrupa, Asya, Kuzey/Güney Amerika, Afrika, Avustralya) göre önemli kişiler, kuruluşlar ve girişimler; her kayıtta ülke |
| Düzenlemeler | `/duzenlemeler/` | Türkiye mevzuatı (4691, 5746, İklim Kanunu, TR ETS…), AB düzenlemeleri (İklim Yasası, SKDM, CSRD…), uluslararası anlaşmalar, diğer ülkeler; hedefler ve durum |
| İklim ve su kartı | ana sayfa | NASA GISTEMP, NOAA Mauna Loa ve Dünya Bankası verisi; `/api/iklim/` üzerinden 6 saatte bir güncellenir |
| NetZero TEKMER | `/netzero/` | NetZero TEKMER tanıtımı |
| Ekip girişi | `/takip/` | Yalnızca ekip: firma takibi, notlar, Excel yükleme (bkz. [Ekip takibi](#ekip-takibi)) |

Bütün listelerde arama, şehir süzgeci (**Türkiye** = hepsi · Ankara · İstanbul · İzmir · Diğer şehirler) ve
kategori/tür çipleri vardır. Site Türkçe (kök) ve İngilizce (`/en/`) olarak iki dilde üretilir.

---

## Mimari

```
   Tarayıcı ──► nginx (harita.netzerotekmer.com.tr, Altun VDS)
                 ├── /        → statik site (Astro çıktısı, /var/www/harita)
                 └── /api/    → Django API (Docker, 127.0.0.1:8010) ──► PostgreSQL (Docker)
```

- **Site (Astro, `src/`)**: herkese açık bütün içerik derleme sırasında statik HTML'e çevrilir. İçerik
  dosyalarda (Markdown/YAML) durur; veritabanı gerekmez.
- **API (Django, `api/`)**: yalnızca ekip araçları: e-postayla giriş, firma takibi, notlar, Excel yükleme ve
  yönetim paneli (`/api/admin/`). HTML sayfa üretmez (yönetim paneli hariç).
- Kurallar ve katmanlar: [GELISTIRME.md](GELISTIRME.md).

---

## Hızlı başlangıç

**Gerekenler:** Node 22.12+, Python 3.12+ (yalnızca ekip araçları için).

```sh
# Site
npm install
npm run dev        # http://localhost:4321
npm run build      # tip kontrolü + dist/ + veri-cikti/ (veri raporu)
npm run preview    # dist/'i yerelde sun

# Ekip araçları (isteğe bağlı; dev sunucusu /api'yi buraya yönlendirir)
cd api
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py ekip_ekle siz@ornek.com --yonetici
.venv/bin/python manage.py runserver 8000     # giriş bağlantısı konsola yazılır
.venv/bin/python manage.py test takip         # testler
```

Xcode kullananlar için: `Ankara Haritasini Xcode'da Ac.command` paketleri kurar ve `AnkaraHarita.xcworkspace`'i açar
(derleme `scripts/xcode.sh` üzerinden).

---

## İçerik ekleme

Her kayıt ayrı bir dosyadır; yeni kayıt için kod değiştirmek gerekmez. Alanlar ve kurallar
`src/content.config.ts`'te tanımlıdır; hatalı ya da eksik alan derleme sırasında dosya adıyla bildirilir.
**En kolay yol, aynı klasördeki benzer bir dosyayı kopyalayıp düzenlemektir.**

| Ne eklenecek | Nereye | Biçim |
|---|---|---|
| Teknopark, TEKMER, girişim, şirket, KOBİ, araştırma merkezi, kamu, platform, topluluk, uygulama | `src/content/aktorler/<kategori>/<ad>.md` | frontmatter + açıklama |
| Akademisyen | `src/content/akademisyenler/<universite>/<ad-soyad>.md` | frontmatter + çalışma alanları |
| Yurt dışı kişi / kuruluş / girişim | `src/content/yurtdisi/<kita>/<ad>.md` | frontmatter (`tur`, `kita`, `ulke`, `sehir`, `rol`) + açıklama |
| Düzenleme / yasa | `src/content/duzenlemeler/<kapsam>/<ad>.md` | frontmatter (`kapsam`, `tur`, `yil`, `numara`, `durum`, `hedefler`, `kaynak`) + özet |
| Etkinlik ya da destek çağrısı | `src/content/takvim/<ad>.yaml` | YAML |
| Yatırım | `src/content/yatirimlar/<ad>.yaml` | YAML |
| İş birliği | `src/content/isbirlikleri/<taraf-a>-<taraf-b>.yaml` | YAML |
| Yeni kategori | `src/content/kategoriler.yaml` + `src/styles/tokens.css`'e `--c-<anahtar>` rengi | YAML |
| Yeni üniversite | `src/content/universiteler.yaml` | YAML |
| Yeni faaliyet alanı | `src/content/alanlar.yaml` | YAML |
| Sayfa metinleri | `src/content/sayfalar/<sayfa>.md` | frontmatter + Markdown |
| Ana sayfadaki sayı şeridi | `src/content/one-cikan-sayilar.yaml` | YAML |
| İngilizce çeviriler | `src/content/en/<tür>.yaml` (anahtar = kaydın dosya adı), `en/sozluk.yaml`, `en/sayfalar/` | YAML / Markdown |
| Arayüz metinleri (menü, düğmeler…) | `src/i18n/tr.ts`, `src/i18n/en.ts` | TypeScript |

### Şehir kapsamı

Kayıtların `kapsamlar` alanı `ankara`, `istanbul`, `izmir`, `turkiye` değerlerini alır. `turkiye` bu üç şehir
**dışındaki** illerdir ve arayüzde "Diğer şehirler" olarak görünür. Bir kayıt birden fazla şehirde olabilir;
alan yazılmazsa Ankara kabul edilir. Liste: `src/lib/bolgeler.ts`.

### Örnek kurum kaydı

```yaml
---
ad: Werer Energy
kategori: girisim
konum: Çukurambar, Ankara
kapsamlar: [ankara]
alanlar: [enerji-depolama, e-mobilite]   # 1–3 alan; İLKİ birincil alandır (sayım, filtre, harita dilimi)
etiketler: [LFP batarya, enerji depolama] # serbest ayrıntı; filtre olmaz
kaynak: https://...                       # bilginin kaynağı
---

Kısa açıklama metni.
```

### Kayıtları birbirine bağlamak

Yatırım, takvim ve akademisyen kayıtlarına `aktorler: [kurum-dosya-adi]` yazılırsa kayıt o kurumun sayfasında
görünür. İş birliklerinde taraf `aktor:`, `universite:` ya da `ad:` ile yazılır. Yanlış yazılan kimlik derlemeyi
durdurur ve hangi dosyada olduğunu söyler.

### Kurallar

- **Dosya adı kaydın kalıcı kimliğidir** (adres bundan oluşur): küçük harf, Türkçe karaktersiz, tireli
  (`netzero-tekmer.md`). Yayına çıktıktan sonra değiştirmeyin.
- Her bilgi için mümkünse `kaynak` bağlantısı verin.
- Özel isimler (kurum, kişi, program) İngilizce metinde de çevrilmez.
- Markdown'da `~` üstü çizili yazı başlatabilir; "yaklaşık" için `\~` yazın.

---

## Ekip takibi

Menünün sağ üstündeki **Ekip girişi** (`/takip/`):

- **Giriş:** ekip e-postası yazılır, gelen bağlantıyla girilir (parola yok). Ekibe yalnızca eklenen
  adresler girebilir.
- **Firmalar:** iletişim Excel'indeki firmalar (Sanayi, COP31, TrueZero listeleri) durum, sorumlu,
  sonraki adım, etiket ve notlarla takip edilir. Liste sayfalarında giriş yapan ekip üyesi kurumların
  takip durumunu da görür.
- **Excel yükle:** önce önizleme gösterilir, onaylanınca kaydedilir. Yeniden yüklemek güvenlidir: yeni
  firmalar eklenir, var olanların yalnızca bilgileri güncellenir; ekibin girdiği durum ve notlar değişmez.
- **Düzenleme / silme:** firmaya tıklayınca açılan pencereden.

Sunucuda ekip yönetimi:

```sh
ssh root@harita-sunucu
cd /opt/harita/deploy
docker compose exec api python manage.py ekip_ekle ad.soyad@ornek.com --ad "Ad Soyad"   # --yonetici, --cikar, --davet (hoş geldiniz e-postası)
docker compose exec api python manage.py giris_baglantisi ad.soyad@ornek.com              # elle iletilecek giriş bağlantısı
docker compose exec api python manage.py eposta_dene siz@ornek.com                        # e-posta şablonlarını dener
docker compose exec api python manage.py changepassword ad.soyad@ornek.com              # yönetim paneli parolası
```

Yönetim paneli: https://harita.netzerotekmer.com.tr/api/admin/ (parolayla, yalnızca yöneticiler).

---

## Yayına alma

```sh
npm run yayinla                  # site + API (API konteyneri yeniden derlenir, migration'lar uygulanır)
npm run yayinla -- --sadece-site # yalnızca içerik/arayüz değiştiyse
```

Proje kökündeki `.env`'de `HARITA_SUNUCU=root@harita-sunucu` olmalı (SSH anahtarı: `~/.ssh/harita_altun`).
Sunucu, Docker, SSL, yedek ve gizli ayarlar (`/opt/harita/deploy/.env`): [GELISTIRME.md §8](GELISTIRME.md).
Veritabanı her gece 03:30'da `/opt/harita/yedekler/`'e yedeklenir (30 gün saklanır).

Her değişiklik GitHub'a da gönderilir (`main`); GitHub yalnızca kod yedeğidir, site Altun VDS'te çalışır.

---

## Veriyi incelemek

`npm run build` her seferinde `veri-cikti/` klasörüne üç dosya üretir ve konsola sorun özetini yazar:

| Dosya | Ne için |
|---|---|
| `veri-cikti/veri.xlsx` | İnsan incelemesi: kurumlar, ilişkiler, sözlükler ve **Sorunlar** sayfası |
| `veri-cikti/veri.md` | Bütün veri tek okunaklı dosyada (bir yapay zekâya "incele" diye verilebilir) |
| `veri-cikti/veri.json` | Normalize tablolar (araçlar ve veritabanı aktarımı için) |

Bunlar salt okunur kopyalardır; düzeltme kaynak dosyada yapılır. İç çıktılar yayınlanmaz. Sitede herkese açık
Excel, Kurumlar sayfasındaki "Excel olarak indir" düğmesidir (`/indir/`).

---

## Klasör yapısı

```
src/
  content/            Bütün içerik (aktorler/, akademisyenler/, yurtdisi/, duzenlemeler/, takvim/, yatirimlar/,
                      isbirlikleri/, sayfalar/, en/ çeviriler, *.yaml sözlükler)
  content.config.ts   İçerik şemaları
  pages/[...dil]/     Sayfalar (her biri Türkçe ve /en/ olarak üretilir); takip.astro ekip ekranı
  components/         Ortak bileşenler; satirlar/ liste satırları, detay/ ayrıntılar, harita/ harita,
                      iliskiler/ kurum sayfasındaki ilgili kayıtlar, bloklar/ sayfa blokları
  lib/                Saf fonksiyonlar: content.ts (içerik erişimi), bolgeler.ts (şehir/kıta),
                      takvim.ts, harita-yerlesim.ts, veri-*.ts (Excel/JSON/MD çıktıları)
  scripts/            Tarayıcıda çalışan kod (süzme, harita, takvim, ekip paneli, api.ts)
  i18n/               Arayüz metinleri (tr.ts, en.ts)
  styles/             tokens.css (renkler, tema), base.css
public/               Doğrudan kopyalanan dosyalar (NetZero TEKMER logosu)
api/                  Django API: harita_api/ (ayarlar), takip/ (modeller, servisler, Excel, testler),
                      templates/admin/ (yönetim paneli görünümü)
deploy/               docker-compose.yml, nginx ayarı, yedek betiği, .env.example
scripts/              yayinla.sh (gönderim), veri-cikti.mjs (build son adımı), xcode.sh
plans/                İş paketleri (WP) ve kararlar
```

---

## Diğer belgeler

- [GELISTIRME.md](GELISTIRME.md): kod kuralları (katmanlar, SOLID, Django'ya hazırlık), sunucu kurulumu, ekip araçları
- [plans/](plans/): iş paketleri; bitenler kararlarıyla birlikte orada kalır
- Eski tek dosyalık HTML sürümü `df9265a` commit'inde (`legacy/`)
