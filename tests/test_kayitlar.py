"""Kişisel kayıtlar (kayitlar.py): iki kullanıcı birbirinin kaydını göremez/değiştiremez/silemez, aktarımda çift kayıt
olmaz, ZIP bütün kayıtları içerir, yeniden başlatmada veri kalır, bağlantı hatası "kaydedilemedi" olur.

Veritabanı testleri gerçek bir PostgreSQL'e karşı çalışır (Supabase da Postgres): PANEL_TEST_PG ortam değişkeni, yoksa
bu bilgisayardaki yerel test sunucusu (127.0.0.1:55432, süper kullanıcı postgres). Sunucu yoksa yalnızca onlar atlanır.
Uygulama tarafı, sitedeki gibi RLS'ye tabi panel_app rolüyle bağlanır."""
import io
import json
import os
import uuid
import zipfile
from pathlib import Path

import pandas as pd
import pytest

import kayitlar as K

KOK = Path(__file__).resolve().parent.parent
ADMIN = os.environ.get("PANEL_TEST_PG", "postgresql://postgres@127.0.0.1:55432/postgres")


def _admin(dbname=None):
    import psycopg
    url = ADMIN if dbname is None else ADMIN.rsplit("/", 1)[0] + "/" + dbname
    return psycopg.connect(url, autocommit=True, connect_timeout=3)


@pytest.fixture(scope="module")
def pg():
    """Boş bir test veritabanı + şema; dönüş: panel_app olarak bağlanma adresi."""
    psycopg = pytest.importorskip("psycopg")
    try:
        c = _admin()
    except psycopg.OperationalError:
        pytest.skip("test PostgreSQL sunucusu yok (PANEL_TEST_PG)")
    ad = "panel_test_" + uuid.uuid4().hex[:8]
    with c:
        if not c.execute("select 1 from pg_roles where rolname='panel_app'").fetchone():
            c.execute("create role panel_app login password 'yalnizca-yerel-test'")
        c.execute(f'create database "{ad}"')
    with _admin(ad) as c2:
        c2.execute((KOK / "kayit_semasi.sql").read_text(encoding="utf-8"))
    yield ADMIN.rsplit("/", 1)[0].replace("postgres@", "panel_app:yalnizca-yerel-test@", 1) + "/" + ad
    with _admin() as c:
        c.execute(f'drop database "{ad}" with (force)')


@pytest.fixture
def temiz(pg):
    with _admin(pg.rsplit("/", 1)[1]) as c:
        c.execute("truncate panel.kayit")
    return pg


A, B = "g:" + "a" * 40, "g:" + "b" * 40
PORTFOY = pd.DataFrame([{"sembol": "THYAO.IS", "adet": 100, "maliyet": 250.5, "hedef_pay": None, "para": "", "not": "uzun"},
                        {"sembol": "AAPL", "adet": 3, "maliyet": 180, "hedef_pay": 10, "para": "USD", "not": ""}])
TAKIP = pd.DataFrame([{"tarih": "2027-01-04", "sembol": "KCHOL.IS", "islem": "Al", "adet": 10, "fiyat": 180.2, "masraf": ""}])


# ---------------------------------------------------------------- iki kullanıcı (gerçek Postgres + RLS)
def test_iki_kullanici_birbirini_goremez(temiz):
    a, b = K.PgDepo(temiz, A), K.PgDepo(temiz, B)
    assert K.yaz("portfoy", PORTFOY, a) == 2
    K.yaz("takip", TAKIP, a)
    K.ayar_yaz("trader_ayar", {"sermaye": 250000}, a)
    assert K.oku("portfoy", b).empty and K.oku("takip", b).empty
    assert K.ayar_oku("trader_ayar", {"sermaye": 100000}, b) == {"sermaye": 100000}
    K.yaz("portfoy", PORTFOY.iloc[:1].assign(sembol="GARAN.IS"), b)
    assert list(K.oku("portfoy", a)["sembol"]) == ["THYAO.IS", "AAPL"]
    assert list(K.oku("portfoy", b)["sembol"]) == ["GARAN.IS"]
    zb = zipfile.ZipFile(io.BytesIO(K.disa_aktar(b)))
    assert "THYAO" not in zb.read("portfoy.csv").decode() and "KCHOL" not in zb.read("takip.csv").decode()


