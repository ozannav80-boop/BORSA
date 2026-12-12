"""trader.py: geleceği görmeme, yatay bant ve yapı tespiti, kenar durumları."""
import numpy as np
import pandas as pd

import harita
import trader as T


def _ohlc(kapanis, hacim=1000.0, tohum=0):
    c = np.asarray(kapanis, float)
    rng = np.random.default_rng(tohum)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + 0.15 + rng.random(len(c)) * 0.1
    l_ = np.minimum(o, c) - 0.15 - rng.random(len(c)) * 0.1
    idx = pd.bdate_range("2022-01-03", periods=len(c))
    v = np.full(len(c), hacim) if np.isscalar(hacim) else np.asarray(hacim, float)
    return pd.DataFrame({"Open": o, "High": h, "Low": l_, "Close": c, "Volume": v}, index=idx)


def _kutu_serisi(kirilim=True):
    """EUPWR örneğindeki gibi: düşüş, ardından 30–33,4 arası yatay bant, en sonda yukarı kırılım."""
    dusus = np.linspace(60, 32, 200) + np.sin(np.arange(200) / 3) * 0.8
    bant = 31.7 + 1.5 * np.sin(np.arange(60) * 2 * np.pi / 12)
    c = np.r_[dusus, bant]
    if kirilim:
        c = np.r_[c, 35.5]
    v = np.full(len(c), 1000.0)
    v[-1] = 3000.0
    return _ohlc(c, v)


def test_bant_tespiti_ve_kirilim():
    b = T.bant(_kutu_serisi(kirilim=False))
    assert b is not None and b["durum"] == "içinde"
    assert 32.6 <= b["ust"] <= 33.5 and 29.9 <= b["alt"] <= 30.8
    assert b["onceki_atr"] < -3                       # düşüş sonrası taban arayışı
    assert b["hedef_yukari"] > b["ust"] > b["alt"] > b["hedef_asagi"]
    b2 = T.bant(_kutu_serisi(kirilim=True))
    assert b2["durum"] == "yukarı kırıldı" and b2["gun_once"] == 0
    assert b2["hacim_kat"] and b2["hacim_kat"] >= 1.5
    assert "yukarı kırıldı" in b2["metin"]


def test_yapi_yukselen_ve_dusen():
    t = np.arange(300)
    yukari = 50 + t * 0.15 + 4 * np.sin(t * 2 * np.pi / 30)
    assert T.yapi(_ohlc(yukari))["durum"] == "yükselen"
    asagi = 100 - t * 0.15 + 4 * np.sin(t * 2 * np.pi / 30)
    assert T.yapi(_ohlc(asagi))["durum"] == "düşen"


def test_olay_serileri_gelecegi_gormuyor():
    t = np.arange(700)
    rng = np.random.default_rng(3)
    c = 50 * np.exp(np.cumsum(rng.normal(0, 0.018, len(t))))
    d = _ohlc(c, 1000 + rng.random(len(t)) * 2000)
    tam = T.olay_serileri(d)
    for kes in (400, 550):
        kisa = T.olay_serileri(d.iloc[:kes])
        pd.testing.assert_frame_equal(kisa, tam.iloc[:kes])
    yap_tam, yap_kisa = T.yapi_serisi(d), T.yapi_serisi(d.iloc[:500])
    pd.testing.assert_frame_equal(yap_kisa, yap_tam.iloc[:500])


def test_analiz_kenar_durumlari():
    assert T.analiz(_ohlc(np.linspace(10, 12, 40))) is None   # veri yetersiz
    t = np.arange(400)
    d = _ohlc(30 + 3 * np.sin(t / 9) + t * 0.01, hacim=0.0)   # hacim verisi yok (ör. endeks/döviz)
    a = T.analiz(d, ist={})
    assert a and a["gorunum"] in ("Olumlu", "Olumluya yakın", "Nötr", "Olumsuza yakın", "Olumsuz")
    # görünüm etiketi ölçümde geçmediyse (RAPOR_8) yön rengi verilmez
    if not a["gorunum_gecti"]:
        assert a["gorunum_renk"] == T.NOTR and (a["senaryo"] is None or a["senaryo"]["renk"] == T.NOTR)
        assert "ima etmez" in a["gorunum_not"]
    assert all(b["metin"] for b in a["bolumler"])
    assert a["senaryo"] is not None
    assert all(isinstance(x, str) for x in T.rapor_satirlari(a))


