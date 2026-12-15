/*
  Ekip araçlarını (liste ve kurum sayfalarında ekip-panel.ts, haritada ekip-harita.ts) yalnızca bu tarayıcıda
  ekip oturumu varsa yükler. Ziyaretçi bu kodları hiç indirmez. Giriş /takip sayfasından yapılır; Django
  giriş yapana bir ipucu çerezi bırakır (asıl yetki kontrolü sunucudadır).
*/
import { ekipOturumuOlabilir } from "./api";

if (ekipOturumuOlabilir()) {
  if (document.querySelector("[data-ekip-kayit]")) void import("./ekip-panel");
  if (document.querySelector("[data-ekip-harita]")) void import("./ekip-harita");
  // İletişim bilgileri (e-posta, telefon) yalnızca ekipte: harita paneli dinamik dolduğu için haritada da yüklenir
  if (document.querySelector("[data-iletisim], [data-harita]")) void import("./ekip-iletisim");
}