def test_baskasinin_kaydini_degistiremez_silemez(temiz):
    a, b = K.PgDepo(temiz, A), K.PgDepo(temiz, B)
    K.yaz("portfoy", PORTFOY, a)
    K.yaz("portfoy", PORTFOY.iloc[:1], b)            # B yalnızca kendi satırlarını siler/yazar
    assert len(K.oku("portfoy", a)) == 2
    assert K.hepsini_sil(b) == 1                      # B'nin "hepsini sil"i yalnızca kendi 1 satırı
    assert len(K.oku("portfoy", a)) == 2


def test_rls_kodu_atlasa_bile_veritabani_engeller(temiz):
    """Uygulama kodu yanlış kullanıcı filtresi yazsa bile RLS başka kullanıcının satırına izin vermez."""
    import psycopg
    from psycopg.types.json import Jsonb
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    with psycopg.connect(temiz, autocommit=True) as c:
        with c.transaction():
            c.execute("select set_config('app.kullanici', %s, true)", (B,))
            assert c.execute("select count(*) from panel.kayit").fetchone()[0] == 0          # filtresiz okuma
            assert c.execute("update panel.kayit set veri = '{}' where kullanici = %s", (A,)).rowcount == 0
            assert c.execute("delete from panel.kayit where kullanici = %s", (A,)).rowcount == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):                           # A adına ekleyemez
            with c.transaction():
                c.execute("select set_config('app.kullanici', %s, true)", (B,))
                c.execute("insert into panel.kayit values (%s, 'portfoy', 99, '', %s)", (A, Jsonb({"x": 1})))
        with c.transaction():                                                                  # kimliksiz: hiçbir şey
            assert c.execute("select count(*) from panel.kayit").fetchone()[0] == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):                             # başka tabloya yetki yok
            c.execute("create table panel.kacak (x int)")
    assert len(K.oku("portfoy", K.PgDepo(temiz, A))) == 2


def test_aktarimda_ayni_kayit_iki_kez_eklenmez(temiz):
    a = K.PgDepo(temiz, A)
    assert K.ice_aktar("takip", TAKIP, a) == 1
    assert K.ice_aktar("takip", TAKIP, a) == 0
    ayni_metin = TAKIP.astype(str).assign(adet="10.0", sembol="kchol.is")      # biçim farkı aynı kayıt sayılır
    assert K.ice_aktar("takip", ayni_metin, a) == 0
    assert K.ice_aktar("takip", TAKIP.assign(adet=20), a) == 1
    assert len(K.oku("takip", a)) == 2
    assert K.ice_aktar("trader_ayar", {"sermaye": 1}, a) == 1 and K.ice_aktar("trader_ayar", {"sermaye": 2}, a) == 0


def test_yeniden_baslatmada_veri_kalir(temiz):
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    K.ayar_yaz("trader_ayar", {"sermaye": 5}, K.PgDepo(temiz, A))
    yeni = K.PgDepo(temiz, A)                          # yeni oturum / yeniden başlamış uygulama: yeni bağlantı
    assert K.oku("portfoy", yeni).equals(K.df_satirlar(K.satirlar_df(PORTFOY, "portfoy"), "portfoy"))
    assert K.ayar_oku("trader_ayar", d=yeni) == {"sermaye": 5}


def test_zip_butun_kayitlari_icerir_ve_geri_aktarilir(temiz):
    a = K.PgDepo(temiz, A)
    K.yaz("portfoy", PORTFOY, a)
    K.yaz("takip", TAKIP, a)
    K.ayar_yaz("trader_ayar", {"sermaye": 7}, a)
    z = zipfile.ZipFile(io.BytesIO(K.disa_aktar(a)))
    assert set(z.namelist()) == {t["dosya"] for t in K.TURLER.values()}
    assert json.loads(z.read("trader_ayar.json")) == {"sermaye": 7}
    b = K.PgDepo(temiz, B)                             # ZIP'teki dosyalar olduğu gibi geri aktarılabilir
    for ad in z.namelist():
        tur, veri = K.dosya_oku(ad, z.read(ad))
        K.ice_aktar(tur, veri, b)
    assert K.oku("portfoy", b).equals(K.oku("portfoy", a)) and K.ayar_oku("trader_ayar", d=b) == {"sermaye": 7}


def test_baglanti_hatasi_kaydedilemedi_der_adres_gostermez():
    d = K.PgDepo("postgresql://panel_app:GIZLI-SIFRE@127.0.0.1:1/yok", A)
    with pytest.raises(K.KayitHatasi) as h:
        K.yaz("portfoy", PORTFOY, d)
    assert "GIZLI" not in str(h.value) and "127.0.0.1" not in str(h.value) and "GIZLI" not in repr(d)
    with pytest.raises(K.KayitHatasi):
        K.oku("portfoy", d)


