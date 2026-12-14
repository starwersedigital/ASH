# Geliştirme Kuralları

Bu dosya, siteye yeni bir şey eklerken uyulacak kuralları anlatır. İki amacı var:

1. **Django'ya geçiş kolay olsun.** Bugün yazılan kod, Django eklendiğinde çöpe gitmesin.
2. **Kod büyüdükçe dağılmasın.** Yeni bir özellik eklemek, var olan dosyaların çoğuna dokunmayı gerektirmesin (SOLID).

Kod yazan herkes (Claude Code dahil) bu kurallara uyar. Bir kurala uyulamıyorsa nedeni PR açıklamasına yazılır.

---

## 1. Hedef mimari

```
            ┌───────────────────────────────┐
            │  Astro (önyüz, statik HTML)   │  ← sayfalar, harita, listeler, detaylar
            │  dist/ → Altun Hosting        │
            └──────────────┬────────────────┘
                           │  tarayıcıdan fetch (JSON)
                           ▼
            ┌───────────────────────────────┐
            │  Django (arka uç, API)        │  ← giriş/çıkış, favoriler, mail, mail kayıtları
            │  aynı alan adında: /api/...   │     ileride: içerik yönetimi (admin)
            └───────────────────────────────┘
```

- **Astro önyüz olarak kalır.** Herkese açık içeriğin (harita, kurumlar, akademisyenler…) tamamını Astro üretir.
- **Django yalnızca API'dir.** Kullanıcıya özel ya da veri yazan her iş Django'ya gider. Django HTML sayfa üretmez.
- **Tek alan adı.** API aynı alan adının altında (`/api/`) çalışır. Böylece CORS sorunu çıkmaz ve oturum çerezi doğrudan çalışır.

Site Altun Hosting'de yayınlanır (`harita.netzerotekmer.com.tr`, bkz. 8. bölüm). GitHub deposu ([starwersedigital/ASH](https://github.com/starwersedigital/ASH)) yalnızca kodun kaydıdır; GitHub Pages önizlemesi kaldırıldı. Django geldiğinde aynı hostinge eklenir.

---

## 2. Katmanlar: ne nerede durur

Her katmanın tek bir işi vardır. Bir katman yalnızca kendinden aşağıdakine bağımlıdır.

| Katman | Yer | İşi | Bilmemesi gereken |
|---|---|---|---|
| İçerik | `src/content/` | Ham veri (Markdown/YAML) | Hiçbir kod |
| Şema | `src/content.config.ts` | Alanlar ve doğrulama | Sayfalar, bileşenler |
| **Veri erişimi** | `src/lib/content.ts` | Okuma, sıralama, gruplama, URL'ler | Verinin nasıl gösterileceği |
| Saf mantık | `src/lib/*.ts` | Hesaplama (arama, tarih, harita geometrisi) | Astro, DOM |
| Bağlantılar | `src/lib/yol.ts` | Site içi adresler | Sayfa içeriği |
| Arayüz metinleri | `src/i18n/` | Sabit metinler, iki dilde | Bileşenler, içerik |
| Bileşenler | `src/components/` | Gösterim (HTML + CSS) | Verinin nereden geldiği |
| Sayfalar | `src/pages/` | Bileşenleri ve veriyi birleştirmek | Koleksiyonlar (doğrudan) |
| Tarayıcı kodu | `src/scripts/` | Etkileşim (filtre, harita, takvim durumu) | Astro, içerik koleksiyonları |
| *(gelecek)* API istemcisi | `src/scripts/api.ts` | Django ile konuşmak | Sayfa yapısı |

**Altın kural:** Django geldiğinde yalnızca **`src/lib/content.ts`** (içerik nereden okunuyor) ve **`src/scripts/api.ts`** (kullanıcı işlemleri nereye gidiyor) değişmeli. Başka bir dosyanın değişmesi gerekiyorsa sınır bir yerde delinmiştir.

---

## 3. Django'ya hazırlık kuralları

### Yapılacaklar

