/*
  Haritada ekip takip görünümü: açıkken düğümler kategori rengi yerine iletişim durumunun rengini
  alır, takip edilmeyen türler (takvim, yatırım) soluklaşır. Yalnızca giriş yapmış ekip üyesinde
  (ekip-yukle.ts yükler). İşaretleme (Harita.astro):

    [data-harita]                        harita kökü; görünüm açıkken data-takip-gorunumu alır
      [data-ekip-harita]                 aç/kapat kutusu ve lejant, ekipteyse açılır
        [data-ekip-harita-ac]            onay kutusu (seçim tarayıcıda hatırlanır)
        [data-ekip-harita-sayi="durum"]  o durumdaki düğüm sayısı
      .node[data-id]                     düğüm; takip edilen kayıtlara data-takip=<durum> yazılır
*/
import { takipKimligiMi } from "./ekip";
import { EkipVerisi } from "./ekip-veri";

const ANAHTAR = "ekip:harita-takip";
const kokler = [...document.querySelectorAll<HTMLElement>("[data-harita]")];

function ciz(v: EkipVerisi) {
  for (const kok of kokler) {
    const sayilar = new Map<string, number>();
    for (const node of kok.querySelectorAll<SVGGElement>(".node[data-id]")) {
      const id = node.dataset.id!;
      if (!takipKimligiMi(id)) continue;
      const durum = v.durum(id);
      node.dataset.takip = durum;
      sayilar.set(durum, (sayilar.get(durum) ?? 0) + 1);
    }
    for (const s of kok.querySelectorAll<HTMLElement>("[data-ekip-harita-sayi]")) {
      s.textContent = String(sayilar.get(s.dataset.ekipHaritaSayi!) ?? 0);
    }
  }
}

function gorunumuAyarla(acik: boolean) {
  for (const kok of kokler) kok.toggleAttribute("data-takip-gorunumu", acik);
  try {
    localStorage.setItem(ANAHTAR, acik ? "1" : "0");
  } catch {}
}

async function baslat() {
  const v = await EkipVerisi.baslat(() => ciz(v!)).catch(() => undefined);
  if (!v) return;
  ciz(v);
  let acik = false;
  try {
    acik = localStorage.getItem(ANAHTAR) === "1";
  } catch {}
  for (const kok of kokler) {
    const kutu = kok.querySelector<HTMLElement>("[data-ekip-harita]");
    const onay = kok.querySelector<HTMLInputElement>("[data-ekip-harita-ac]");
    if (!kutu || !onay) continue;
    kutu.hidden = false;
    onay.checked = acik;
    onay.addEventListener("change", () => gorunumuAyarla(onay.checked));
  }
  gorunumuAyarla(acik);
}

void baslat();
