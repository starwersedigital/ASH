// İletişim Excel'ini (3 sayfa) takip terminalinin Supabase tablosuna aktaran SQL'i üretir.
//
//   node scripts/takip-ice-aktar.mjs "<Excel yolu>" <çıktı.sql>
//
// Çıktıyı Supabase → SQL Editor'a yapıştırıp çalıştırın. Dosya e-posta adresleri içerir:
// proje klasörünün dışına yazın ya da işiniz bitince silin (takip-veri*.sql git'e girmez).
// Yeniden çalıştırmak güvenlidir: mevcut firmaların durum, sorumlu ve notlarına dokunmaz;
// yalnızca Excel'den gelen bilgileri (faaliyet, e-posta, şehir…) günceller ve yeni firmaları ekler.
import { writeFileSync } from "node:fs";
import ExcelJS from "exceljs";

const [excelYolu, ciktiYolu] = process.argv.slice(2);
if (!excelYolu || !ciktiYolu) {
  console.error('Kullanım: node scripts/takip-ice-aktar.mjs "<Excel yolu>" <çıktı.sql>');
  process.exit(1);
}

// Hücre değeri düz metin, zengin metin ya da (içinde zengin metin olabilen) bağlantı olabilir.
const metin = (v) => {
  if (v == null) return "";
  if (typeof v !== "object") return String(v);
  if (v.richText) return v.richText.map((r) => r.text).join("");
  return metin(v.text ?? v.result ?? v.hyperlink);
};
const temiz = (s) => metin(s).replace(/\s+/g, " ").trim();
const EPOSTA = /[\w.+-]+@[\w-]+(\.[\w-]+)+/;
const evet = (v) => v === true;
const durum = (mail, donus) => (evet(mail) && evet(donus) ? "donus_oldu" : evet(mail) ? "mail_atildi" : "gecilecek");
/** "Anahtar: değer | Web: x | İstanbul, Turkey" biçimindeki ek bilgi parçaları */
const parcalar = (s) => temiz(s).split("|").map((p) => p.trim()).filter(Boolean);

const wb = new ExcelJS.Workbook();
await wb.xlsx.readFile(excelYolu);
const sayfa = (onEk) => {
  const ws = wb.worksheets.find((w) => w.name.toLocaleLowerCase("tr").startsWith(onEk));
  if (!ws) throw new Error(`"${onEk}…" ile başlayan sayfa bulunamadı.`);
  const satirlar = [];
  ws.eachRow((row) => satirlar.push(row.values.slice(1)));
  return satirlar;
};

const firmalar = [];

// Sanayi Kuruluşları: No | Firma | Faaliyet alanı | E-posta (kaynak) | Mail Atıldı Mı? | Dönüş Oldu Mu? | Ek Bilgi
for (const v of sayfa("sanayi")) {
  if (typeof v[0] !== "number" || !temiz(v[1])) continue;
  const ham = temiz(v[3]);
  const kaynak = ham.match(/\(([^)]+)\)\s*$/)?.[1];
  firmalar.push({
    liste: "sanayi",
    ad: temiz(v[1]),
    faaliyet: temiz(v[2]),
    eposta: ham.match(EPOSTA)?.[0] ?? "",
    ek_bilgi: [temiz(v[6]), kaynak && `Kaynak: ${kaynak}`].filter(Boolean).join(" · "),
    durum: durum(v[4], v[5]),
  });
}

// COP31: No | Firma | Faaliyet | (tekrar) | — | Mail Atıldı Mı? | Dönüş Oldu Mu? | "Çözüm alanı: … | Web: …"
for (const v of sayfa("cop31")) {
  if (typeof v[0] !== "number" || !temiz(v[1])) continue;
  const p = parcalar(v[7]);
  firmalar.push({
    liste: "cop31",
    ad: temiz(v[1]),
    faaliyet: temiz(v[2]),
    cozum_alani: p.find((x) => x.startsWith("Çözüm alanı:"))?.replace("Çözüm alanı:", "").trim() ?? "",
    web: p.find((x) => x.startsWith("Web:"))?.replace("Web:", "").trim() ?? "",
    durum: durum(v[5], v[6]),
  });
}

// TrueZero: Firma | Açıklama | "e-posta (Kişi, Unvan)" | (tekrar) | Mail | Dönüş | "Başvuru durumu: … | Şehir, Turkey | Web: …" | … | ÇIKTI
for (const v of sayfa("truezero")) {
  const ad = temiz(v[0]);
  if (!ad || typeof v[4] !== "boolean") continue;
  const iletisim = temiz(v[2]);
  const p = parcalar(v[6]);
  firmalar.push({
    liste: "truezero",
    ad,
    faaliyet: temiz(v[1]),
    eposta: iletisim.match(EPOSTA)?.[0] ?? "",
    kisi: iletisim.match(/\(([^)]+)\)/)?.[1] ?? "",
    sehir: p.find((x) => /,\s*Turkey$/i.test(x))?.replace(/,\s*Turkey$/i, "") ?? "",
    web: p.find((x) => x.startsWith("Web:"))?.replace("Web:", "").trim() ?? "",
    ek_bilgi: [p.find((x) => x.startsWith("Başvuru durumu:")), p.includes("Bireysel başvuru") && "Bireysel başvuru", temiz(v[11]) && `Çıktı: ${temiz(v[11])}`]
      .filter(Boolean)
      .join(" · "),
    durum: durum(v[4], v[5]),
  });
}

// Aynı sayfada aynı ad iki kez geçerse tek satırda birleştir (ON CONFLICT aynı satırı iki kez güncelleyemez).
const tekil = new Map();
for (const f of firmalar) {
  const anahtar = `${f.liste}\u0000${f.ad}`;
  const onceki = tekil.get(anahtar);
  tekil.set(anahtar, onceki ? { ...onceki, ...Object.fromEntries(Object.entries(f).filter(([, d]) => d)) } : f);
}

const ALANLAR = ["liste", "ad", "faaliyet", "cozum_alani", "eposta", "kisi", "sehir", "web", "ek_bilgi", "durum"];
const GUNCELLENEN = ALANLAR.filter((a) => !["liste", "ad", "durum"].includes(a));
const sql = (s) => (s ? `'${String(s).replace(/'/g, "''")}'` : "null");
const degerler = [...tekil.values()].map((f) => `  (${ALANLAR.map((a) => sql(f[a])).join(", ")})`);

writeFileSync(
  ciktiYolu,
  `-- ${new Date().toISOString()} · ${degerler.length} firma · kaynak: ${excelYolu.replace(/^.*[\\/]/, "")}\n` +
    `insert into public.firmalar (${ALANLAR.join(", ")}) values\n${degerler.join(",\n")}\n` +
    `on conflict (liste, ad) do update set\n` +
    GUNCELLENEN.map((a) => `  ${a} = coalesce(excluded.${a}, public.firmalar.${a})`).join(",\n") +
    ";\n",
);
const say = (l) => [...tekil.values()].filter((f) => f.liste === l).length;
console.log(`${degerler.length} firma yazıldı → ${ciktiYolu} (sanayi ${say("sanayi")}, cop31 ${say("cop31")}, truezero ${say("truezero")})`);
