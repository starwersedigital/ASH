/*
  Ekip için iletişim bilgileri: detay kutularındaki [data-iletisim="aktor:<id>"] öğeleri e-posta ve telefonla
  doldurulur. Bilgiler statik sitede yoktur; yalnızca giriş yapmış ekip üyesine /api/iletisim/'den gelir.
  Harita paneli seçimle yeniden dolduğu için sonradan eklenen kutular da (MutationObserver) doldurulur.
  "Düzelt" ile ekip bilgiyi değiştirir; elle düzeltilen bilgi toplu yüklemede korunur.
*/
import { iletisimBilgileri, iletisimGuncelle, type IletisimBilgisi } from "./api";

let veri: Record<string, IletisimBilgisi> = {};

const bag = (tur: "mailto" | "tel", deger: string) => {
  const a = document.createElement("a");
  a.href = `${tur}:${tur === "tel" ? deger.replace(/[^\d+]/g, "") : deger}`;
  a.textContent = deger;
  return a;
};

function doldur(kutu: HTMLElement) {
  const kayit = kutu.dataset.iletisim!;
  const b = veri[kayit];
  const satirlar: HTMLElement[] = [];
  const baslik = document.createElement("b");
  baslik.textContent = "İletişim · yalnızca ekip";
  satirlar.push(baslik);
  const ekle = (etiket: string, degerler: string, tur: "mailto" | "tel") => {
    const p = document.createElement("div");
    p.append(`${etiket}: `);
    degerler
      .split(/\s*[,;]\s*/)
      .filter(Boolean)
      .forEach((d, i) => {
        if (i) p.append(", ");
        p.append(bag(tur, d));
      });
    satirlar.push(p);
  };
  if (b?.eposta) ekle("E-posta", b.eposta, "mailto");
  if (b?.telefon) ekle("Telefon", b.telefon, "tel");
  if (!b?.eposta && !b?.telefon) {
    const yok = document.createElement("div");
    yok.textContent = "Kayıtlı iletişim bilgisi yok.";
    satirlar.push(yok);
  }
  for (const u of b?.uyari ?? []) {
    const d = document.createElement("div");
    d.className = "uyari";
    d.textContent = `⚠ ${u}`;
    satirlar.push(d);
  }
  if (b?.kaynak) {
    const k = document.createElement("a");
    k.href = b.kaynak;
    k.target = "_blank";
    k.rel = "noopener";
    k.textContent = "kaynak ↗";
    k.style.fontSize = "11.5px";
    satirlar.push(k);
  }
  const duzelt = document.createElement("button");
  duzelt.type = "button";
  duzelt.textContent = b?.eposta || b?.telefon ? "Düzelt" : "Ekle";
  duzelt.addEventListener("click", async () => {
    const eposta = prompt("E-posta (birden çoksa virgülle)", b?.eposta ?? "");
    if (eposta === null) return;
    const telefon = prompt("Telefon (birden çoksa virgülle)", b?.telefon ?? "");
    if (telefon === null) return;
    try {
      veri[kayit] = await iletisimGuncelle(kayit, eposta, telefon);
      document.querySelectorAll<HTMLElement>(`[data-iletisim="${CSS.escape(kayit)}"]`).forEach(doldur);
      // Liste panelindeki "İletişim" süzmesi ve CSV güncellensin (ekip-panel.ts dinler)
      document.dispatchEvent(new CustomEvent("iletisim:degisti", { detail: kayit }));
    } catch (e) {
      alert(`Kaydedilemedi: ${e instanceof Error ? e.message : e}`);
    }
  });
  satirlar.push(duzelt);
  kutu.replaceChildren(...satirlar);
  kutu.hidden = false;
}

const hepsiniDoldur = (kok: ParentNode) => kok.querySelectorAll<HTMLElement>("[data-iletisim]").forEach(doldur);

iletisimBilgileri()
  .then((v) => {
    veri = v;
    hepsiniDoldur(document);
    new MutationObserver((kayitlar) => {
      for (const k of kayitlar)
        k.addedNodes.forEach((n) => {
          if (n instanceof HTMLElement) {
            if (n.matches("[data-iletisim]")) doldur(n);
            else hepsiniDoldur(n);
          }
        });
    }).observe(document.body, { childList: true, subtree: true });
  })
  .catch(() => undefined); // giriş yoksa (401) hiçbir şey gösterilmez
