/*
  Liste ve kurum sayfalarında ekip takibi: her kaydın satırına iletişim durumu, sorumlu, sonraki adım
  ve notlar eklenir. Yalnızca giriş yapmış ve ekip listesinde olan kullanıcıya görünür (ekip-yukle.ts
  yükler, veri ekip-veri.ts'ten gelir). İşaretleme sözleşmesi:

    [data-ekip-kayit="aktor:<id>"]       takip edilen öğe (listede aynı zamanda [data-filter-item])
        [data-ekip-ad]                   pencere başlığı ve CSV için ad
        [data-ekip-grup]                 (isteğe bağlı) CSV'deki kategori / üniversite
        [data-ekip-yol]                  (isteğe bağlı) kaydın site adresi (CSV)
      [data-ekip-alan]                   öğe içindeki boş alan; satır paneli buraya çizilir
      [data-ekip-ozet]                   (isteğe bağlı) kapalı satırdaki özet: durum noktası, ekip etiketleri, geciken iş
      [data-ekip-akis]                   (isteğe bağlı) notlar ve geçmiş burada açık gösterilir (kurum sayfası)
    [data-ekip-filtre]                   süzme çipleri ve CSV düğmesi (EkipPaneli.astro), ekipteyse açılır
    [data-ekip-pencere]                  ayrıntı penceresi <dialog> (EkipPaneli.astro)

  Öğenin durumu, sorumlusu, hatırlatması ve etiketleri data-facet-takip / -sorumlu / -hatirlatma /
  -etiket'e yazılır; süzme list-filter.ts'in aynı adlı çip gruplarıyla yapılır. Etiket çipleri
  kullanılan etiketlerden burada üretilir.
*/
import {
  alanAdi,
  alanDegeri,
  csvIndir,
  DURUMLAR,
  etiketleriAyir,
  etiketlerHtml,
  gun,
  hatirlatma,
  kacis,
  kisaAd,
  tarih,
  type Durum,
} from "./ekip";
import { EkipVerisi, LISTE_ADLARI, type AkisOgesi } from "./ekip-veri";
import { iletisimBilgileri, type IletisimBilgisi } from "./api";
import { searchKey } from "../lib/text";

const ogeler = [...document.querySelectorAll<HTMLElement>("[data-ekip-kayit]")];
const filtre = document.querySelector<HTMLElement>("[data-ekip-filtre]");
const pencere = document.querySelector<HTMLDialogElement>("[data-ekip-pencere]");
let v: EkipVerisi;
/** Kayıtların e-posta/telefonu (iletişim süzmesi ve CSV için; ekip-iletisim.ts ile aynı nesne) */
let iletisim: Record<string, IletisimBilgisi> = {};
let acikKayit: string | null = null;

const hata = (e: unknown) => alert(`İşlem başarısız: ${e instanceof Error ? e.message : e}`);
const kayitOf = (oge: HTMLElement) => oge.dataset.ekipKayit!;

/** Öğenin süzme değerleri (list-filter.ts data-facet-* olarak okur) */
function facetleriYaz(oge: HTMLElement) {
  const kayit = kayitOf(oge);
  const t = v.takipBilgisi(kayit);
  oge.dataset.facetTakip = v.durum(kayit);
  oge.dataset.facetSorumlu = !t?.sorumlu ? "yok" : t.sorumlu === v.ben ? "ben" : "diger";
  const h = hatirlatma(t?.sonraki_tarih, v.durum(kayit));
  // "7 gün içinde" bugünü de kapsar
  oge.dataset.facetHatirlatma = h === "bugun" ? "bugun hafta" : (h ?? "");
  oge.dataset.facetEtiket = v.etiketler(kayit).join(" ");
  const ilt = iletisim[kayit];
  oge.dataset.facetIletisim = ilt?.eposta ? `eposta${ilt.uyari?.length ? " supheli" : ""}` : "yok";
  // Ekip etiketleri aramada da bulunsun ("cop31" yazınca o etiketliler): sayfadaki arama metnine eklenir
  oge.dataset.searchTemel ??= oge.dataset.search ?? "";
  oge.dataset.search = searchKey(oge.dataset.searchTemel, v.etiketler(kayit), DURUMLAR[v.durum(kayit)]);
}

