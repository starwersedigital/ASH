-- Takip terminali şeması (Supabase → SQL Editor'da bir kez çalıştırılır).
-- Firma ve iletişim verisi yalnızca burada durur; statik siteye hiç girmez.
-- Erişim: yalnızca `ekip` tablosundaki e-postayla giriş yapan kullanıcılar okuyup yazabilir.

-- Ekip üyeleri: giriş yapabilecek e-postalar (küçük harf).
create table if not exists public.ekip (
  eposta text primary key check (eposta = lower(eposta)),
  ad text
);

create table if not exists public.firmalar (
  id bigint generated always as identity primary key,
  -- Excel'deki sayfa: sanayi = Sanayi Kuruluşları, cop31 = COP31'e katılanlar, truezero = TrueZero'ya katılanlar
  liste text not null check (liste in ('sanayi', 'cop31', 'truezero')),
  ad text not null,
  faaliyet text,
  cozum_alani text,
  eposta text,
  kisi text,
  sehir text,
  web text,
  ek_bilgi text,
  durum text not null default 'gecilecek'
    check (durum in ('gecilecek', 'mail_atildi', 'donus_oldu', 'gorusuldu', 'ilgilenmiyor')),
  sorumlu text,
  guncelleyen text,
  guncellendi timestamptz not null default now(),
  unique (liste, ad)
);

create table if not exists public.notlar (
  id bigint generated always as identity primary key,
  firma_id bigint not null references public.firmalar (id) on delete cascade,
  yazar text not null default lower(auth.jwt() ->> 'email'),
  metin text not null check (length(trim(metin)) > 0),
  olusturuldu timestamptz not null default now()
);
create index if not exists notlar_firma_idx on public.notlar (firma_id, olusturuldu desc);

-- Oturumdaki kullanıcı ekipte mi? (security definer: ekip tablosunu RLS'ye takılmadan okur)
create or replace function public.ekipte() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.ekip where eposta = lower(auth.jwt() ->> 'email'));
$$;

-- Her güncellemede kimin, ne zaman değiştirdiğini kaydet.
create or replace function public.firma_guncellendi() returns trigger
language plpgsql as $$
begin
  new.guncellendi := now();
  new.guncelleyen := coalesce(lower(auth.jwt() ->> 'email'), new.guncelleyen);
  return new;
end;
$$;
drop trigger if exists firma_guncellendi on public.firmalar;
create trigger firma_guncellendi before update on public.firmalar
  for each row execute function public.firma_guncellendi();

alter table public.ekip enable row level security;
alter table public.firmalar enable row level security;
alter table public.notlar enable row level security;

drop policy if exists "ekip okur" on public.ekip;
create policy "ekip okur" on public.ekip for select to authenticated using (public.ekipte());

drop policy if exists "ekip okur" on public.firmalar;
drop policy if exists "ekip ekler" on public.firmalar;
drop policy if exists "ekip günceller" on public.firmalar;
create policy "ekip okur" on public.firmalar for select to authenticated using (public.ekipte());
create policy "ekip ekler" on public.firmalar for insert to authenticated with check (public.ekipte());
create policy "ekip günceller" on public.firmalar for update to authenticated using (public.ekipte()) with check (public.ekipte());

drop policy if exists "ekip okur" on public.notlar;
drop policy if exists "ekip yazar" on public.notlar;
drop policy if exists "yazan siler" on public.notlar;
create policy "ekip okur" on public.notlar for select to authenticated using (public.ekipte());
create policy "ekip yazar" on public.notlar for insert to authenticated
  with check (public.ekipte() and yazar = lower(auth.jwt() ->> 'email'));
create policy "yazan siler" on public.notlar for delete to authenticated
  using (public.ekipte() and yazar = lower(auth.jwt() ->> 'email'));

-- Canlı güncelleme: bir kişi işaretleyince diğerlerinin ekranı da değişsin.
do $$
begin
  alter publication supabase_realtime add table public.firmalar;
exception when duplicate_object then null;
end $$;
do $$
begin
  alter publication supabase_realtime add table public.notlar;
exception when duplicate_object then null;
end $$;

-- Sitedeki kayıtların (kurumlar, akademisyenler) ekip takibi. Liste sayfalarında giriş yapan ekip üyesine görünür.
-- `kayit` sitedeki kalıcı kimliktir: "aktor:<dosya adı>" ya da "akademisyen:<kimlik>" (GELISTIRME.md 3.3).
-- Satır yalnızca ilk değişiklikte açılır; satırı olmayan kayıt "İletişime geçilecek" sayılır.
create table if not exists public.kayit_takip (
  kayit text primary key,
  durum text not null default 'gecilecek'
    check (durum in ('gecilecek', 'mail_atildi', 'donus_oldu', 'gorusuldu', 'ilgilenmiyor')),
  sorumlu text,
  guncelleyen text,
  guncellendi timestamptz not null default now()
);

create table if not exists public.kayit_notlari (
  id bigint generated always as identity primary key,
  kayit text not null,
  yazar text not null default lower(auth.jwt() ->> 'email'),
  metin text not null check (length(trim(metin)) > 0),
  olusturuldu timestamptz not null default now()
);
create index if not exists kayit_notlari_kayit_idx on public.kayit_notlari (kayit, olusturuldu desc);

-- Aynı tetikleyici işlevi: ekleme ve güncellemede kimin, ne zaman değiştirdiği yazılır.
drop trigger if exists kayit_takip_guncellendi on public.kayit_takip;
create trigger kayit_takip_guncellendi before insert or update on public.kayit_takip
  for each row execute function public.firma_guncellendi();

alter table public.kayit_takip enable row level security;
alter table public.kayit_notlari enable row level security;

drop policy if exists "ekip okur" on public.kayit_takip;
drop policy if exists "ekip ekler" on public.kayit_takip;
drop policy if exists "ekip günceller" on public.kayit_takip;
create policy "ekip okur" on public.kayit_takip for select to authenticated using (public.ekipte());
create policy "ekip ekler" on public.kayit_takip for insert to authenticated with check (public.ekipte());
create policy "ekip günceller" on public.kayit_takip for update to authenticated using (public.ekipte()) with check (public.ekipte());

drop policy if exists "ekip okur" on public.kayit_notlari;
drop policy if exists "ekip yazar" on public.kayit_notlari;
drop policy if exists "yazan siler" on public.kayit_notlari;
create policy "ekip okur" on public.kayit_notlari for select to authenticated using (public.ekipte());
create policy "ekip yazar" on public.kayit_notlari for insert to authenticated
  with check (public.ekipte() and yazar = lower(auth.jwt() ->> 'email'));
create policy "yazan siler" on public.kayit_notlari for delete to authenticated
  using (public.ekipte() and yazar = lower(auth.jwt() ->> 'email'));

do $$
begin
  alter publication supabase_realtime add table public.kayit_takip;
exception when duplicate_object then null;
end $$;
do $$
begin
  alter publication supabase_realtime add table public.kayit_notlari;
exception when duplicate_object then null;
end $$;

-- ---------------------------------------------------------------------------
-- Sonraki adım: ne zaman, ne yapılacak (ör. "12 Ocak'ta tekrar ara").
alter table public.firmalar add column if not exists sonraki_adim text;
alter table public.firmalar add column if not exists sonraki_tarih date;
alter table public.kayit_takip add column if not exists sonraki_adim text;
alter table public.kayit_takip add column if not exists sonraki_tarih date;

-- Etiketler: ekibin serbestçe eklediği sınıflandırma (ör. cop31, truezero, yatirimci). Küçük harf, boşluksuz.
-- Yeni etiket için şema ya da kod değişmez; ekranlardaki süzme çipleri kullanılan etiketlerden oluşur.
alter table public.firmalar add column if not exists etiketler text[] not null default '{}';
alter table public.kayit_takip add column if not exists etiketler text[] not null default '{}';

-- ---------------------------------------------------------------------------
-- Eşleştirme: Excel'deki firma sitedeki bir kayda bağlanır (firmalar.kayit = kayit_takip.kayit).
-- Bağlı firma ile site kaydı aynı durumu, sorumluyu ve sonraki adımı paylaşır; biri değişince
-- diğeri de değişir. Notlar ayrı tablolarda kalır, ekranlarda birlikte gösterilir.
alter table public.firmalar add column if not exists kayit text;
create index if not exists firmalar_kayit_idx on public.firmalar (kayit);

-- Firma değişince site kaydına yansıt. Yeni eşleşmede site kaydının takibi zaten varsa firma onu alır.
-- pg_trigger_depth() > 1: karşı tetikleyicinin yaptığı kopyalama tekrar yansıtılmaz (döngü olmaz).
create or replace function public.firmadan_kayda() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  k public.kayit_takip;
begin
  if new.kayit is null or pg_trigger_depth() > 1 then return null; end if;
  select * into k from public.kayit_takip where kayit = new.kayit;
  if found and tg_op = 'UPDATE' and new.kayit is distinct from old.kayit then
    update public.firmalar
      set durum = k.durum, sorumlu = coalesce(k.sorumlu, new.sorumlu),
          sonraki_adim = coalesce(k.sonraki_adim, new.sonraki_adim),
          sonraki_tarih = coalesce(k.sonraki_tarih, new.sonraki_tarih),
          etiketler = array(select distinct e from unnest(k.etiketler || new.etiketler) as e order by e)
      where id = new.id;
    -- Birleşen değerler (site kaydında boş olup firmada dolu olanlar, iki tarafın etiketleri) site kaydına da yazılır
    update public.kayit_takip
      set sorumlu = coalesce(k.sorumlu, new.sorumlu),
          sonraki_adim = coalesce(k.sonraki_adim, new.sonraki_adim),
          sonraki_tarih = coalesce(k.sonraki_tarih, new.sonraki_tarih),
          etiketler = array(select distinct e from unnest(k.etiketler || new.etiketler) as e order by e)
      where kayit = new.kayit;
  else
    insert into public.kayit_takip (kayit, durum, sorumlu, sonraki_adim, sonraki_tarih, etiketler)
      values (new.kayit, new.durum, new.sorumlu, new.sonraki_adim, new.sonraki_tarih, new.etiketler)
      on conflict (kayit) do update
        set durum = excluded.durum, sorumlu = excluded.sorumlu,
            sonraki_adim = excluded.sonraki_adim, sonraki_tarih = excluded.sonraki_tarih, etiketler = excluded.etiketler;
    -- Aynı kayda bağlı diğer firmalar (iç içe çağrıda kayittan_firmaya çalışmadığı için burada)
    update public.firmalar
      set durum = new.durum, sorumlu = new.sorumlu, sonraki_adim = new.sonraki_adim, sonraki_tarih = new.sonraki_tarih, etiketler = new.etiketler
      where kayit = new.kayit and id <> new.id
        and (durum, sorumlu, sonraki_adim, sonraki_tarih, etiketler)
          is distinct from (new.durum, new.sorumlu, new.sonraki_adim, new.sonraki_tarih, new.etiketler);
  end if;
  return null;
end;
$$;
drop trigger if exists firmadan_kayda on public.firmalar;
create trigger firmadan_kayda after insert or update of durum, sorumlu, sonraki_adim, sonraki_tarih, etiketler, kayit on public.firmalar
  for each row execute function public.firmadan_kayda();

-- Site kaydı değişince ona bağlı bütün firmalara (ör. aynı şirket hem Sanayi hem COP31 listesinde) yansıt.
create or replace function public.kayittan_firmaya() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if pg_trigger_depth() > 1 then return null; end if;
  update public.firmalar
    set durum = new.durum, sorumlu = new.sorumlu, sonraki_adim = new.sonraki_adim, sonraki_tarih = new.sonraki_tarih, etiketler = new.etiketler
    where kayit = new.kayit
      and (durum, sorumlu, sonraki_adim, sonraki_tarih, etiketler)
        is distinct from (new.durum, new.sorumlu, new.sonraki_adim, new.sonraki_tarih, new.etiketler);
  return null;
end;
$$;
drop trigger if exists kayittan_firmaya on public.kayit_takip;
create trigger kayittan_firmaya after insert or update on public.kayit_takip
  for each row execute function public.kayittan_firmaya();

-- ---------------------------------------------------------------------------
-- Geçmiş: durum, sorumlu, sonraki adım ve eşleştirme değişikliklerinin kaydı (kim, ne zaman, eski → yeni).
-- `kayit`: site kaydı için "aktor:<id>" / "akademisyen:<id>", Excel firması için "firma:<id>".
create table if not exists public.takip_gecmisi (
  id bigint generated always as identity primary key,
  kayit text not null,
  alan text not null,
  eski text,
  yeni text,
  kim text,
  zaman timestamptz not null default now()
);
create index if not exists takip_gecmisi_kayit_idx on public.takip_gecmisi (kayit, zaman desc);

-- Yalnızca kullanıcının yaptığı değişiklik yazılır; eşleştirmenin kopyaladığı (iç içe) değişiklik yazılmaz.
-- Firmalarda yalnızca güncellemeler yazılır (Excel aktarımındaki eklemeler geçmişi doldurmasın).
create or replace function public.gecmise_yaz() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  yeni_j jsonb := to_jsonb(new);
  eski_j jsonb := case when tg_op = 'UPDATE' then to_jsonb(old) else '{"durum": "gecilecek", "etiketler": []}'::jsonb end;
  alanlar text[] := array['durum', 'sorumlu', 'sonraki_adim', 'sonraki_tarih', 'etiketler'];
  anahtar text;
  a text;
begin
  if pg_trigger_depth() > 1 then return null; end if;
  if tg_table_name = 'firmalar' then
    anahtar := 'firma:' || (yeni_j ->> 'id');
    alanlar := alanlar || 'kayit'::text;
  else
    anahtar := yeni_j ->> 'kayit';
  end if;
  foreach a in array alanlar loop
    if (eski_j ->> a) is distinct from (yeni_j ->> a) then
      insert into public.takip_gecmisi (kayit, alan, eski, yeni, kim)
        values (anahtar, a, eski_j ->> a, yeni_j ->> a, lower(auth.jwt() ->> 'email'));
    end if;
  end loop;
  return null;
end;
$$;
drop trigger if exists gecmise_yaz on public.kayit_takip;
create trigger gecmise_yaz after insert or update on public.kayit_takip
  for each row execute function public.gecmise_yaz();
drop trigger if exists gecmise_yaz on public.firmalar;
create trigger gecmise_yaz after update on public.firmalar
  for each row execute function public.gecmise_yaz();

alter table public.takip_gecmisi enable row level security;
drop policy if exists "ekip okur" on public.takip_gecmisi;
create policy "ekip okur" on public.takip_gecmisi for select to authenticated using (public.ekipte());

do $$
begin
  alter publication supabase_realtime add table public.takip_gecmisi;
exception when duplicate_object then null;
end $$;

-- Ekip üyelerini ekleyin (örnek; kendi adreslerinizle değiştirin):
-- insert into public.ekip (eposta, ad) values ('ad.soyad@ornek.com', 'Ad Soyad');
