/*
  Haritanın şehir kapsamları. Her kaydın `kapsamlar` alanı bu değerlerden birini ya da birkaçını alır;
  harita sayfaları, şehir çipleri ve menü bu listeden çizilir.

  "turkiye": listedeki şehirler dışındaki iller (Türkiye haritası). Ülke çapındaki kayıtlar
  (ör. etkinlik uygulamaları) bütün kapsamları birlikte alır.

  Yeni bir şehir: buraya ekleyin, i18n'e adını ve sayfa metinlerini yazın, src/pages/[...dil]/<şehir>.astro
  sayfasını açın, o şehrin kayıtlarının kapsamını değiştirin. Bileşenler değişmez.
  Bağımlılığı yoktur; içerik şeması (content.config.ts) da buradan okur. Adresi: yol.ts → bolgeYolu.
*/

export const BOLGELER = ["ankara", "istanbul", "izmir", "turkiye"] as const;
export type Bolge = (typeof BOLGELER)[number];