/** Kapalı satırdaki tek satırlık özet: durum noktası, ekip etiketleri, geciken/bugünkü iş */
function ozetiCiz(oge: HTMLElement) {
  const ozet = oge.querySelector<HTMLElement>("[data-ekip-ozet]");
  if (!ozet) return;
  const kayit = kayitOf(oge);
  const t = v.takipBilgisi(kayit);
  const durum = v.durum(kayit);
  const h = hatirlatma(t?.sonraki_tarih, durum);
  ozet.hidden = false;
  ozet.innerHTML = `<i class="ekip-nokta" data-durum="${durum}" title="${kacis(DURUMLAR[durum])}"></i>${etiketlerHtml(v.etiketler(kayit))}${
    h === "geciken" || h === "bugun" ? `<span class="ekip-sonraki h-${h}">${h === "geciken" ? "Gecikti" : "Bugün"}</span>` : ""
  }`;
}

/** Etiket çip grubunu kullanılan etiketlere göre kurar: "Tümü" çipi kopyalanır (aynı stil ve yapı). */
function etiketCipleriniKur() {
  const grup = filtre?.querySelector<HTMLElement>('[data-filter-facet="etiket"]');
  const tumu = grup?.querySelector<HTMLElement>('[data-filter-chip][data-deger=""]');
  if (!grup || !tumu) return;
  const etiketler = v.tumEtiketler();
  grup.hidden = etiketler.length === 0;
  const mevcut = new Map([...grup.querySelectorAll<HTMLElement>("[data-filter-chip]")].filter((c) => c.dataset.deger).map((c) => [c.dataset.deger!, c]));
  for (const [deger, chip] of mevcut) if (!etiketler.includes(deger)) chip.remove();
  for (const etiket of etiketler) {
    if (mevcut.has(etiket)) continue;
    const chip = tumu.cloneNode(true) as HTMLElement;
    const sayi = chip.querySelector("small");
    chip.dataset.deger = etiket;
    chip.setAttribute("aria-pressed", "false");
    chip.textContent = `#${etiket}`;
    if (sayi) chip.append(sayi);
    grup.append(chip);
  }
  // Alfabetik sırayı koru
  for (const etiket of etiketler) {
    const chip = grup.querySelector<HTMLElement>(`[data-filter-chip][data-deger="${CSS.escape(etiket)}"]`);
    if (chip) grup.append(chip);
  }
}

function sonrakiHtml(kayit: string) {
  const t = v.takipBilgisi(kayit);
  if (!t?.sonraki_adim && !t?.sonraki_tarih) return "";
  const h = hatirlatma(t.sonraki_tarih, t.durum);
  return `<span class="ekip-sonraki${h ? ` h-${h}` : ""}" title="Sonraki adım">→ ${t.sonraki_tarih ? `${gun(t.sonraki_tarih)} · ` : ""}${kacis(t.sonraki_adim ?? "")}</span>`;
}

function ogeyiCiz(oge: HTMLElement) {
  const kayit = kayitOf(oge);
  facetleriYaz(oge);
  ozetiCiz(oge);
  const alan = oge.querySelector<HTMLElement>("[data-ekip-alan]");
  if (alan) {
    const t = v.takipBilgisi(kayit);
    const durum = v.durum(kayit);
    const notSayisi = v.notSayisi(kayit);
    const sonNot = v.akis(kayit).find((o) => o.tur === "not");
    const firmalar = v.bagliFirmalar(kayit);
    alan.hidden = false;
    alan.dataset.durum = durum;
    alan.innerHTML = `
      <select data-ekip-durum aria-label="Takip durumu">${(Object.keys(DURUMLAR) as Durum[])
        .map((d) => `<option value="${d}"${d === durum ? " selected" : ""}>${DURUMLAR[d]}</option>`)
        .join("")}</select>
      ${t?.sorumlu ? `<span class="ekip-sorumlu" title="Sorumlu">${kacis(kisaAd(t.sorumlu))}</span>` : ""}
      <button type="button" data-ekip-ustlen>${t?.sorumlu === v.ben ? "Bırak" : "Üstlen"}</button>
      <button type="button" data-ekip-ac>Ayrıntı${notSayisi ? ` · ${notSayisi} not` : ""}</button>
      ${sonrakiHtml(kayit)}
      ${etiketlerHtml(v.etiketler(kayit))}
      ${firmalar.length ? `<span class="ekip-excel" title="Excel listesinde eşleşen firma">Excel: ${firmalar.map((f) => LISTE_ADLARI[f.liste]).join(", ")}</span>` : ""}
      ${t?.guncelleyen ? `<span class="ekip-iz">${kacis(kisaAd(t.guncelleyen))} · ${tarih(t.guncellendi)}</span>` : ""}
      ${sonNot?.tur === "not" ? `<p class="ekip-son-not"><b>${kacis(kisaAd(sonNot.yazar))}</b> · ${tarih(sonNot.zaman)} — ${kacis(sonNot.metin)}</p>` : ""}`;
  }
  const akis = oge.querySelector<HTMLElement>("[data-ekip-akis]");
  if (akis) {
    akis.hidden = false;
    akis.innerHTML = `<h3>Notlar ve geçmiş</h3><ol>${akisHtml(kayit)}</ol>`;
  }
}

