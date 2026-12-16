/*
  Haritanın tarayıcı tarafı: kategori çipleri, arama, düğüm seçimi.
  Detaylar sunucuda <template id="detay:<id>"> olarak hazır; burada yalnızca
  panele kopyalanır. Kategori, arama ve seçim adres çubuğunda tutulur
  (?kategori=…&ara=…&secim=…).

  Kategori çipleri FiltreCipleri bileşenidir (tek seçimli: "Tümü" ya da bir kategori).
  Bir kategori seçilince harita kategori görünümüne geçer: diğer kategorilerin
  düğümleri gizlenir (.gizli), seçilenin düğümleri CSS ile kendi görünümündeki
  yerlerine kayar ve o görünümün dilim çizgileri açılır (.acik). Konumlar build
  sırasında hesaplanmıştır (Harita.astro). Arama ise listelerden farklı olarak
  eşleşmeyen düğümleri gizlemez, soluklaştırır (.dim). Fareyle üzerine gelinen
  dilim (ya da düğümün dilimi) vurgulanır (.vurgulu, diğerleri .soluk).
*/
import { matchesQuery, searchKey } from "../lib/text";
import { sehirSeciminiYaz } from "./list-filter";
import { durumlariGuncelle } from "./takvim-durum";

const ETIKET_UZUNLUGU = 28;

