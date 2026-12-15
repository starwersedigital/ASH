/*
  Yeni firmanın sınıflandırma soruları (takip sayfası): sunucunun önerisi (api/takip/siniflandir.py) her alana
  önceden yazılır; emin olunamayan ya da eksik alanlar (`sorular`) vurgulanır. Firmalar tek tek gösterilir:
  sorusu olmayanlar atlanır, "Tümünü önerilerle kabul et" kalanları olduğu gibi onaylar.

  Excel yüklemesinde (çok firma) ve tek firma eklerken aynı kart kullanılır.
*/
import type { Iliski, Siniflandirma, SiniflandirmaCevabi, YatirimNotu } from "./api";

export interface SoruOgesi {
  ad: string;
  faaliyet?: string;
  web?: string;
  oneri: Siniflandirma;
}
export interface Secenekler {
  kategoriler: { id: string; ad: string }[];
  alanlar: { id: string; ad: string }[];
}

const SEVIYE_ADLARI: Record<string, [string, string, string, string]> = {
  girisim: ["Aşama", "1 · Erken (fikir, prototip, hibe/kuluçka)", "2 · Gelişen (ürün pazarda, ilk müşteriler, tohum)", "3 · Büyüyen (A serisi+, ölçekleniyor)"],
  kobi: ["Büyüklük", "1 · Mikro (<10 çalışan)", "2 · Küçük (10–49)", "3 · Orta (50–249)"],
  sirket: ["Büyüklük", "1 · Büyük (250–999)", "2 · Çok büyük (1.000–9.999)", "3 · Dev / grup (10.000+)"],
};
const SORU_ADLARI: Record<string, string> = {
  kategori: "kategori",
  alanlar: "alan",
  sehir: "il",
  seviye: "aşama/büyüklük",
  ozet: "tek cümlelik özet",
  eposta: "e-posta",
  telefon: "telefon",
  iliskiler: "notlardaki ilişki ve yatırımlar",
};
export const ILISKI_TURLERI: Record<Iliski["tur"], string> = {
  isbirligi: "İş birliği",
  yatirim: "Yatırımcı",
  musteri: "Müşteri / tedarik",
  kulucka: "Kuluçka / yerleşke",
  destek: "Destek / hibe",
  iliski: "İlişki",
};
export const YATIRIM_TURLERI: Record<YatirimNotu["tur"], string> = {
  "on-tohum": "Ön tohum",
  tohum: "Tohum",
  "seri-a": "Seri A",
  "seri-b": "Seri B",
  melek: "Melek",
  hibe: "Hibe",
  kredi: "Kredi",
  yatirim: "Yatırım",
};
export const yatirimMetni = (y: YatirimNotu) =>
  [YATIRIM_TURLERI[y.tur] ?? "Yatırım", y.tutar, y.yatirimci && `(${y.yatirimci})`, y.yil].filter(Boolean).join(" · ");

const kacis = (s: string) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

/**
 * Kartları `kok` içinde gösterir. Dönen söz: firma adı → cevap (öneriyle aynı olsa da tam cevap);
 * kullanıcı vazgeçerse null.
 */