function akisHtml(kayit: string): string {
  const ogeler = v.akis(kayit);
  if (!ogeler.length) return `<li class="bos">Henüz not ya da değişiklik yok.</li>`;
  const kaynak = (o: AkisOgesi) => (o.kaynak ? ` · <span class="ekip-kaynak">${kacis(o.kaynak)}</span>` : "");
  return ogeler
    .map((o) =>
      o.tur === "not"
        ? `<li class="not"><p>${kacis(o.metin).replace(/\n/g, "<br>")}</p>
            <span class="alt">${kacis(o.yazar)} · ${tarih(o.zaman)}${kaynak(o)}${
              o.silinebilir ? ` · <button type="button" data-ekip-not-sil="${o.id}">Sil</button>` : ""
            }</span></li>`
        : `<li class="degisiklik"><span class="alt">${kacis(o.kim ? kisaAd(o.kim) : "?")} · ${tarih(o.zaman)}${kaynak(o)}</span>
            <b>${alanAdi(o.alan)}:</b> ${kacis(alanDegeri(o.alan, o.eski))} → ${kacis(alanDegeri(o.alan, o.yeni))}</li>`,
    )
    .join("");
}

/** Süzme çiplerinin sayılarını günceller ve listeyi yeniden süzdürür. */
function suzmeyiYenile() {
  if (filtre) {
    etiketCipleriniKur();
    for (const grup of filtre.querySelectorAll<HTMLElement>("[data-filter-facet]")) {
      const param = grup.dataset.filterFacet!;
      for (const chip of grup.querySelectorAll<HTMLElement>("[data-filter-chip]")) {
        const deger = chip.dataset.deger ?? "";
        const sayi = deger
          ? ogeler.filter((o) => (o.getAttribute(`data-facet-${param}`) ?? "").split(" ").includes(deger)).length
          : ogeler.length;
        const small = chip.querySelector("small");
        if (small) small.textContent = String(sayi);
      }
    }
  }
  const kokler = new Set(ogeler.map((o) => o.closest("[data-filter-root]")).filter(Boolean));
  for (const kok of kokler) kok!.dispatchEvent(new Event("filtre:yenile"));
}

function ciz(kayit?: string) {
  for (const oge of ogeler) if (!kayit || kayitOf(oge) === kayit) ogeyiCiz(oge);
  suzmeyiYenile();
  if (acikKayit && (!kayit || kayit === acikKayit)) pencereyiCiz();
}

// --- Ayrıntı penceresi -------------------------------------------------------

const $p = <T extends Element = HTMLElement>(s: string) => pencere!.querySelector<T>(s)!;

