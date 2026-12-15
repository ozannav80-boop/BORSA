"""Sitedeki kişisel ekranlar (AppTest): girişsiz ziyaretçi kayıt göremez/ekleyemez; iki kullanıcı kendi kaydını görür;
bağlantı hatasında "okunamadı / kaydedilemedi" yazar, kaydedilmiş gibi göstermez; Verilerim silme akışı; depoda gizli
bilgi yok. Giriş (st.login) taklit edilir: kimlik yalnızca kayitlar.kullanici_kimligi'nden gelir."""
import re
import subprocess
from pathlib import Path

import pandas as pd
import pytest

import kayitlar as K
from test_kayitlar import A, B, PORTFOY, pg, temiz  # noqa: F401  (aynı gerçek Postgres test veritabanı)

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _geri_al():
    """AppTest betikleri modülleri yerinde değiştirir; her testten sonra eski hâline döner (diğer testler etkilenmesin)."""
    import yatirim_paneli as P
    eski = {ad: getattr(K, ad) for ad in ("_secrets", "kullanici_kimligi", "giris_var_mi")}
    eski_fiyat = P.a3_fiyat_gecmisi
    yield
    for ad, v in eski.items():
        setattr(K, ad, v)
    P.a3_fiyat_gecmisi = eski_fiyat


def _ekran(ayar, ekran):
    """ayar: {"db_url", "kimlik"} (testten değiştirilebilir sözlük). ekran: panelin fonksiyon adı."""
    import pandas as pd

    import yatirim_paneli as P
    s = {"auth": {"client_id": "test"}}
    if ayar.get("db_url"):
        s["kayit"] = {"db_url": ayar["db_url"]}
    P._kayit._secrets = lambda: s
    P._kayit.kullanici_kimligi = lambda: ayar.get("kimlik")
    P._kayit.giris_var_mi = lambda: bool(ayar.get("kimlik"))
    P.a3_fiyat_gecmisi = lambda sem, per="2y": pd.DataFrame()      # ağa çıkma
    P.oturum_cubugu()
    getattr(P, ekran)()


def _calistir(ayar, ekran):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_ekran, args=(ayar, ekran), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    return at


def _metin(at):
    return " ".join(x.value for kind in ("info", "error", "success", "warning", "caption", "markdown")
                    for x in at.get(kind) if isinstance(getattr(x, "value", None), str))


@pytest.mark.parametrize("ekran", ["a3_portfoy_goster", "gunluk_goster", "takip_goster", "verilerim_goster"])
def test_girissiz_kayit_goremez_ekleyemez(temiz, ekran):
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    K.yaz("islem_gunlugu", pd.DataFrame([{"tarih": "01.12.2026", "sembol": "GIZLI.IS"}]), K.PgDepo(temiz, A))
    at = _calistir({"db_url": temiz, "kimlik": None}, ekran)
    assert "giriş yap" in _metin(at).lower()
    assert len(at.get("arrow_data_frame")) == 0 and not at.get("data_editor")      # tablo yok
    assert not any(b.label in ("Kaydet", "Günlüğü kaydet", "Verilerimi sil") for b in at.button)
    assert "THYAO" not in _metin(at) and "GIZLI" not in _metin(at)
    assert any(b.label == "Giriş yap" for b in at.button)


def test_iki_kullanici_ekranda_yalnizca_kendini_gorur(temiz):
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    K.yaz("portfoy", PORTFOY.iloc[:1].assign(sembol="GARAN.IS"), K.PgDepo(temiz, B))
    at_b = _calistir({"db_url": temiz, "kimlik": B}, "a3_portfoy_goster")
    tablo = at_b.session_state["a3_pf_taban"]
    assert list(tablo["sembol"]) == ["GARAN.IS"]
    at_a = _calistir({"db_url": temiz, "kimlik": A}, "a3_portfoy_goster")
    assert list(at_a.session_state["a3_pf_taban"]["sembol"]) == ["THYAO.IS", "AAPL"]


def test_kaydet_yeniden_baslatmada_kalir(temiz):
    ayar = {"db_url": temiz, "kimlik": A}
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    at = _calistir(ayar, "a3_portfoy_goster")
    [b for b in at.button if b.label == "Kaydet"][0].click().run()          # ekrandan kaydet (aynı tablo)
    assert any(x.value == "Kaydedildi." for x in at.success)
    assert not any("Kaydedilemedi" in x.value for x in at.error)     # (fiyat hatası: testte ağ kapalı)
    at2 = _calistir(ayar, "a3_portfoy_goster")                  # yeni oturum (uygulama yeniden başladı)
    assert list(at2.session_state["a3_pf_taban"]["sembol"]) == ["THYAO.IS", "AAPL"]
    assert list(at2.session_state["a3_pf_taban"]["adet"]) == [100.0, 3.0]