def test_kimliksiz_depo_kurulamaz():
    for kim in (None, "", "x"):
        with pytest.raises(K.GirisGerekli):
            K.PgDepo("postgresql://x", kim)


# ---------------------------------------------------------------- çalışma biçimi
def test_mod_bilgisayarda_csv_sitede_veritabani_ya_da_kapali():
    assert K.mod({}) == "csv"
    assert K.mod({"auth": {"client_id": "x"}}) == "kapali"            # sitede ortak CSV'ye asla düşmez
    assert K.mod({"auth": {"client_id": "x"}, "kayit": {"db_url": "postgresql://..."}}) == "veritabani"


def test_sitede_girissiz_depo_yok(monkeypatch):
    monkeypatch.setattr(K, "kullanici_kimligi", lambda: None)
    s = {"auth": {"client_id": "x"}, "kayit": {"db_url": "postgresql://x"}}
    with pytest.raises(K.GirisGerekli):
        K.depo(s)
    with pytest.raises(K.KayitHatasi):
        K.depo({"auth": {"client_id": "x"}})


def test_kimlik_yalnizca_st_user_dan(monkeypatch):
    import streamlit as st

    class Kullanici(dict):
        is_logged_in = True
    monkeypatch.setattr(st, "user", Kullanici(sub="123", iss="https://accounts.google.com", email="a@b.c"))
    k1 = K.kullanici_kimligi()
    monkeypatch.setattr(st, "user", Kullanici(sub="123", iss="https://accounts.google.com", email="baska@b.c"))
    assert K.kullanici_kimligi() == k1 and k1.startswith("g:")            # e-posta değişse de aynı kişi
    monkeypatch.setattr(st, "user", Kullanici(sub="124", iss="https://accounts.google.com"))
    assert K.kullanici_kimligi() != k1
    import inspect
    kaynak = inspect.getsource(K)
    assert "query_params" not in kaynak and "session_state" not in kaynak   # adresten / ekrandan kimlik alınmaz


# ---------------------------------------------------------------- CSV (bilgisayar)
def test_csv_depo_eskisi_gibi(tmp_path):
    d = K.CsvDepo(tmp_path)
    K.yaz("portfoy", PORTFOY, d)
    assert (tmp_path / "portfoy.csv").read_text(encoding="utf-8-sig").splitlines()[0] == "sembol,adet,maliyet,hedef_pay,para,not"
    assert list(K.oku("portfoy", K.CsvDepo(tmp_path))["adet"]) == ["100", "3"]
    assert K.ice_aktar("portfoy", PORTFOY, d) == 0
    K.ayar_yaz("trader_ayar", {"sermaye": 3}, d)
    assert json.loads((tmp_path / "trader_ayar.json").read_text(encoding="utf-8")) == {"sermaye": 3}
    assert K.hepsini_sil(d) == 2 and not (tmp_path / "portfoy.csv").exists()
    assert len(list((tmp_path / "yedek").glob("silinen_*/portfoy.csv"))) == 1      # bilgisayarda silinmez, taşınır


def test_csv_mevcut_dosyalar_okunur(tmp_path):
    (tmp_path / "islem_gunlugu.csv").write_text("tarih,sembol,yon,giris,stop\n01.12.2026,THYAO.IS,long,250,240\n",
                                                encoding="utf-8-sig")
    df = K.oku("islem_gunlugu", K.CsvDepo(tmp_path))
    assert list(df.columns) == K.TURLER["islem_gunlugu"]["kolon"] and df.loc[0, "stop"] == "240" and df.loc[0, "cikis"] == ""


def test_dosya_adi_tanima():
    assert K.tur_bul("C:/x/takip.csv") == "takip" and K.tur_bul("baska.csv") is None
    with pytest.raises(ValueError):
        K.dosya_oku("tahmin_defteri.csv", b"a,b\n")


def test_bulutta_ayarsizken_csvye_dusmez(monkeypatch):
    """Secrets girilmeden önce bile sitede kayıt ortak diske yazılmaz."""
    assert K.mod({}, kok="/mount/src/borsa") == "kapali"
    assert K.mod({"auth": {"client_id": "x"}}, kok="/mount/src/borsa") == "kapali"
    assert K.mod({}, kok="C:/Users/biri/panel") == "csv"
    monkeypatch.setattr(K, "bulutta", lambda kok=None: True)
    with pytest.raises(K.KayitHatasi):
        K.depo({})                                   # sitede ayarsız: CsvDepo değil, "kaydedilemedi"