1. **Veriye yalnızca `content.ts` üzerinden erişin.** Sayfa ve bileşenler `getCollection` / `getEntry` çağırmaz. Yeni bir veri ihtiyacı varsa `content.ts`'e `getXxx()` fonksiyonu eklenir.
2. **Site içi her bağlantı `yol()`'dan geçer.** `href="/kurumlar/"` yazılmaz, `href={yol("/kurumlar/", dil)}` yazılır. Kayıt adresleri için `aktorYolu`, `kategoriYolu`, `kayitYolu` kullanılır. Dil, bileşende `sayfaDili(Astro.url)` ile alınır; böylece İngilizce sayfadaki bağlantı `/en/` altında kalır.
3. **Kimlikler kalıcıdır.** Dosya adı (`netzero-tekmer`) kaydın kimliğidir. Django'da da aynı değer `slug` olur, favoriler bu kimliğe bağlanır. Yayına çıkan kimlik değiştirilmez.
4. **Alan adları Django modeline aynen taşınabilecek gibi seçilir.** Türkçe, Türkçe karaktersiz ve tutarlı yazılır (`ad`, `konum`, `etiketler`, `kaynak`). Django API'si JSON'da **aynı anahtarları** döndürür. Böylece bileşenler değişmez.
5. **Kayıtlar arası ilişki kimlikle kurulur** (`universite: odtu`, `taraflar: [a, b]`). Bu yapı Django'da doğrudan `ForeignKey` / `ManyToMany`'ye karşılık gelir. Aynı bilgiyi iki dosyaya kopyalamayın.
6. **Tarihler ISO biçimindedir** (`2026-10-28`). Para ve sayılar, gösterim metni değil değer olarak tutulur (gösterim `Intl.NumberFormat` ile yapılır). İstisna: `one-cikan-sayilar.yaml` gibi doğrudan metin olan alanlar.
7. **Tarayıcı kodu veriyi sayfadan okur.** `src/scripts/` altındaki kod veriyi `data-*` öznitelikleri ya da sayfadaki HTML üzerinden alır. Kullanıcıya özel veri (favoriler, oturum) ise yalnızca `api.ts` üzerinden gelir.
8. **API'ye bağlı özellikler API olmadan da kırılmaz.** Sayfa statik haliyle tam çalışır. Favori butonu gibi parçalar API cevap vermezse gizlenir ya da "giriş yapın" der.

### Yapılmayacaklar

