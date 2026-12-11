/*
  Ekip araçlarını (liste ve kurum sayfalarında ekip-panel.ts, haritada ekip-harita.ts) yalnızca
  bu tarayıcıda Supabase oturumu varsa yükler. Ziyaretçi supabase-js'i hiç indirmez; giriş /takip sayfasından yapılır ve
  oturum aynı alan adındaki bütün sayfalarda geçerlidir.
*/
function oturumVar(): boolean {
  const url = import.meta.env.PUBLIC_SUPABASE_URL as string | undefined;
  if (!url || !import.meta.env.PUBLIC_SUPABASE_ANON_KEY) return false;
  try {
    // supabase-js'in oturumu sakladığı varsayılan anahtar: sb-<proje>-auth-token
    const proje = new URL(url).hostname.split(".")[0];
    return localStorage.getItem(`sb-${proje}-auth-token`) !== null;
  } catch {
    return false;
  }
}

if (oturumVar()) {
  if (document.querySelector("[data-ekip-kayit]")) void import("./ekip-panel");
  if (document.querySelector("[data-ekip-harita]")) void import("./ekip-harita");
}