function pencereyiCiz() {
  if (!pencere || !acikKayit) return;
  const t = v.takipBilgisi(acikKayit);
  const firmalar = v.bagliFirmalar(acikKayit);
  $p("[data-ekip-pencere-excel]").innerHTML = firmalar.length
    ? `Excel listesinde eşleşen: ${firmalar.map((f) => `<b>${kacis(f.ad)}</b> (${LISTE_ADLARI[f.liste]})`).join(", ")}. Durum ve sonraki adım ortak tutulur.`
    : "";
  // Form alanları, kullanıcı düzenlerken başkasının değişikliğiyle ezilmesin diye yalnızca açılışta doldurulur
  $p("[data-ekip-akis-listesi]").innerHTML = akisHtml(acikKayit);
  if (pencere.dataset.dolu !== acikKayit) {
    pencere.dataset.dolu = acikKayit;
    $p<HTMLSelectElement>("[name=durum]").value = v.durum(acikKayit);
    const sorumlu = $p<HTMLSelectElement>("[name=sorumlu]");
    const uyeler = v.uyeler.map((u) => u.eposta);
    if (t?.sorumlu && !uyeler.includes(t.sorumlu)) uyeler.push(t.sorumlu);
    sorumlu.innerHTML =
      `<option value="">— Sorumlu yok —</option>` +
      uyeler
        .map((e) => {
          const ad = v.uyeler.find((u) => u.eposta === e)?.ad;
          return `<option value="${kacis(e)}">${kacis(ad ? `${ad} (${kisaAd(e)})` : kisaAd(e))}</option>`;
        })
        .join("");
    sorumlu.value = t?.sorumlu ?? "";
    $p<HTMLInputElement>("[name=sonraki_adim]").value = t?.sonraki_adim ?? "";
    $p<HTMLInputElement>("[name=sonraki_tarih]").value = t?.sonraki_tarih ?? "";
    $p<HTMLInputElement>("[name=etiketler]").value = (t?.etiketler ?? []).join(", ");
  }
  // Kullanılan etiketlerden kayıtta olmayanlar, tek tıkla eklenebilsin diye
  const yazilan = etiketleriAyir($p<HTMLInputElement>("[name=etiketler]").value);
  $p("[data-ekip-etiket-onerileri]").innerHTML = v
    .tumEtiketler()
    .filter((e) => !yazilan.includes(e))
    .map((e) => `<button type="button" data-ekip-etiket-ekle="${kacis(e)}">+ #${kacis(e)}</button>`)
    .join("");
}

function pencereyiAc(oge: HTMLElement) {
  if (!pencere) return;
  acikKayit = kayitOf(oge);
  delete pencere.dataset.dolu;
  $p("[data-ekip-pencere-baslik]").textContent = oge.dataset.ekipAd ?? acikKayit;
  pencereyiCiz();
  pencere.showModal();
}

async function notuSil(id: number, kayit: string) {
  if (!confirm("Not silinsin mi?")) return;
  try {
    await v.notSil(id);
    ciz(kayit);
  } catch (e) {
    hata(e);
  }
}

function olaylariBagla() {
  document.addEventListener("change", async (e) => {
    const sec = (e.target as Element).closest<HTMLSelectElement>("[data-ekip-durum]");
    const oge = sec?.closest<HTMLElement>("[data-ekip-kayit]");
    if (!sec || !oge) return;
    try {
      await v.kaydet(kayitOf(oge), { durum: sec.value as Durum });
      ciz(kayitOf(oge));
    } catch (err) {
      hata(err);
    }
  });
  document.addEventListener("click", async (e) => {
    const hedef = e.target as Element;
    const oge = hedef.closest<HTMLElement>("[data-ekip-kayit]");
    if (!oge) return;
    const kayit = kayitOf(oge);
    if (hedef.closest("[data-ekip-ustlen]")) {
      try {
        await v.kaydet(kayit, { sorumlu: v.takipBilgisi(kayit)?.sorumlu === v.ben ? null : v.ben });
        ciz(kayit);
      } catch (err) {
        hata(err);
      }
    } else if (hedef.closest("[data-ekip-ac]")) pencereyiAc(oge);
    else {
      const sil = hedef.closest<HTMLElement>("[data-ekip-not-sil]");
      if (sil) await notuSil(Number(sil.dataset.ekipNotSil), kayit);
    }
  });

  filtre?.querySelector("[data-ekip-csv]")?.addEventListener("click", csvOlarakIndir);

  if (!pencere) return;
  pencere.addEventListener("close", () => (acikKayit = null));
  $p("[data-ekip-takip-formu]").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!acikKayit) return;
    const veri = new FormData(e.target as HTMLFormElement);
    const deger = (ad: string) => String(veri.get(ad) ?? "").trim() || null;
    try {
      await v.kaydet(acikKayit, {
        durum: deger("durum") as Durum,
        sorumlu: deger("sorumlu"),
        sonraki_adim: deger("sonraki_adim"),
        sonraki_tarih: deger("sonraki_tarih"),
        etiketler: etiketleriAyir(String(veri.get("etiketler") ?? "")),
      });
      delete pencere.dataset.dolu;
      ciz(acikKayit);
      $p("[data-ekip-kaydedildi]").textContent = "Kaydedildi.";
      setTimeout(() => ($p("[data-ekip-kaydedildi]").textContent = ""), 2000);
    } catch (err) {
      hata(err);
    }
  });
  $p("[data-ekip-etiket-onerileri]").addEventListener("click", (e) => {
    const b = (e.target as Element).closest<HTMLElement>("[data-ekip-etiket-ekle]");
    if (!b) return;
    const alan = $p<HTMLInputElement>("[name=etiketler]");
    alan.value = [...etiketleriAyir(alan.value), b.dataset.ekipEtiketEkle!].join(", ");
    pencereyiCiz();
  });
  $p("[data-ekip-not-formu]").addEventListener("submit", async (e) => {
    e.preventDefault();
    const alan = $p<HTMLTextAreaElement>("textarea");
    const kayit = acikKayit;
    if (!kayit || !alan.value.trim()) return;
    try {
      await v.notEkle(kayit, alan.value.trim());
      alan.value = "";
      ciz(kayit);
    } catch (err) {
      hata(err);
    }
  });
  $p("[data-ekip-akis-listesi]").addEventListener("click", async (e) => {
    const b = (e.target as Element).closest<HTMLElement>("[data-ekip-not-sil]");
    if (b && acikKayit) await notuSil(Number(b.dataset.ekipNotSil), acikKayit);
  });
}

