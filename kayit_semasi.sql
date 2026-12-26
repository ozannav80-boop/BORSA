-- Yatırım paneli: kişisel kayıtlar (Supabase → SQL Editor'de bir kez çalıştırılır; tekrar çalıştırmak zararsızdır).
-- Bu dosyada şifre YOK. panel_app rolünün şifresini SQL Editor'de ayrıca ve yalnızca orada yazarsın (DEVAM.md, kurulum).
--
-- Güvenlik:
--   * Tablo "panel" şemasında: Supabase'in Data API'si (anon / authenticated anahtarları) bu şemaya ulaşamaz.
--   * Uygulama yalnızca panel_app rolüyle bağlanır: süper kullanıcı değil, RLS'yi atlayamaz, yalnızca bu tabloya yetkili.
--   * RLS (FORCE dahil): her satır yalnızca bağlantıya o işlemde verilen kimlik (app.kullanici) ile görülür, eklenir,
--     değiştirilir, silinir. Kimlik verilmemişse hiçbir satır görünmez.

create schema if not exists panel;

create table if not exists panel.kayit (
    kullanici   text        not null check (length(kullanici) >= 4),
    tur         text        not null check (tur in ('portfoy', 'takip', 'islem_gunlugu', 'sanal_islemler',
                                                    'gercek_islemler', 'analist_cagrilari', 'trader_ayar', 'favori')),
    sira        integer     not null,
    satir_ozet  text        not null,
    veri        jsonb       not null,
    guncelleme  timestamptz not null default now(),
    primary key (kullanici, tur, sira)
);

-- 27.12.2026: önceden kurulmuş tabloya "favori" türü eklenir (kayıtlara dokunmaz)
alter table panel.kayit drop constraint if exists kayit_tur_check;
alter table panel.kayit add constraint kayit_tur_check check (tur in ('portfoy', 'takip', 'islem_gunlugu', 'sanal_islemler',
                                                    'gercek_islemler', 'analist_cagrilari', 'trader_ayar', 'favori'));

alter table panel.kayit enable row level security;
alter table panel.kayit force row level security;

revoke all on schema panel from public;
revoke all on panel.kayit from public;
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'anon') then
        execute 'revoke all on schema panel from anon, authenticated';
        execute 'revoke all on panel.kayit from anon, authenticated';
    end if;
    if exists (select 1 from pg_roles where rolname = 'panel_app') then
        execute 'grant usage on schema panel to panel_app';
        execute 'grant select, insert, update, delete on panel.kayit to panel_app';
    end if;
end $$;

drop policy if exists kendi_kayitlari on panel.kayit;
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'panel_app') then
        execute $p$
            create policy kendi_kayitlari on panel.kayit for all to panel_app
            using (kullanici = current_setting('app.kullanici', true))
            with check (kullanici = current_setting('app.kullanici', true))
        $p$;
    end if;
end $$;
