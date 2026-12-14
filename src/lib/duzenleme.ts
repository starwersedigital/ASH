/** Düzenlemeler ve yasalar bölümünün sabitleri (şema: content.config.ts → duzenlemeler). */
export const DUZENLEME_KAPSAMLARI = ["turkiye", "ab", "uluslararasi", "diger"] as const;
export type DuzenlemeKapsami = (typeof DUZENLEME_KAPSAMLARI)[number];
export const DUZENLEME_TURLERI = ["kanun", "yonetmelik", "strateji", "anlasma", "ab-tuzugu", "ab-direktifi", "standart"] as const;
export type DuzenlemeTuru = (typeof DUZENLEME_TURLERI)[number];
export const DUZENLEME_DURUMLARI = ["yururlukte", "gecis", "muzakere"] as const;
