"""Dış etkenler, büyük oyuncu izi, seviye haritası ve karar düzeltmesi."""
import numpy as np
import pandas as pd

import anlatim
import etkenler
import harita
import piyasa_yapici as py
from gostergeler import gostergeler
from yardimci import sabit_ohlcv


def _seri(n=900, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2021-01-01", periods=n)
    e = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.015, n))), index=idx)
    # hisse: etkenin 0,5 katı + kendi gürültüsü
    h = pd.Series(50 * np.exp(np.cumsum(0.5 * np.log(e).diff().fillna(0).values + rng.normal(0, 0.008, n))), index=idx)
    return h, e


def _df(c):
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": 1000.0}, index=c.index)


def test_iliski_beta_olcer():
    h, e = _seri()
    il = etkenler.iliski(h, e)
    assert 0.35 < il["beta"] < 0.65
    assert il["korelasyon"] > 0.5


def test_etken_ayni_pencere_ve_ozet():
    h, e = _seri()
    # etken, hissenin son gününden sonra 2 gün daha işlem görmüş ve %10 düşmüş
    ek = pd.Series([e.iloc[-1] * 0.95, e.iloc[-1] * 0.90], index=pd.bdate_range(e.index[-1] + pd.Timedelta(days=1), periods=2))
    e2 = pd.concat([e, ek])
    s = etkenler.etken_satiri("ABC.IS", "BZ=F", +1, "test", _df(h), _df(e2))
    assert s["d5"] == etkenler.degisim_tarihe(e2, h.index[-1], 5)      # hisseyle aynı pencere
    assert abs(s["gece"] - (-0.10)) < 1e-9
    assert s["etki_gece"] < 0


def test_takip_testi_bilgisiz_seride_sans_duzeyinde():
    # hisse etkenle aynı hafta hareket ediyor ama sonraki haftayı etken bilemez: isabet şans düzeyinde olmalı
    h, e = _seri(n=2500, seed=3)
    t = etkenler.takip_testi(h, e)
    assert t and abs(t["isabet"] - t["taban"]) < 0.15
    y = etkenler.takip_testi(h, e, tur="yetisme")
    assert y is None or abs(y["isabet"] - y["taban"]) < 0.15


def test_adaylar_sektor_ve_piyasa():
    t = [x[0] for x in etkenler.adaylar("TUPRS.IS")]
    assert t[0] == "BZ=F" and "XU100.IS" in t
    t = [x[0] for x in etkenler.adaylar("XYZ", {"industry": "Airlines"})]
    assert t[0] == "CL=F" and "^GSPC" in t


def test_py_olay_tespiti_ve_gelecek():
    d = gostergeler(sabit_ohlcv())
    i = 400
    d.iloc[i, d.columns.get_loc("Volume")] = float(d["Volume"].iloc[i - 30:i].median() * 5)
    d.iloc[i, d.columns.get_loc("Close")] = float(d["Close"].iloc[i - 1])
    d.iloc[i, d.columns.get_loc("High")] = float(d["Close"].iloc[i - 1]) * 1.002
    d.iloc[i, d.columns.get_loc("Low")] = float(d["Close"].iloc[i - 1]) * 0.99
    m = py.olay_maskeleri(d)
    assert bool(m["toplama"].iloc[i])
    m2 = py.olay_maskeleri(d.iloc[: i + 1])
    for k in m:
        pd.testing.assert_series_equal(m[k].iloc[: i + 1], m2[k], check_names=False)


def test_py_istatistik_ve_uyari():
    d = gostergeler(sabit_ohlcv())
    ist = py.olay_istatistigi(d)
    assert set(ist) == set(py.TURLER)
    for k, v in ist.items():
        assert isinstance(py.tur_ozeti(k, v, "ABC"), str)
    assert isinstance(py.uyarilar(d, ist, "ABC"), list)


def test_harita_ve_senaryo():
    d = gostergeler(sabit_ohlcv())
    hr = harita.harita(d)
    c = hr["fiyat"]
    assert all(s["p"] > c for s in hr["ust"]) and all(s["p"] < c for s in hr["alt"])
    assert [s["p"] for s in hr["ust"]] == sorted(s["p"] for s in hr["ust"])
    sen = harita.senaryolar(d, hr)
    assert sen[0][0] == "Şu an"


KANITLI = {"etken": {"kanitli": True}, "piyasa_yapici": {"dagitim": {"kanitli": True}}}
KANITSIZ = {"etken": {"kanitli": False}, "piyasa_yapici": {"dagitim": {"kanitli": False}}}


def test_karar_duzeltme():
    nk = {"etiket": "AL", "renk": "poz", "cumle": "x", "elinde": "y"}
    assert anlatim.karari_ayarla(nk, {"durum": "olumsuz", "ozet": "petrol düştü."}, ekler=KANITLI)["etiket"] == "BEKLE"
    assert anlatim.karari_ayarla(nk, {"durum": "olumlu", "ozet": "petrol düştü."}, ekler=KANITLI)["etiket"] == "AL"
    bekle = dict(nk, etiket="BEKLE")
    assert anlatim.karari_ayarla(bekle, {"durum": "olumlu", "ozet": "z"}, ekler=KANITLI)["etiket"] == "BEKLE"   # asla yükseltmez
    kotu = {"dagitim": {"n": 10, 10: {"ort": -0.03, "taban_ort": 0.01}}}
    iyi = {"dagitim": {"n": 10, 10: {"ort": 0.03, "taban_ort": 0.01}}}
    uy = [{"tur": "dagitim", "seviye": "olumsuz", "metin": "m"}]
    assert anlatim.karari_ayarla(nk, None, uy, kotu, ekler=KANITLI)["etiket"] == "BEKLE"
    assert anlatim.karari_ayarla(nk, None, uy, iyi, ekler=KANITLI)["etiket"] == "AL"


def test_kanitsiz_modul_karari_degistirmez():
    """Aşama 5.4: evren genelinde kanıtlanmayan etken / mal boşaltma kararı değiştirmez, sadece not düşer."""
    nk = {"etiket": "AL", "renk": "poz", "cumle": "x", "elinde": "y"}
    r = anlatim.karari_ayarla(nk, {"durum": "olumsuz", "ozet": "petrol düştü."}, ekler=KANITSIZ)
    assert r["etiket"] == "AL" and "petrol düştü" in r["cumle"]
    kotu = {"dagitim": {"n": 10, 10: {"ort": -0.03, "taban_ort": 0.01}}}
    uy = [{"tur": "dagitim", "seviye": "olumsuz", "metin": "m"}]
    assert anlatim.karari_ayarla(nk, None, uy, kotu, ekler={})["etiket"] == "AL"
