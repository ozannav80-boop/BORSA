"""Site Telegram'dan (botun menü düğmesi, ?kaynak=telegram) açılınca: kişisel bölümde Google giriş düğmesi yerine
"Kişisel kayıtlar için siteyi tarayıcıda aç" bağlantısı. Kayıt kuralları değişmez: girişsiz kimse kayıt göremez.
Ağ ve veritabanı gerekmez (girişsiz ziyaretçi veritabanına bağlanmadan durdurulur)."""
import pytest

import kayitlar as K

SITE = "https://ornek-panel.streamlit.app"


# ---------------------------------------------------------------- saf yardımcılar
@pytest.mark.parametrize("p, beklenen", [({"kaynak": "telegram"}, True), ({"kaynak": "Telegram "}, True),
                                         ({"kaynak": ["telegram"]}, True), ({"kaynak": "web"}, False), ({}, False),
                                         (None, False)])
def test_telegramdan_mi(p, beklenen):
    assert K.telegramdan_mi(p) is beklenen


def test_site_adresi():
    s = {"auth": {"redirect_uri": SITE + "/oauth2callback"}}
    assert K.site_adresi(s) == SITE + "/"
    assert K.site_adresi({}, SITE + "/?kaynak=telegram") == SITE + "/"             # parametre atılır
    assert K.site_adresi({}, "http://ornek.streamlit.app/") is None                 # https değilse yok
    assert K.site_adresi({}, None) is None


# ---------------------------------------------------------------- ekran (AppTest)
def _ekran(kimlik):
    import pandas as pd

    import yatirim_paneli as P
    s = {"auth": {"client_id": "test", "redirect_uri": "https://ornek-panel.streamlit.app/oauth2callback"},
         "kayit": {"db_url": "postgresql://panel_app:x@127.0.0.1:1/yok"}}
    P._kayit._secrets = lambda: s
    P._kayit.kullanici_kimligi = lambda: kimlik
    P._kayit.giris_var_mi = lambda: bool(kimlik)
    P.a3_fiyat_gecmisi = lambda sem, per="2y": pd.DataFrame()
    P.oturum_cubugu()
    P.takip_goster()


@pytest.fixture(autouse=True)
def _geri_al():
    import yatirim_paneli as P
    eski = {ad: getattr(K, ad) for ad in ("_secrets", "kullanici_kimligi", "giris_var_mi")}
    eski_fiyat = P.a3_fiyat_gecmisi
    yield
    for ad, v in eski.items():
        setattr(K, ad, v)
    P.a3_fiyat_gecmisi = eski_fiyat


def _calistir(telegram, kimlik=None):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_ekran, args=(kimlik,), default_timeout=120)
    if telegram:
        at.query_params["kaynak"] = "telegram"
    at.run()
    assert not at.exception, at.exception
    return at


def _metin(at):
    return " ".join(x.value for kind in ("info", "caption", "markdown", "code")
                    for x in at.get(kind) if isinstance(getattr(x, "value", None), str))


def test_telegramdan_girissiz_tarayici_baglantisi_giris_dugmesi_yok():
    at = _calistir(True)
    m = _metin(at)
    assert K.TELEGRAM_NOTU in m and "Telegram içinde Google ile giriş çalışmaz" in m
    assert not any("giriş yap" in b.label.lower() for b in at.button)               # çalışmayacak giriş düğmesi yok
    bag = at.get("link_button")
    assert len(bag) == 1 and bag[0].proto.url == SITE + "/" and bag[0].proto.label == K.TELEGRAM_NOTU
    assert SITE + "/" in m                                                          # kopyalanacak adres
    assert len(at.get("arrow_data_frame")) == 0 and not at.get("data_editor")       # kayıt yine görünmez
    assert at.session_state["_telegram"] is True


def test_normal_acilista_eskisi_gibi_giris_dugmesi():
    at = _calistir(False)
    assert any(b.label == "Google ile giriş yap" for b in at.button)
    assert any(b.label == "Giriş yap" for b in at.button)
    assert not at.get("link_button") and K.TELEGRAM_NOTU not in _metin(at)