// --- CSV ---------------------------------------------------------------------

/** Süzmeden sonra görünen kayıtları iletişim bilgisi ve notlarıyla birlikte indirir (Excel açar). */
function csvOlarakIndir() {
  const gorunenler = ogeler.filter((o) => !o.hidden && !o.closest("[hidden]"));
  const satirlar = gorunenler.map((o) => {
    const kayit = kayitOf(o);
    const t = v.takipBilgisi(kayit);
    const notlar = v
      .akis(kayit)
      .filter((x) => x.tur === "not")
      .map((x) => (x.tur === "not" ? `[${tarih(x.zaman)} ${kisaAd(x.yazar)}] ${x.metin.replace(/\s+/g, " ")}` : ""));
    return [
      o.dataset.ekipAd,
      o.dataset.ekipGrup,
      (o.dataset.facetSehir ?? "").split(" ").join(", "),
      DURUMLAR[v.durum(kayit)],
      t?.sorumlu ?? "",
      t?.sonraki_tarih ? gun(t.sonraki_tarih) : "",
      t?.sonraki_adim ?? "",
      v.etiketler(kayit).join(", "),
      v.bagliFirmalar(kayit).map((f) => `${f.ad} (${LISTE_ADLARI[f.liste]})`).join(", "),
      t ? `${t.guncelleyen ?? ""} ${tarih(t.guncellendi)}`.trim() : "",
      iletisim[kayit]?.eposta ?? "",
      iletisim[kayit]?.telefon ?? "",
      (iletisim[kayit]?.uyari ?? []).join(" | "),
      notlar.join(" | "),
      o.dataset.ekipYol ? new URL(o.dataset.ekipYol, location.origin).href : "",
      kayit,
    ];
  });
  const sayfa = location.pathname.split("/").filter(Boolean).pop() ?? "liste";
  csvIndir(
    `takip-${sayfa}-${new Date().toISOString().slice(0, 10)}.csv`,
    ["Ad", "Grup", "Şehir", "Durum", "Sorumlu", "Sonraki tarih", "Sonraki adım", "Etiketler", "Excel eşleşmesi", "Son güncelleme", "E-posta", "Telefon", "İletişim uyarısı", "Notlar", "Adres", "Kimlik"],
    satirlar,
  );
}

// --- Başlat ------------------------------------------------------------------

async function baslat() {
  try {
    const veri = await EkipVerisi.baslat((kayit) => ciz(kayit));
    if (!veri) return;
    v = veri;
  } catch (e) {
    return hata(e);
  }
  // İletişim bilgisi gelmezse (ör. ağ hatası) takip yine çalışır; süzmede hepsi "yok" görünür
  iletisim = await iletisimBilgileri().catch(() => ({}));
  if (filtre) filtre.hidden = false;
  ciz();
  document.addEventListener("iletisim:degisti", (e) => ciz((e as CustomEvent<string>).detail));
  olaylariBagla();
  // Hatırlatmalar gün dönünce değişsin
  setInterval(() => ciz(), 10 * 60 * 1000);
}

void baslat();