- **Astro'nun sunucu özellikleri kullanılmaz:** SSR / adapter, Astro Actions, Sessions, middleware, `astro:env` sunucu değişkenleri, veri yazan API route'ları. Sunucu tarafında yapılacak her iş Django'nundur.
- **Önyüze sır konmaz.** Şifre, API anahtarı ve SMTP bilgisi Astro koduna ya da `PUBLIC_*` değişkenlerine yazılmaz. Mail Django'dan gider.
- **Giriş, favori ya da mail için geçici çözüm yazılmaz** (localStorage'da sahte giriş, `mailto:` ile mail kaydı vb.). Bunlar Django gelince yapılır. Şimdi yapılırsa iki kez yazılır.
- **Kategoriye göre kod dalı açılmaz** (`if (kategori === "tekmer")`). Fark veriye yazılır (aşağıda O maddesi).

### Gelecekteki API istemcisi (şimdiden kural)

Django eklendiğinde tarayıcıdaki bütün istekler tek bir modülden geçer:

```ts
// src/scripts/api.ts (henüz yok — ilk Django özelliğiyle birlikte yazılacak)
const API = import.meta.env.PUBLIC_API_URL ?? "/api";

export async function favorileriGetir(): Promise<string[]> { /* aktör kimlikleri */ }
export async function favoriEkle(id: string): Promise<void> { /* CSRF çerezi + fetch */ }
```

Bileşenler ve diğer scriptler `fetch` çağırmaz, `api.ts`'deki fonksiyonları çağırır. API adresi ya da kimlik doğrulama biçimi değişirse yalnızca bu dosya değişir.

---

## 4. SOLID: bu projede ne anlama geliyor

### S — Tek sorumluluk

Her dosyanın değişmek için tek bir nedeni olsun.

- `content.ts` veriyi **getirir**, bileşen veriyi **gösterir**, `src/scripts/` **etkileşimi** yönetir. Bir bileşen içinde sıralama, filtreleme ya da URL kurma yapılmaz.
- Hesaplama `src/lib/` altına saf fonksiyon olarak yazılır (`takvim.ts`'deki durum hesabı gibi). Saf fonksiyonda Astro ve DOM bilgisi yoktur, kolayca test edilir ve gerekirse Python'a taşınır.
- Bir bileşen ~150 satırı geçiyorsa ya da iki farklı şey gösteriyorsa bölünür.

### O — Değişime kapalı, eklemeye açık

Yeni bir şey eklemek, var olan kodu değiştirmeden mümkün olmalı.

| Eklenecek | Dokunulacak yer | Dokunulmayacak yer |
|---|---|---|
| Yeni kurum | `src/content/aktorler/<kategori>/<ad>.md` | Kodun tamamı |
| Yeni kategori | `kategoriler.yaml` + `tokens.css`'te renk | Sayfalar, menü, harita |
| Haritaya yeni içerik türü | `harita/kaynaklar.ts`'te `HARITA_KAYNAKLARI`'na bir kaynak | `Harita.astro`, `harita.ts` |
| Haritada kategori görünümünün gruplaması | İlgili kaynağın `altGrup`'u (`harita/kaynaklar.ts`) | `Harita.astro`, `harita.ts`, geometri |
| Kurum sayfasına yeni ilişki bölümü | `iliskiler/kaynaklar.ts`'te `ILISKI_KAYNAKLARI`'na bir kaynak | Kurum sayfası, satır bileşenleri |
| Bir kaydı kuruma bağlamak | Kaydın dosyasına `aktorler: [kimlik]` | Kodun tamamı |
| Yeni veri kontrolü (sorun kuralı) | `src/lib/veri-kontrol.ts`'te `KURALLAR`'a bir öğe | Excel, JSON, MD çıktıları (kendiliğinden gelir) |
| Yeni kayıt türü ya da alan | `content.config.ts` + `content.ts`, sonra `veri-paketi.ts`'e tablo/sütun | Çıktı dosyaları yalnızca yeni sütunu göstermek için |
| Kategoriye özel davranış | `kategoriler.yaml`'a bir alan (ör. `menuAdi`, `menuSira`) | Bileşenlerde `if` dalı |
| Bir kaydın ya da sözlüğün İngilizcesi | `src/content/en/*.yaml` (kimlikle) | Türkçe dosya, bileşenler |
| Yeni arayüz metni | `src/i18n/tr.ts` + `src/i18n/en.ts` (aynı anahtar) | Bileşende sabit Türkçe metin |
| Yeni dil | `lib/dil.ts`'te `DILLER`, `i18n/<dil>.ts`, `content/<dil>/` | Sayfalar, bileşenler |

Yeni bir özellik "her kategori için ayrı ayrı şunu da değiştir" gerektiriyorsa önce bu tabloya uyan bir uzatma noktası tasarlanır.

### L — Yerine konabilirlik

Aynı işi gören parçalar aynı sözleşmeye uyar. Biri diğerinin yerine kullanılınca hiçbir şey bozulmaz.

- Bütün detay bileşenleri (`AktorDetay`, `AkademisyenDetay`, `TakvimDetay`, `YatirimDetay`) `DetayKabuk` üzerinden aynı yapıyı kurar ve aynı ortak propları (`kategori`, `baslikSeviyesi`, `sayfaYolu`) kabul eder. Yeni bir detay bileşeni de aynı şekilde yazılır.
- Bütün harita kaynakları aynı `HaritaDugumu` biçimini eksiksiz döndürür. Harita, düğümün aktör mü akademisyen mi olduğunu bilmeden çalışır.
- Django'dan gelecek veri de `content.ts`'in bugün döndürdüğü biçimle aynı olmalıdır. Bileşen, verinin dosyadan mı API'den mi geldiğini ayırt edemez.

### I — Arayüz ayrımı

Bileşen yalnızca ihtiyaç duyduğunu ister.

- Bütün koleksiyon ya da büyük bir nesne yerine gereken kayıt ve alanlar prop olarak verilir.
- İsteğe bağlı davranışlar ayrı ve isteğe bağlı proplardır (`sayfaYolu?`, `baslikSeviyesi?`). Her kullanımda doldurulması gereken uzun prop listeleri oluşturulmaz.
- Tarayıcı scriptleri sayfadan yalnızca kendi `data-*` özniteliklerini okur (`data-filter-chip`, `data-detay-panel`). Başka bir bileşenin sınıf adına ya da iç yapısına bağlanmaz.

### D — Bağımlılığın tersine çevrilmesi

Üst katmanlar somut kaynağa değil, onu saklayan fonksiyona bağlıdır.

- Sayfalar `astro:content`'e değil, `content.ts`'e bağlıdır. Kaynak dosyadan Django'ya geçince sayfalar değişmez.
- Bağlantılar sabit metne değil, `yol()` fonksiyonuna bağlıdır. Yayın yeri değişince bağlantılar değişmez.
- Kullanıcı işlemleri `fetch`'e değil, `api.ts`'e bağlı olacaktır.

---

## 5. Yeni özellik eklerken kontrol listesi

PR açmadan önce:

- [ ] Yeni veri ihtiyacı `content.ts`'e fonksiyon olarak eklendi. Sayfada `getCollection` yok.
- [ ] Yeni alanlar `content.config.ts` şemasına eklendi. Alan adları Türkçe, karaktersiz ve tutarlı.
- [ ] Site içi bağlantılarda sabit `"/..."` yok, hepsi `yol()` ya da `*Yolu()` fonksiyonlarından geçiyor.
- [ ] Bileşende kategoriye göre `if` yok, fark veride.
- [ ] Bileşen ve sayfalarda sabit arayüz metni yok; metin `src/i18n/`'den (`metinler(dil)`) geliyor.
- [ ] Yeni kayıt ya da alanın İngilizcesi `src/content/en/`'de; `content.ts` fonksiyonlarına `dil` geçiriliyor.
- [ ] Hesaplama varsa `src/lib/` altında saf fonksiyon olarak yazıldı.
- [ ] Astro sunucu özelliği (SSR, Actions, middleware) kullanılmadı.
- [ ] Giriş, favori, mail gibi Django işi gerektiren bir şey sahte biçimde yapılmadı.
- [ ] `npm run build` hatasız geçiyor.
- [ ] İlgili task ve WP dosyalarında durum ve notlar güncellendi (`plans/`).
- [ ] Yeni bir uzatma noktası açıldıysa README'deki "İçerik ekleme" tablosu ya da bu dosya güncellendi.

---

## 6. Django geldiğinde ne değişecek

| Parça | Bugün | Django sonrası | Etkilenen dosyalar |
|---|---|---|---|
| Herkese açık içerik | Markdown/YAML | Seçenek A: dosyalarda kalır. Seçenek B: Django admin'den girilir, build sırasında API'den çekilir | B seçilirse yalnızca `content.ts` ve `content.config.ts` (loader) |
| Favoriler | Yok | Django modeli `Favori(kullanici, aktor_slug)` | `api.ts` + favori butonu bileşeni |
| Giriş / çıkış | Yok | Django oturumu (çerez + CSRF) | `api.ts` + menüde küçük bir bileşen |
| Mail ve mail kayıtları | Yok | Django gönderir ve kaydeder | `api.ts` + form bileşeni |
| Yayın | Altun Hosting: `dist/` (`npm run paket`) | Altun Hosting: `dist/` + Django uygulaması | Django için deploy eklenir |

Veritabanına ilk yükleme `veri.json`'dan yapılır (`npm run build` → `veri-cikti/`): tabloları ve alan adları Django
modellerine birebir karşılık gelecek şekilde tasarlandı (`src/lib/veri-paketi.ts`).

İçerik Django admin'e taşınırsa (Seçenek B), veri değiştiğinde siteyi yeniden derleyen bir tetikleyici gerekir (Django'dan GitHub Actions'a ya da sunucudaki build betiğine istek). Bileşenler yine değişmez.

---

## 7. Bilinen borçlar

Kurallara henüz tam uymayan yerler. Bu dosyalara dokunulurken düzeltilir.

- **Markdown gövdesinin işlenmesi Astro'ya bağlı.** `AktorDetay`, `AkademisyenDetay`, `AktorSatiri`, `AkademisyenSatiri`, `KurumSayfasi` ve `yatirimlar.astro`, `astro:content`'ten `render` çağırıyor. İçerik API'den gelirse gövde hazır HTML olarak gelir. O zaman bu çağrılar `content.ts`'te tek bir `govdeyiIsle()` fonksiyonunda toplanmalı.
- **Bileşenler Astro koleksiyon tiplerini kullanıyor** (`CollectionEntry`, `aktor.data.ad`). Tipler `content.ts`'ten dışarı açıldığı için tek noktadan değiştirilebilir. API'ye geçerken API cevabı aynı `{ id, data, body }` biçimine dönüştürülürse bileşenler değişmez.
- **`tasarim.astro` koleksiyonları doğrudan okuyor** (`getCollection`). Yalnızca tasarım önizleme sayfası, ama `content.ts` üzerinden okumalı.

## 8. Altun VDS'e yayın

İki parça var: **site** (Astro'nun statik çıktısı, `dist/`) ve **API** (Django + PostgreSQL, Docker). İkisi de aynı
alan adında: nginx sayfaları klasörden sunar, `/api/` isteklerini Django konteynerine iletir.

- **Sunucu:** Altun VDS (TR VDS - Paket 2), `89.144.20.77`, nginx. Aynı sunucuda KAV, SparkLabs True Zero ve
  NetZero TEKMER da yayında; harita yalnızca kendi klasörleri ve kendi nginx dosyasıyla eklenir, diğerlerine dokunulmaz.
- **Alan adı:** `harita.netzerotekmer.com.tr`. DNS Metunic'te: `harita` için **A → 89.144.20.77** (TTL 300).
  Aynı addaki TXT kaydı Google Workspace doğrulamasıdır, silinmez.
- **Klasörler (sunucu):** site `/var/www/harita/`, API `/opt/harita/api/`, Docker ayarları `/opt/harita/deploy/`
  (gizli değerler `deploy/.env`'de, yalnızca sunucuda), yedekler `/opt/harita/yedekler/`.
- **nginx:** `deploy/nginx/harita.netzerotekmer.com.tr.conf` → sunucuda `/etc/nginx/sites-available/harita`;
  `yayinla` her seferinde kopyalar, `nginx -t` geçmezse eskisini geri koyar. SSL: diğer sitelerle aynı yöntem,
  `certbot certonly --webroot` (nginx ayarına dokunmaz; yenilemede nginx kendiliğinden yeniden yüklenir).
- **SSH:** Mac'te `~/.ssh/harita_altun` anahtarı, `~/.ssh/config`'te `harita-sunucu` kısa adı (`root` ile girilir).
- **Docker:** `deploy/docker-compose.yml`: `db` (PostgreSQL 17) ve `api` (gunicorn). Hiçbir port dışarı açık
  değil; API yalnızca `127.0.0.1:8010`'da. Açılışta bekleyen migration'lar kendiliğinden uygulanır.
- **Yedek:** `deploy/yedek.sh` her gece (cron) veritabanını `/opt/harita/yedekler/`'e yazar, 30 gün tutar.

### İlk kurulum (2026-12-14'te yapıldı)

1. Docker: `apt install docker.io docker-compose-v2`.
2. `/var/www/harita` ve geçici bir HTTP nginx dosyası, ardından
   `certbot certonly --webroot -w /var/www/harita -d harita.netzerotekmer.com.tr --deploy-hook "systemctl reload nginx"`.
3. `/opt/harita/deploy/.env` (`.env.example`'a göre; gizli anahtar ve veritabanı parolası rastgele üretildi).
   E-posta ayarı boşsa giriş bağlantıları gönderilmez, `docker compose logs api`'ye yazılır.
4. Yerelden `npm run yayinla` (aşağıda).
5. Ekip: `cd /opt/harita/deploy && docker compose exec api python manage.py ekip_ekle ad@ornek.com --ad "Ad Soyad"`
   (yönetici için `--yonetici`, panel parolası için `changepassword`).
6. Yedek: root crontab'ında `30 3 * * * /opt/harita/deploy/yedek.sh`.

### Güncelleme

`.env`'de (proje kökü, git'e girmez) `HARITA_SUNUCU=root@harita-sunucu` olsun, sonra:

```sh
npm run yayinla                  # site + API (API konteyneri yeniden derlenir)
npm run yayinla -- --sadece-site # yalnızca içerik/arayüz değiştiyse
```

İç veri çıktıları (`dist/veri/`: sorun raporu, veri.json/md/xlsx) gönderilmez (WP-01 kararı); sitedeki herkese açık
Excel `dist/indir/` altındadır. SSH erişimi olmayan biri için `npm run paket` → `altun-yukleme.zip` (yalnızca site).

## 9. Takip terminali ve ekip araçları

`/takip` ekip içi bir araçtır: iletişim listesindeki firmalar (Sanayi Kuruluşları, COP31, TrueZero) ortak bir listede işaretlenir ve not alınır. Liste sayfaları, kurum sayfaları ve harita da giriş yapan ekip üyesine takip panelini gösterir. Sitenin herkese açık kısmı statik kalır.

**Mimari:** Django API (`api/`, 1. bölümdeki plan). Önyüz yalnızca `src/scripts/api.ts` üzerinden konuşur; uç noktalar `api/takip/urls.py`, iş kuralları `api/takip/services.py`'dedir. Veri sunucudaki PostgreSQL'dedir.

- **Veri statik siteye girmez.** Sayfalar boş derlenir; firma, e-posta ve notlar yalnızca giriş yapmış ekip üyesine API'den gelir. Her uç nokta oturum ister (`ekip_gerekli`), yazan istekler CSRF korumalıdır.
- **Ekip:** etkin Django kullanıcıları. Ekleme ve çıkarma: `python manage.py ekip_ekle ad@ornek.com --ad "Ad Soyad"` (çıkarmak için `--cikar`; geçmiş korunur). `--yonetici` yönetim paneline (`/api/admin/`) erişim verir.
- **Giriş:** e-postaya gelen bağlantı (parola yok; 30 dakika geçerli, tek kullanımlık; `api/takip/giris.py`). Bağlantı `/takip/?giris=…` sayfasını açar, giriş oradan tamamlanır: e-posta servislerinin güvenlik taraması bağlantıyı önceden açsa da anahtar harcanmaz. Ekipte olmayan e-postaya da aynı yanıt verilir. Oturum 30 gün açık kalır; Django tarayıcıya `harita_ekip` ipucu çerezi bırakır, ziyaretçi ekip kodunu hiç indirmez (`scripts/ekip-yukle.ts`).
- **Ortak çalışma:** açık ekranlar 15 saniyede bir sorar; veri değişmediyse sunucu boş 304 döner (ETag). Kaydedince hemen yenilenir.
- **Durumlar:** İletişime geçilecek → Mail atıldı → Dönüş oldu → Görüşüldü, ya da İlgilenmiyor. Excel'deki "Mail Atıldı Mı / Dönüş Oldu Mu" sütunları ilk yüklemede bu durumlara çevrilir.
- **Liste sayfalarında takip:** Kurumlar, kategori sayfaları ve Akademisyenler'de ekip üyesi her satırda durumu değiştirir, kaydı üstlenir, not alır ve "Takip / Sorumlu / Hatırlatma / Etiket" çipleriyle süzer. Veri kaydın kalıcı kimliğiyle (`aktor:<id>`, `akademisyen:<id>`) tutulur. Yeni bir listeye eklemek için satıra `data-ekip-kayit` (kimlik `content.ts`'teki `takipKimligi()` ile), `data-ekip-ad` ve boş bir `[data-ekip-alan]`, sayfaya `<EkipPaneli />` konur. Ortak veri `scripts/ekip-veri.ts`'tedir.
- **Sonraki adım ve hatırlatma:** Her kayda "ne yapılacak, ne zaman" yazılır. Tarihi geçen, bugün olan ve 7 gün içindeki işler süzülür (görüşülen ve ilgilenmeyenler hatırlatılmaz; `scripts/ekip.ts` → `hatirlatma()`).
- **Etiketler:** serbest (`cop31`, `truezero`, `yatirimci`…), küçük harf ve boşluksuz. Yeni etiket için kod ya da şema değişmez: süzme çipleri kullanılan etiketlerden üretilir.
- **Excel ↔ site eşleştirmesi:** `/takip`'te bir firma sitedeki kayda bağlanır (`Firma.kayit`). Ad benzerliğinden öneri çıkar (`lib/ad-eslestirme.ts`), ekip onaylar ya da arayıp seçer. Bağlı firma ile site kaydı durum, sorumlu, sonraki adım ve etiketleri ortak tutar (eşitleme `services.py`'de, tek transaction). Notlar ayrı kalır, iki ekranda birlikte görünür.
- **Geçmiş:** durum, sorumlu, sonraki adım, etiket, eşleşme değişiklikleri ve silinen firmalar `Gecmis`'e yazılır (kim, ne zaman, eski → yeni); ayrıntı penceresinde ve kurum sayfasında notlarla tek akışta görünür.
- **Veri girişi:** `/takip`'te firma tek tek eklenir, ayrıntı penceresinde bilgileri (ad, liste, e-posta, kişi, şehir…) düzenlenir ya da silinir (onaylı; notlarıyla birlikte silinir, kimin sildiği geçmişte kalır).
- **Excel'den toplu yükleme:** `/takip` → "Excel yükle". Önce önizleme gösterilir (kaç firma eklenecek / güncellenecek), onaylanınca kaydedilir. Tanınan biçimler (`api/takip/excel.py`): "Şablon indir" ile alınan tek sayfalık şablon ve 3 sayfalı iletişim Excel'i (Sanayi / COP31 / TrueZero). Yeniden yüklemek güvenlidir: yeni firmalar eklenir, var olanların yalnızca dolu gelen bilgileri güncellenir ve yeni etiketleri eklenir; ekibin girdiği durum, sorumlu, sonraki adım ve notlara dokunulmaz. Aynı iş sunucuda komutla da yapılır: `python manage.py firmalari_yukle iletisim.xlsx --deneme`.
- **Kurum sayfası ve harita:** kurum sayfasında satır paneli ve notlarla geçmişin tamamı; haritada "Takip görünümü" düğümleri iletişim durumunun rengine boyar (`scripts/ekip-harita.ts`).
- **CSV:** liste sayfalarında "Görünenleri CSV indir" ve `/takip`'te "CSV indir", o anki süzmeyle görünenleri indirir.
- **Şehir seçimi:** listelerdeki şehir çipleri (`SehirCipleri`, liste `lib/bolgeler.ts`) ve haritadaki şehir sekmeleri seçimi tarayıcıda hatırlar; diğer liste sayfaları da aynı şehirle açılır.

### Yerelde çalıştırma

```sh
cd api && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py ekip_ekle siz@ornek.com --ad "Ad Soyad"
.venv/bin/python manage.py runserver          # 127.0.0.1:8000
.venv/bin/python manage.py test takip         # testler
```

Başka bir terminalde `npm run dev`: Astro `/api/` isteklerini Django'ya iletir. Yerelde e-postalar gönderilmez, giriş bağlantısı Django'nun konsoluna yazılır.