export function sorulariSor(kok: HTMLElement, ogeler: SoruOgesi[], sec: Secenekler): Promise<Record<string, SiniflandirmaCevabi> | null> {
  const cevaplar: Record<string, SiniflandirmaCevabi> = {};
  const sorulu = ogeler.filter((o) => o.oneri.sorular.length > 0);
  // Sorusu olmayanlar öneriyle kabul
  for (const o of ogeler) if (!o.oneri.sorular.length) cevaplar[o.ad] = cevapOf(o.oneri);
  if (!sorulu.length) return Promise.resolve(cevaplar);

  return new Promise((bitir) => {
    let i = 0;
    const ciz = () => {
      const o = sorulu[i];
      const r = o.oneri;
      const soru = (alan: string) => (r.sorular.includes(alan as never) ? " soru" : "");
      const seviye = SEVIYE_ADLARI[r.kategori];
      kok.innerHTML = `
        <div class="sinif-kart">
          <p class="sinif-ust">Sınıflandırma · ${i + 1}/${sorulu.length} firma · <span>${r.sorular.map((s) => SORU_ADLARI[s]).join(", ")} soruluyor</span>${r.kaynak === "claude" ? ` · <span class="sinif-kaynak">Claude önerisi</span>` : ""}</p>
          <h3>${kacis(o.ad)}</h3>
          ${o.faaliyet ? `<p class="sinif-faaliyet">${kacis(o.faaliyet)}</p>` : ""}
          ${o.web ? `<p class="sinif-faaliyet"><a href="${kacis(o.web.startsWith("http") ? o.web : `https://${o.web}`)}" target="_blank" rel="noopener">${kacis(o.web)} ↗</a></p>` : ""}
          <div class="sinif-alanlar">
            <label class="${soru("kategori")}">Kategori
              <select name="kategori">${sec.kategoriler.map((k) => `<option value="${k.id}"${k.id === r.kategori ? " selected" : ""}>${kacis(k.ad)}</option>`).join("")}</select>
            </label>
            <label class="${soru("seviye")}" data-seviye ${seviye ? "" : "hidden"}>${seviye?.[0] ?? "Seviye"}
              <select name="seviye"><option value="">Bilinmiyor</option>${[1, 2, 3]
                .map((n) => `<option value="${n}"${r.seviye === n ? " selected" : ""}>${kacis(seviye?.[n] ?? String(n))}</option>`)
                .join("")}</select>
            </label>
            <fieldset class="${soru("alanlar")}"><legend>Alanlar (en çok 3)</legend>
              ${sec.alanlar.map((a) => `<label class="kutu"><input type="checkbox" name="alanlar" value="${a.id}"${r.alanlar.includes(a.id) ? " checked" : ""} /> ${kacis(a.ad)}</label>`).join("")}
            </fieldset>
            <label class="${soru("sehir")}">İl <input name="sehir" value="${kacis(r.sehir)}" placeholder="ör. Ankara" /></label>
            <label class="${soru("eposta")}">E-posta <input name="eposta" type="email" value="${kacis(r.eposta)}" placeholder="bilinmiyorsa boş bırakın" /></label>
            <label class="${soru("telefon")}">Telefon <input name="telefon" value="${kacis(r.telefon)}" placeholder="bilinmiyorsa boş bırakın" /></label>
            <label class="genis${soru("ozet")}">Tek cümlelik özet <textarea name="ozet" rows="2" placeholder="Ne yapıyor? Tek cümle.">${kacis(r.ozet)}</textarea></label>
            ${(r.iliskiler ?? []).length ? `<fieldset class="genis${soru("iliskiler")}"><legend>Notlardaki ilişkiler (eklenecekleri işaretli bırakın)</legend>
              ${r.iliskiler.map((x, n) => `<label class="kutu satir"><input type="checkbox" name="iliski" value="${n}" checked /> <b>${kacis(x.ad)}</b> · ${ILISKI_TURLERI[x.tur] ?? x.tur}${x.kayit ? ` <span class="sinif-sitede">sitede</span>` : ""}${x.aciklama ? `<small>${kacis(x.aciklama)}</small>` : ""}</label>`).join("")}
            </fieldset>` : ""}
            ${(r.yatirimlar ?? []).length ? `<fieldset class="genis${soru("iliskiler")}"><legend>Notlardaki yatırımlar (eklenecekleri işaretli bırakın)</legend>
              ${r.yatirimlar.map((y, n) => `<label class="kutu satir"><input type="checkbox" name="yatirim" value="${n}" checked /> <b>${kacis(yatirimMetni(y))}</b>${y.aciklama ? `<small>${kacis(y.aciklama)}</small>` : ""}</label>`).join("")}
            </fieldset>` : ""}
          </div>
          <div class="sinif-dugmeler">
            <button type="button" data-sinif="geri"${i === 0 ? " disabled" : ""}>← Önceki</button>
            <button type="button" data-sinif="ileri" class="birincil">${i === sorulu.length - 1 ? "Bitir" : "Kaydet ve sonraki →"}</button>
            ${sorulu.length > 1 ? `<button type="button" data-sinif="hepsi">Kalanları önerilerle kabul et</button>` : ""}
            <button type="button" data-sinif="vazgec">Vazgeç</button>
          </div>
        </div>`;
      // Kategori değişince seviye seçeneklerinin adları da değişir
      kok.querySelector<HTMLSelectElement>('[name="kategori"]')!.addEventListener("change", (e) => {
        const s = SEVIYE_ADLARI[(e.target as HTMLSelectElement).value];
        const etiket = kok.querySelector<HTMLElement>("[data-seviye]")!;
        etiket.hidden = !s;
        if (s) {
          etiket.firstChild!.textContent = s[0];
          kok.querySelectorAll<HTMLOptionElement>('[name="seviye"] option[value]:not([value=""])').forEach((op) => (op.textContent = s[Number(op.value)]));
        }
      });
      kok.querySelector<HTMLElement>('[name="kategori"], [name="ozet"]')?.focus();
    };
    const oku = () => {
      const o = sorulu[i];
      const deger = (ad: string) => kok.querySelector<HTMLInputElement>(`[name="${ad}"]`)!.value.trim();
      const alanlar = [...kok.querySelectorAll<HTMLInputElement>('[name="alanlar"]:checked')].map((x) => x.value).slice(0, 3);
      const kategori = deger("kategori");
      cevaplar[o.ad] = {
        kategori,
        alanlar: alanlar.length ? alanlar : ["genel"],
        seviye: SEVIYE_ADLARI[kategori] && deger("seviye") ? Number(deger("seviye")) : null,
        sehir: deger("sehir"),
        eposta: deger("eposta"),
        telefon: deger("telefon"),
        ozet: deger("ozet"),
        iliskiler: [...kok.querySelectorAll<HTMLInputElement>('[name="iliski"]:checked')].map((x) => o.oneri.iliskiler[Number(x.value)]),
        yatirimlar: [...kok.querySelectorAll<HTMLInputElement>('[name="yatirim"]:checked')].map((x) => o.oneri.yatirimlar[Number(x.value)]),
      };
    };
    kok.onclick = (e) => {
      const islem = (e.target as Element).closest<HTMLElement>("[data-sinif]")?.dataset.sinif;
      if (!islem) return;
      if (islem === "vazgec") {
        kok.innerHTML = "";
        return bitir(null);
      }
      oku();
      if (islem === "geri") i--;
      else if (islem === "ileri" && i < sorulu.length - 1) i++;
      else {
        if (islem === "hepsi") for (const o of sorulu) cevaplar[o.ad] ??= cevapOf(o.oneri);
        kok.innerHTML = "";
        kok.onclick = null;
        return bitir(cevaplar);
      }
      ciz();
    };
    ciz();
  });
}

function cevapOf(r: Siniflandirma): SiniflandirmaCevabi {
  return {
    kategori: r.kategori,
    alanlar: r.alanlar,
    seviye: r.seviye,
    sehir: r.sehir,
    eposta: r.eposta,
    telefon: r.telefon,
    ozet: r.ozet,
    iliskiler: r.iliskiler ?? [],
    yatirimlar: r.yatirimlar ?? [],
  };
}
