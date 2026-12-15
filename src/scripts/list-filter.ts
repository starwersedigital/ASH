/*
  Sunucuda render edilmiş listeyi tarayıcıda süzer. İşaretleme sözleşmesi:

    [data-filter-root]                    süzmenin kapsamı
      [data-filter-input]                 (isteğe bağlı) arama kutusu
      [data-filter-facet="param"]         (isteğe bağlı, birden çok olabilir) tek seçimli çip grubu (FiltreCipleri)
        [data-filter-bagli="ust"]         (isteğe bağlı) bu grup "ust" grubuna bağlı: ust'teki (ve onun
                                          bağlı olduğu gruplardaki) seçime göre yalnızca öğesi olan çipler
                                          görünür, sayıları (<small>) güncellenir
        [data-filter-hatirla]             (isteğe bağlı) seçim tarayıcıda saklanır; adreste parametre yoksa
                                          sayfa bu seçimle açılır (ör. haritada seçilen şehir)
        [data-filter-chip][data-deger]    çip; data-deger="" = tümü. Çipler sonradan eklenebilir
                                          (ör. ekip etiketleri); her süzmede yeniden okunur
                                          (öğelerin data-facet-* değerleri sonradan değişirse köke
                                          "filtre:yenile" olayı gönderilir, süzme yeniden yapılır)
      [data-filter-group]                 (isteğe bağlı) içinde görünür öğe kalmazsa gizlenir
        [data-filter-grup-sayi]           (isteğe bağlı) gruptaki görünür öğe sayısı
        [data-filter-item][data-search]   süzülen öğe; data-search = searchKey(...) çıktısı,
                  [data-facet-<param>]    her çip grubu için öğenin değer(ler)i, boşlukla ayrılmış
      [data-filter-empty]                 (isteğe bağlı) hiç sonuç yoksa gösterilir

  Öğe, seçimi olan her grupta eşleşiyorsa görünür (gruplar arası VE); bir grupta
  eşleşmek, seçili değerin öğenin değer listesinde bulunmasıdır.

  Yalnızca `hidden` değiştirilir; HTML üretilmez. Sorgu ve çip seçimleri adres
  çubuğunda tutulur (arama kutusunun `name`'i ve her çip grubunun parametresiyle).
*/
import { matchesQuery, searchKey } from "../lib/text";

function adresiGuncelle(param: string | undefined, deger: string) {
  if (!param) return;
  const url = new URL(location.href);
  if (deger) url.searchParams.set(param, deger);
  else url.searchParams.delete(param);
  history.replaceState(history.state, "", url);
}

interface CipGrubu {
  param: string;
  facet: HTMLElement;
  secili: string; // "" = tümü
  /** Bağlı olduğu grubun parametresi */
  bagli?: string;
  hatirla: boolean;
}

/** Hatırlanan çip seçimlerinin anahtarı */
const hatirlaAnahtari = (param: string) => `filtre:${param}`;
const oku = (param: string) => {
  try {
    return localStorage.getItem(hatirlaAnahtari(param)) ?? "";
  } catch {
    return "";
  }
};
const yaz = (param: string, deger: string) => {
  try {
    if (deger) localStorage.setItem(hatirlaAnahtari(param), deger);
    else localStorage.removeItem(hatirlaAnahtari(param));
  } catch {}
};

/** Haritada seçilen şehri listeler için hatırlar (SehirCipleri'nin parametresi "sehir"). */
export const sehirSeciminiYaz = (sehir: string) => yaz("sehir", sehir);