function kur(root: HTMLElement) {
  const facet = root.querySelector<HTMLElement>("[data-filter-facet]");
  const chips = [...root.querySelectorAll<HTMLButtonElement>("[data-filter-chip]")];
  const nodes = [...root.querySelectorAll<SVGGElement>("[data-id]")];
  const gorunumler = [...root.querySelectorAll<SVGGElement>("[data-gorunum-anahtari]")];
  const merkezSayi = root.querySelector<SVGTextElement>("[data-merkez-sayi]")!;
  const merkezBirim = root.querySelector<SVGTextElement>("[data-merkez-birim]")!;
  const panel = root.querySelector<HTMLElement>("[data-detay-panel]")!;
  const etiket = root.querySelector<SVGTextElement>("[data-secim-etiket]")!;
  const ara = root.querySelector<HTMLInputElement>("[data-harita-ara]");
  const merkezX = Number(root.dataset.merkezX);
  const kategoriParam = facet?.dataset.filterFacet ?? "kategori";

  let seciliKategori = ""; // "" = tümü
  let sorgu = "";
  let seciliDugum: SVGGElement | undefined;

  const adresiGuncelle = (param: string, deger: string | null) => {
    const url = new URL(location.href);
    if (deger) url.searchParams.set(param, deger);
    else url.searchParams.delete(param);
    history.replaceState(history.state, "", url);
  };

  function suz() {
    if (ulkeOdak) ulkedenCik(false);
    for (const chip of chips) chip.setAttribute("aria-pressed", String((chip.dataset.deger ?? "") === seciliKategori));
    root.dataset.gorunum = seciliKategori ? "kategori" : "genel";
    for (const g of gorunumler) g.classList.toggle("acik", g.dataset.gorunumAnahtari === seciliKategori);
    for (const n of nodes) {
      const gizli = !!seciliKategori && n.dataset.kategori !== seciliKategori;
      n.classList.toggle("gizli", gizli);
      n.classList.toggle("dim", !gizli && !matchesQuery(n.dataset.search ?? "", sorgu));
    }
    if (odakDilim) odakla(null); // görünüm değişince eski dilimin odağı ve vurgusu kalmasın
    vurgula((vurguluDilim = null));
    etiketiKonumla();
    geriDugmesi();
    listeyiGuncelle();
    secimiYayinla();
  }

  /**
    Haritadaki kıta/kategori ve ülke seçimini sayfaya duyurur ("harita:secim"); sayfa isterse altındaki
    listeyi buna göre süzer (yurt dışı: kıta → liste o kıta, ülke → liste o ülke). Haritanın kendi
    listesinden ve süzgecinden bağımsızdır.
  */
  function secimiYayinla() {
    const ulke = ulkeOdak ? ulkeOdak.slice(ulkeOdak.indexOf(":") + 1) : "";
    root.dispatchEvent(new CustomEvent("harita:secim", { bubbles: true, detail: { kategori: seciliKategori, ulke } }));
  }

  /*
    Kademeli harita (yurt dışı: kıta → ülke → tür). Genel görünümde kıta dilimine tıklamak o kıtayı
    (kategori görünümü: ülke dilimleri) açar; orada bir ülke dilimine tıklamak yalnızca o ülkenin
    kayıtlarını türe göre dilimlenmiş gösterir. Ülke görünümü kategori görünümünün üstüne kurulur:
    düğümlerin --dx/--dy'si ve dilimKategori'si geçici olarak ülke görünümündekilerle değiştirilir.
  */
  const kademeli = root.hasAttribute("data-kademeli");
  let ulkeOdak: string | null = null;

  function ulkeyeGir(ulke: string) {
    if (odakDilim) odakla(null);
    ulkeOdak = ulke;
    root.toggleAttribute("data-kademe3", true);
    for (const n of nodes) {
      if (n.classList.contains("gizli")) continue;
      if (n.dataset.dilimKategori !== ulke || n.dataset.dx3 === undefined) {
        n.classList.add("gizli", "ulke-disi");
        continue;
      }
      n.dataset.dx0 = n.dataset.dx;
      n.dataset.dy0 = n.dataset.dy;
      n.dataset.dilim0 = n.dataset.dilimKategori;
      n.dataset.dx = n.dataset.dx3;
      n.dataset.dy = n.dataset.dy3;
      n.dataset.dilimKategori = n.dataset.dilimUlke;
      n.style.setProperty("--dx", n.dataset.dx!);
      n.style.setProperty("--dy", n.dataset.dy!);
    }
    for (const g of gorunumler) g.classList.toggle("acik", g.dataset.gorunumAnahtari === `ulke:${seciliKategori}|${ulke}`);
    vurgula((vurguluDilim = null));
    etiketiKonumla();
    geriDugmesi();
    listeyiGuncelle();
    secimiYayinla();
  }

  function ulkedenCik(yeniden = true) {
    ulkeOdak = null;
    root.removeAttribute("data-kademe3");
    for (const n of nodes) {
      n.classList.remove("ulke-disi");
      if (n.dataset.dx0 === undefined) continue;
      n.dataset.dx = n.dataset.dx0;
      n.dataset.dy = n.dataset.dy0;
      n.dataset.dilimKategori = n.dataset.dilim0;
      n.style.setProperty("--dx", n.dataset.dx!);
      n.style.setProperty("--dy", n.dataset.dy!);
      delete n.dataset.dx0;
      delete n.dataset.dy0;
      delete n.dataset.dilim0;
    }
    if (yeniden) suz();
  }

  /** "←" düğmesi bir üst kademeye döner: dilim odağı → ülke → kıta → tüm harita. */
  function geriDugmesi() {
    if (!odakCik) return;
    const kita = chips.find((c) => c.dataset.deger === seciliKategori)?.dataset.ad ?? "";
    const yazi = odakDilim ? null : ulkeOdak ? kita : kademeli && seciliKategori ? root.dataset.tumYazi : null;
    odakCik.hidden = !odakDilim && !yazi;
    if (!odakCik.dataset.ilk) odakCik.dataset.ilk = odakCik.textContent ?? "";
    odakCik.textContent = yazi ? `← ${yazi}` : odakCik.dataset.ilk;
  }

  /** Açık görünümde verilen dilimi ve noktalarını vurgular; null vurguyu kaldırır. */
  function vurgula(dilim: string | null) {
    const kategoride = root.dataset.gorunum === "kategori";
    const acik = gorunumler.find((g) => g.matches("g.acik")); // lejant (<ol>) değil, SVG görünümü
    for (const d of root.querySelectorAll<SVGGElement>(".dilim")) {
      d.classList.toggle("vurgulu", !!dilim && d.dataset.dilim === dilim && acik?.contains(d) === true);
    }
    let toplam = 0;
    let eslesen = 0;
    for (const n of nodes) {
      const nDilim = kategoride ? n.dataset.dilimKategori : n.dataset.dilimGenel;
      const etkin = !!dilim && !n.classList.contains("gizli"); // başka kategorinin gizli noktası etkilenmez
      n.classList.toggle("vurgulu", etkin && nDilim === dilim);
      n.classList.toggle("soluk", etkin && nDilim !== dilim);
      if (etkin && nDilim === dilim) {
        toplam++;
        if (!n.classList.contains("dim")) eslesen++;
      }
    }

    // Merkezde dilimin kayıt sayısı; arama varsa eşleşen/toplam
    if (dilim) {
      const renkli = acik?.querySelector<SVGGElement>(`.dilim[data-dilim="${CSS.escape(dilim)}"]`);
      merkezSayi.textContent = eslesen < toplam ? `${eslesen}/${toplam}` : String(toplam);
      merkezBirim.textContent = acik?.dataset.birim ?? "";
      merkezSayi.style.setProperty("--c", renkli ? getComputedStyle(renkli).getPropertyValue("--c") : "");
      root.dataset.vurgu = "";
    } else {
      delete root.dataset.vurgu;
    }
  }

  // Yalnızca fare: dokunmatikte "üzerine gelme" yok, vurgu dokunuştan sonra takılı kalırdı
  const svg = root.querySelector("svg")!;
  let vurguluDilim: string | null = null;
  svg.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "mouse" || odakDilim) return;
    const hedef = (e.target as Element).closest<SVGGElement>(".dilim, .node");
    const kategoride = root.dataset.gorunum === "kategori";
    const dilim = !hedef
      ? null
      : hedef.classList.contains("node")
        ? ((kategoride ? hedef.dataset.dilimKategori : hedef.dataset.dilimGenel) ?? null)
        : (hedef.dataset.dilim ?? null);
    if (dilim !== vurguluDilim) vurgula((vurguluDilim = dilim));
  });
  svg.addEventListener("pointerleave", () => vurgula((vurguluDilim = odakDilim)));

  /*
    Dilim odağı: bir dilime (alanına ya da etiketine) tıklanınca yalnızca o dilim ve noktaları kalır,
    görünüm (viewBox) o dilimi kaplayacak şekilde yakınlaşır. Aynı dilime, boş bir yere, "Tüm harita"
    düğmesine tıklamak ya da Esc eski hale döndürür. Oran korunur ki SVG'nin yüksekliği zıplamasın.
  */
  const ilkKutu = svg.getAttribute("viewBox")!.split(/\s+/).map(Number) as [number, number, number, number];
  const odakCik = root.querySelector<HTMLButtonElement>("[data-odak-cik]");
  let odakDilim: string | null = null;
  let kutuSimdi = [...ilkKutu];
  let animasyon = 0;

  function kutuyaGit(hedef: number[]) {
    cancelAnimationFrame(animasyon);
    const bas = [...kutuSimdi];
    const t0 = performance.now();
    const sure = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450;
    const adim = (t: number) => {
      const p = sure ? Math.min(1, (t - t0) / sure) : 1;
      const e = 1 - (1 - p) ** 3;
      kutuSimdi = bas.map((v, i) => v + (hedef[i] - v) * e);
      svg.setAttribute("viewBox", kutuSimdi.map((v) => v.toFixed(1)).join(" "));
      if (p < 1) animasyon = requestAnimationFrame(adim);
    };
    animasyon = requestAnimationFrame(adim);
  }

  function odakla(dilim: string | null) {
    odakDilim = dilim;
    const kategoride = root.dataset.gorunum === "kategori";
    const acik = gorunumler.find((g) => g.matches("g.acik"));
    root.toggleAttribute("data-odak", !!dilim);
    geriDugmesi();
    for (const d of root.querySelectorAll<SVGGElement>(".dilim")) {
      d.classList.toggle("odak-disi", !!dilim && !(d.dataset.dilim === dilim && acik?.contains(d)));
    }
    for (const n of nodes) {
      const nDilim = kategoride ? n.dataset.dilimKategori : n.dataset.dilimGenel;
      n.classList.toggle("odak-disi", !!dilim && nDilim !== dilim);
    }
    vurgula((vurguluDilim = dilim));
    listeyiGuncelle();
    const g = dilim ? acik?.querySelector<SVGGElement>(`.dilim[data-dilim="${CSS.escape(dilim)}"]`) : null;
    if (!g) {
      kutuyaGit(ilkKutu);
      return;
    }
    // Kutu: dilimin etiket alanı + dilimdeki noktalar (kategori görünümünde noktalar --dx/--dy kadar kaymış)
    const b = g.getBBox();
    let [x0, y0, x1, y1] = [b.x, b.y, b.x + b.width, b.y + b.height];
    for (const n of nodes) {
      if (n.classList.contains("odak-disi") || n.classList.contains("gizli")) continue;
      const c = n.querySelector("circle")!;
      const cx = Number(c.getAttribute("cx")) + (kategoride ? Number(n.dataset.dx) : 0);
      const cy = Number(c.getAttribute("cy")) + (kategoride ? Number(n.dataset.dy) : 0);
      [x0, y0, x1, y1] = [Math.min(x0, cx - 12), Math.min(y0, cy - 12), Math.max(x1, cx + 12), Math.max(y1, cy + 12)];
    }
    const pay = 24;
    let [x, y, w, h] = [x0 - pay, y0 - pay, x1 - x0 + pay * 2, y1 - y0 + pay * 2];
    const oran = ilkKutu[2] / ilkKutu[3];
    if (w / h < oran) {
      const yeniW = h * oran;
      x -= (yeniW - w) / 2;
      w = yeniW;
    } else {
      const yeniH = w / oran;
      y -= (yeniH - h) / 2;
      h = yeniH;
    }
    kutuyaGit([x, y, w, h]);
  }

  svg.addEventListener("click", (e) => {
    const hedef = e.target as Element;
    if (hedef.closest(".node")) return; // düğüm tıklaması seçim yapar
    const dilim = hedef.closest<SVGGElement>(".dilim")?.dataset.dilim ?? null;
    if (dilim && kademeli && !odakDilim && !ulkeOdak) {
      e.stopPropagation();
      if (root.dataset.gorunum === "genel") {
        kategoriSec(dilim); // kıta → ülkeleri
        suz();
        adresiGuncelle(kategoriParam, seciliKategori || null);
      } else if (gorunumler.some((g) => g.dataset.gorunumAnahtari === `ulke:${seciliKategori}|${dilim}`)) {
        ulkeyeGir(dilim); // ülke → türleri (Türkiye: alan → şehirler)
      } else odakla(dilim); // üçüncü kademesi olmayan dilim (şehir haritaları): yakınlaş

    } else if (dilim) {
      e.stopPropagation(); // harita büyütme tıklamasına dönüşmesin
      odakla(dilim === odakDilim ? null : dilim);
    } else if (odakDilim) {
      e.stopPropagation();
      odakla(null);
    }
  });
  const yukari = () => {
    if (odakDilim) odakla(null);
    else if (ulkeOdak) ulkedenCik();
    else if (kademeli && seciliKategori) {
      kategoriSec("");
      suz();
      adresiGuncelle(kategoriParam, null);
    }
  };
  odakCik?.addEventListener("click", (e) => {
    e.stopPropagation();
    yukari();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && (odakDilim || ulkeOdak)) yukari();
  });

  /** Seçili düğümün ad etiketi; düğüm o anki görünümde yoksa gizlenir (panel olduğu gibi kalır). */
  function etiketiKonumla() {
    const node = seciliDugum;
    if (!node || node.classList.contains("gizli")) {
      etiket.textContent = "";
      return;
    }
    const daire = node.querySelector("circle")!;
    const kategoride = root.dataset.gorunum === "kategori";
    const x = Number(daire.getAttribute("cx")) + (kategoride ? Number(node.dataset.dx) : 0);
    const y = Number(daire.getAttribute("cy")) + (kategoride ? Number(node.dataset.dy) : 0);
    const ad = node.dataset.ad ?? "";
    const sagda = x < merkezX;
    etiket.textContent = ad.length > ETIKET_UZUNLUGU ? `${ad.slice(0, ETIKET_UZUNLUGU - 1)}…` : ad;
    etiket.setAttribute("x", String(sagda ? x + 12 : x - 12));
    etiket.setAttribute("y", String(y + 4));
    etiket.setAttribute("text-anchor", sagda ? "start" : "end");
  }

  // Tek seçim: tıklanan çip seçilir, öncekinin seçimi kalkar. "Tümü" (deger="") hepsini gösterir.
  const kategoriSec = (deger: string) => {
    seciliKategori = chips.some((c) => c.dataset.deger === deger) ? deger : "";
  };
  kategoriSec(new URLSearchParams(location.search).get(kategoriParam) ?? "");
  for (const chip of chips) {
    chip.addEventListener("click", () => {
      kategoriSec(chip.dataset.deger ?? "");
      suz();
      adresiGuncelle(kategoriParam, seciliKategori || null);
    });
  }

  if (ara) {
    ara.value ||= new URLSearchParams(location.search).get("ara") ?? "";
    sorgu = searchKey(ara.value);
    ara.addEventListener("input", () => {
      sorgu = searchKey(ara.value);
      suz();
      adresiGuncelle("ara", ara.value.trim() || null);
    });
  }

  /*
    Harita altındaki liste: o an haritada görünen (gizli, odak dışı ya da aramayla soluk olmayan) kayıtlar.
    Hiçbir süzme yokken (genel görünüm, arama yok) gizlenir. Şehir/ülke seçicisi görünen kayıtlardan dolar.
  */
  const liste = root.querySelector<HTMLElement>("[data-harita-liste]");
  const listeOgeleri = liste ? [...liste.querySelectorAll<HTMLLIElement>("[data-hl-id]")] : [];
  const yerSecici = liste?.querySelector<HTMLSelectElement>("[data-hl-yer]");
  const dahaDugmesi = liste?.querySelector<HTMLButtonElement>("[data-hl-daha]");
  let tumunuGoster = false;
  const LISTE_SINIRI = 60;
  function listeyiGuncelle() {
    if (!liste || !yerSecici) return;
    const gorunen = new Set(
      nodes.filter((n) => !n.classList.contains("gizli") && !n.classList.contains("odak-disi") && !n.classList.contains("dim")).map((n) => n.dataset.id),
    );
    const suzulu = !!seciliKategori || !!sorgu || !!odakDilim || root.hasAttribute("data-kademe3");
    liste.hidden = !suzulu;
    if (!suzulu) return;
    // Seçicinin seçenekleri: görünen kayıtların yerleri (çoktan aza)
    const sayac = new Map<string, number>();
    for (const li of listeOgeleri) if (gorunen.has(li.dataset.hlId) && li.dataset.yer) sayac.set(li.dataset.yer, (sayac.get(li.dataset.yer) ?? 0) + 1);
    const secili = sayac.has(yerSecici.value) ? yerSecici.value : "";
    const ilk = yerSecici.options[0];
    yerSecici.replaceChildren(
      ilk,
      ...[...sayac.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "tr")).map(([y, n]) => new Option(`${y} (${n})`, y)),
    );
    yerSecici.value = secili;
    let n = 0;
    for (const li of listeOgeleri) {
      const goster = gorunen.has(li.dataset.hlId) && (!secili || li.dataset.yer === secili);
      li.hidden = !goster || (!tumunuGoster && n >= LISTE_SINIRI);
      if (goster) n++;
    }
    liste.querySelector("[data-hl-sayi]")!.textContent = `${n} kayıt`;
    if (dahaDugmesi) dahaDugmesi.hidden = tumunuGoster || n <= LISTE_SINIRI;
  }
  yerSecici?.addEventListener("change", listeyiGuncelle);
  dahaDugmesi?.addEventListener("click", () => {
    tumunuGoster = true;
    listeyiGuncelle();
  });
  // Listedeki kayda tıklayınca kartı listenin içinde, satırın hemen altında açılır (yeniden tıklayınca kapanır);
  // haritada da seçilir ama sayfa yukarı kaymaz.
  for (const li of listeOgeleri) {
    const dugme = li.querySelector("button")!;
    dugme.addEventListener("click", () => {
      const acik = li.querySelector(".hl-kart");
      for (const k of liste!.querySelectorAll(".hl-kart")) k.remove();
      for (const b of liste!.querySelectorAll("[data-hl-id] > button")) b.setAttribute("aria-expanded", "false");
      if (acik) return;
      const sablon = document.getElementById(`detay:${li.dataset.hlId}`);
      if (!(sablon instanceof HTMLTemplateElement)) return;
      const kart = document.createElement("div");
      kart.className = "hl-kart";
      kart.append(sablon.content.cloneNode(true));
      durumlariGuncelle(kart);
      li.append(kart);
      dugme.setAttribute("aria-expanded", "true");
      sec(li.dataset.hlId!);
    });
  }

  function sec(id: string, { kaydir = false, adres = true } = {}) {
    const sablon = document.getElementById(`detay:${id}`);
    const node = nodes.find((n) => n.dataset.id === id);
    if (!(sablon instanceof HTMLTemplateElement) || !node) return false;

    panel.replaceChildren(sablon.content.cloneNode(true));
    durumlariGuncelle(panel);
    for (const n of nodes) n.classList.toggle("sel", n === node);
    seciliDugum = node;
    etiketiKonumla();

    if (adres) adresiGuncelle("secim", id);
    if (kaydir && matchMedia("(max-width: 860px)").matches) panel.scrollIntoView({ behavior: "smooth", block: "start" });
    return true;
  }

  for (const node of nodes) {
    const id = node.dataset.id!;
    node.addEventListener("click", () => sec(id, { kaydir: true }));
    node.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        sec(id, { kaydir: true });
      }
    });
  }

  suz();
  const istenen = new URLSearchParams(location.search).get("secim");
  if (!(istenen && sec(istenen, { adres: false })) && root.dataset.varsayilan) {
    sec(root.dataset.varsayilan, { adres: false });
  }
  // İlk durum çizildikten sonra geçişleri aç; sonraki görünüm değişimleri kayarak olur
  requestAnimationFrame(() => requestAnimationFrame(() => (root.dataset.hazir = "")));
}

document.querySelectorAll<HTMLElement>("[data-harita]").forEach(kur);

// Haritada seçilen şehir (Ankara / İstanbul / İzmir / Türkiye) hatırlanır; liste sayfaları o şehirle açılır.
document.querySelectorAll<HTMLAnchorElement>("[data-sehir-sec]").forEach((a) =>
  a.addEventListener("click", () => sehirSeciminiYaz(a.dataset.sehirSec ?? "")),
);