def test_kanit_cumlesi():
    ist = {"_evren": "test evreninde", "bant_yukari": {
        "yon": 1, "kanitli": False, "dogrulama_hedef_orani": 0.6, "dogrulama_geri_donus": 0.5,
        "gelistirme_10": {"n": 100, "ort": 0.01, "taban": 0.012}, "dogrulama_10": {"n": 50, "ort": 0.002, "taban": 0.005}}}
    s = T.kanit_cumlesi("bant_yukari", ist)
    assert "150 kez" in s and "%60" in s and "güvenilir bir sinyal sayılmaz" in s
    assert T.kanit_cumlesi("yok", ist) is None


def test_tuzak_ve_geri_test():
    dusus = np.linspace(60, 32, 200) + np.sin(np.arange(200) / 3) * 0.8
    bant = 31.7 + 1.5 * np.sin(np.arange(60) * 2 * np.pi / 12)
    # yukarı kırılım, sonra 2 gün içinde bandın içine dönüş → tuzak_yukari
    o = T.olay_serileri(_ohlc(np.r_[dusus, bant, 35.0, 34.6, 32.5, 32.0]))
    assert o["bant_yukari"].iloc[-4] and o["tuzak_yukari"].iloc[-2] and not o["tuzak_yukari"].iloc[-1]
    # yukarı kırılım, bandın üstünde kalıp üst sınıra yaklaşma → geritest_yukari, tuzak yok
    o2 = T.olay_serileri(_ohlc(np.r_[dusus, bant, 35.0, 35.8, 36.2, 33.5, 34.4]))   # bant üstü ≈ 33,2
    assert o2["geritest_yukari"].iloc[-6:].any() and not o2["tuzak_yukari"].iloc[-6:].any()


def test_son_olaylar_kanitli_puan():
    dusus = np.linspace(60, 32, 200) + np.sin(np.arange(200) / 3) * 0.8
    bant = 31.7 + 1.5 * np.sin(np.arange(60) * 2 * np.pi / 12)
    d = T.hazirla(_ohlc(np.r_[dusus, bant, 35.0, 34.6, 32.5]))
    ist = {"tuzak_yukari": {"yon": -1, "kanitli": True, "yeni": True,
                            "gelistirme_10": {"n": 100, "ort": 0.0, "taban": 0.01, "fazla": -0.001},
                            "dogrulama_10": {"n": 50, "ort": 0.0, "taban": 0.01, "fazla": -0.002},
                            "son_sinav_10": {"n": 20, "ort": 0.0, "taban": 0.01, "fazla": -0.003}}}
    so = T.son_olaylar(d, ist)
    t = [x for x in so if x["anahtar"] == "tuzak_yukari"]
    assert t and t[0]["puan"] == -2 and "üçünde de olumsuz" in t[0]["kanit"]
    assert all(x["puan"] == 0 for x in T.son_olaylar(d, {}))


def test_harita_ek_seviye():
    d = T.hazirla(_kutu_serisi(kirilim=False))
    c = float(d["Close"].iloc[-1])
    hr = harita.harita(d, None, ek=[{"p": c * 1.03, "ad": "deneme seviyesi", "guc": 3}])
    assert any("deneme seviyesi" in s["adlar"] for s in hr["ust"] + hr["uzerinde"])


def test_formasyon_cumlesi_ve_kayit():
    fist = {"ikili_dip_olusum": {"tur": "olusum", "kanitli": False, "dogrulama_10": {"n": 40, "ort": 0.01, "taban": 0.012, "fazla": -0.001}},
            "ikili_dip_onay": {"tur": "onay", "kanitli": True, "dogrulama_hedef": 0.7, "dogrulama_bozulma": 0.4,
                               "dogrulama_10": {"n": 30, "ort": 0.02, "taban": 0.01, "fazla": 0.005}}}
    f_olusum = {"ad": "İkili dip", "onay": False}
    f_onay = {"ad": "İkili dip", "onay": True}
    assert T.formasyon_kaydi(f_olusum, fist)["tur"] == "olusum"
    assert T.formasyon_kaydi(f_onay, fist)["tur"] == "onay"
    c1 = T.formasyon_cumlesi(f_olusum, T.formasyon_kaydi(f_olusum, fist))
    c2 = T.formasyon_cumlesi(f_onay, T.formasyon_kaydi(f_onay, fist))
    assert "tek başına al/sat nedeni sayma" in c1 and "ilk görüldükten" in c1
    assert "Kanıt şartını sağladı" in c2 and "hedefe değme oranı %70" in c2
    assert "henüz ölçülmedi" in T.formasyon_cumlesi(f_olusum, None)