function setup(root: HTMLElement) {
  const input = root.querySelector<HTMLInputElement>("[data-filter-input]");
  const items = [...root.querySelectorAll<HTMLElement>("[data-filter-item]")];
  const groups = [...root.querySelectorAll<HTMLElement>("[data-filter-group]")];
  const empty = root.querySelector<HTMLElement>("[data-filter-empty]");
  const adres = new URLSearchParams(location.search);

  const cipGruplari: CipGrubu[] = [...root.querySelectorAll<HTMLElement>("[data-filter-facet]")].map((facet) => ({
    param: facet.dataset.filterFacet!,
    facet,
    secili: "",
    bagli: facet.dataset.filterBagli || undefined,
    hatirla: facet.hasAttribute("data-filter-hatirla"),
  }));

  const cipler = (g: CipGrubu) => [...g.facet.querySelectorAll<HTMLButtonElement>("[data-filter-chip]")];
  const degerler = (item: HTMLElement, param: string) => (item.getAttribute(`data-facet-${param}`) ?? "").split(" ");
  // Şehirde "Tümü" Türkiye demektir: yalnızca yurt dışı olan öğeler (sehir="yurtdisi") orada görünmez
  const eslesir = (item: HTMLElement, g: CipGrubu) =>
    !g.secili ? !(g.param === "sehir" && degerler(item, "sehir").join() === "yurtdisi") : degerler(item, g.param).includes(g.secili);

  /** Grubun bağlı olduğu üst gruplar, en yakından başlayarak (ör. alan → kategori → şehir) */
  const ustler = (g: CipGrubu): CipGrubu[] => {
    const ust = cipGruplari.find((u) => u.param === g.bagli);
    return ust && ust !== g ? [ust, ...ustler(ust)] : [];
  };

  /**
   * Bağlı grubun çiplerini üst gruplardaki seçime göre günceller: sayılar yalnızca üst seçimlere uyan
   * öğelerden sayılır, sayısı 0 olan çip gizlenir. Seçili çip gizlenirse seçim "Tümü"ye döner.
   */
  const bagliyiGuncelle = (g: CipGrubu) => {
    const ustGruplar = ustler(g);
    if (!ustGruplar.length) return;
    const kapsam = items.filter((item) => ustGruplar.every((u) => eslesir(item, u)));
    for (const chip of cipler(g)) {
      const deger = chip.dataset.deger ?? "";
      const sayi = deger ? kapsam.filter((item) => degerler(item, g.param).includes(deger)).length : kapsam.length;
      const small = chip.querySelector("small");
      if (small) small.textContent = String(sayi);
      chip.hidden = !!deger && sayi === 0;
    }
    if (cipler(g).find((c) => c.dataset.deger === g.secili)?.hidden) {
      g.secili = "";
      adresiGuncelle(g.param, "");
    }
  };

  const apply = () => {
    for (const g of cipGruplari) if (g.bagli) bagliyiGuncelle(g);
    const query = searchKey(input?.value ?? "");
    let shown = 0;
    for (const item of items) {
      const match = matchesQuery(item.dataset.search ?? "", query) && cipGruplari.every((g) => eslesir(item, g));
      item.hidden = !match;
      if (match) shown++;
    }
    for (const group of groups) {
      const gorunen = group.querySelectorAll("[data-filter-item]:not([hidden])").length;
      group.hidden = gorunen === 0;
      const sayi = group.querySelector("[data-filter-grup-sayi]");
      if (sayi) sayi.textContent = String(gorunen);
    }
    for (const g of cipGruplari) {
      for (const chip of cipler(g)) chip.setAttribute("aria-pressed", String((chip.dataset.deger ?? "") === g.secili));
    }
    if (empty) empty.hidden = shown > 0;
    // Sayfa üstündeki analiz grafikleri (ListeAnalizi) görünen öğelerden yeniden hesaplanır
    root.dispatchEvent(new CustomEvent("filtre:uygulandi"));
  };

  const sec = (g: CipGrubu, deger: string) => {
    g.secili = cipler(g).some((c) => c.dataset.deger === deger) ? deger : "";
  };

  for (const g of cipGruplari) {
    g.facet.addEventListener("click", (e) => {
      const chip = (e.target as Element).closest<HTMLButtonElement>("[data-filter-chip]");
      if (!chip) return;
      sec(g, chip.dataset.deger ?? "");
      apply();
      adresiGuncelle(g.param, g.secili);
      if (g.hatirla) yaz(g.param, g.secili);
    });
  }

  if (input) {
    if (input.name && !input.value) input.value = adres.get(input.name) ?? "";
    input.addEventListener("input", () => {
      apply();
      adresiGuncelle(input.name || undefined, input.value.trim());
    });
  }

  root.addEventListener("filtre:yenile", () => {
    // Sonradan eklenen çiplerle adresteki seçim artık geçerli olabilir (ör. ?etiket=cop31)
    for (const g of cipGruplari) if (!g.secili && adres.get(g.param)) sec(g, adres.get(g.param)!);
    apply();
  });

  // Adresteki ya da geri tuşuyla korunmuş durumu uygula
  for (const g of cipGruplari) sec(g, adres.get(g.param) ?? (g.hatirla ? oku(g.param) : ""));
  apply();
  // Seçimi olan grup katlanmış bir kutudaysa (DahaFazlaFiltre) kutuyu aç: seçim gözden kaçmasın
  for (const g of cipGruplari) if (g.secili) g.facet.closest("details")?.setAttribute("open", "");
}

document.querySelectorAll<HTMLElement>("[data-filter-root]").forEach(setup);