def test_baglanti_hatasi_okunamadi_tablo_gostermez():
    at = _calistir({"db_url": "postgresql://panel_app:x@127.0.0.1:1/yok", "kimlik": A}, "a3_portfoy_goster")
    assert "okunamadı" in _metin(at)
    assert "a3_pf_taban" not in at.session_state and not any(b.label == "Kaydet" for b in at.button)


def test_kayit_sirasinda_baglanti_koparsa_kaydedilemedi_der(temiz):
    ayar = {"db_url": temiz, "kimlik": A}
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_ekran, args=(ayar, "a3_portfoy_goster"), default_timeout=120)
    at.run()
    ayar["db_url"] = "postgresql://panel_app:x@127.0.0.1:1/yok"   # veritabanı düştü
    [b for b in at.button if b.label == "Kaydet"][0].click().run()
    assert not at.exception
    assert any("Kaydedilemedi" in e.value for e in at.error) and not at.success
    assert len(K.oku("portfoy", K.PgDepo(temiz, A))) == 2         # eski kayıt yerinde


def test_verilerimi_sil_onaysiz_calismaz_onayla_yalnizca_kendini_siler(temiz):
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, A))
    K.yaz("portfoy", PORTFOY, K.PgDepo(temiz, B))
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_ekran, args=({"db_url": temiz, "kimlik": B}, "verilerim_goster"), default_timeout=120)
    at.run()
    assert at.button(key="verilerim_sil").disabled
    at.checkbox(key="verilerim_sil_onay").check().run()
    assert at.button(key="verilerim_sil").disabled                 # SİL yazılmadan olmaz
    at.text_input(key="verilerim_sil_yazi").input("SİL").run()
    at.button(key="verilerim_sil").click().run()
    assert any("Silindi" in x.value for x in at.success)
    assert K.oku("portfoy", K.PgDepo(temiz, B)).empty and len(K.oku("portfoy", K.PgDepo(temiz, A))) == 2


def test_sitede_veritabani_yoksa_kayit_kapali_csvye_dusmez(tmp_path, monkeypatch):
    at = _calistir({"db_url": None, "kimlik": A}, "a3_portfoy_goster")
    assert "kapalı" in _metin(at) and "a3_pf_taban" not in at.session_state


def test_bilgisayarda_csv_ile_eskisi_gibi(tmp_path, monkeypatch):
    monkeypatch.setattr(K, "KOK", tmp_path)
    monkeypatch.setattr(K.CsvDepo.__init__, "__defaults__", (tmp_path,))
    assert K.mod({}) == "csv"
    K.yaz("takip", pd.DataFrame([{"tarih": "2027-01-04", "sembol": "KCHOL.IS", "islem": "Al", "adet": 1, "fiyat": 2}]),
          K.CsvDepo())
    assert (tmp_path / "takip.csv").exists()
    import degisim as DG
    monkeypatch.setattr(K, "_secrets", lambda: {})
    assert list(DG.takip_oku()["sembol"]) == ["KCHOL.IS"]


# ---------------------------------------------------------------- gizli bilgi denetimi
GIZLI = [
    (r"postgres(?:ql)?://[^\s\"'@/<>]+:[^\s\"'@<>]{6,}@", "parolalı bağlantı adresi"),   # <şifre> gibi yer tutucu değil
    (r"GOCSPX-[A-Za-z0-9_\-]{10,}", "Google istemci sırrı"),
    (r"sb_secret_[A-Za-z0-9_\-]{10,}", "Supabase gizli anahtar"),
    (r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.", "JWT / servis anahtarı"),
    (r"cookie_secret\s*=\s*[\"'](?!<)[^\"']{12,}", "çerez sırrı"),       # <...> yer tutucu değil
    (r"client_secret\s*=\s*[\"'](?!<)[^\"']{12,}", "istemci sırrı"),
]
IZINLI = {"tests/test_kayitlar.py", "tests/test_kisisel_ekran.py"}   # yalnızca yerel test sunucusunun sahte parolası


def test_depoda_gizli_bilgi_yok():
    if not (KOK / ".git").exists():
        pytest.skip("git deposu yok")
    izlenen = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=KOK,
                             capture_output=True, text=True, encoding="utf-8").stdout.splitlines()
    bulunan = []
    for ad in izlenen:
        yol = KOK / ad
        if ad in IZINLI or yol.suffix.lower() in (".parquet", ".png", ".jpg", ".pdf", ".zip", ".pkl") or not yol.is_file():
            continue
        if yol.stat().st_size > 5_000_000:
            continue
        metin = yol.read_text(encoding="utf-8", errors="ignore")
        for desen, ne in GIZLI:
            if re.search(desen, metin):
                bulunan.append(f"{ad}: {ne}")
    assert not bulunan, bulunan
    yok = subprocess.run(["git", "check-ignore", "-q", ".streamlit/secrets.toml"], cwd=KOK).returncode
    assert yok == 0, "secrets.toml gitignore'da olmalı"
