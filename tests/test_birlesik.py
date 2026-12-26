"""PLAN.md 60 ölçümü (olcum/birlesik_testi.py): geleceği görmüyor, portföy hesabı elle yapılanla aynı. Ağsız."""
import json

import numpy as np
import pandas as pd
import pytest

from bilanco import sec, tablo as T
from olcum import birlesik_testi as B
from test_bilanco import _f, _sec_ornek


def test_tablo_yalniz_o_gune_kadar_verileni_gorur():
    k = _sec_ornek()
    k["Revenues"]["units"]["USD"].append(_f("2025-01-01", "2025-12-31", 999, "10-K", "2026-11-15"))      # sonradan düzeltilen rakam
    for gun in ("2026-02-01", "2026-10-01", "2026-12-01"):
        kes = {e: {"units": {"USD": [f for f in v["units"]["USD"] if f["filed"] < gun]}} for e, v in k.items()}
        assert sec.kur(k, T.SANAYI, gun) == sec.kur(kes, T.SANAYI)
    assert sec.kur(k, T.SANAYI, "2026-10-01")["donem"][(2025, 12)]["satis"] == 100 and sec.kur(k, T.SANAYI, "2026-12-01")["donem"][(2025, 12)]["satis"] == 999
    assert sec.kur(k, T.SANAYI, "2026-09-30")["ceyrek"] == "2026-06-30" or sec.kur(k, T.SANAYI, "2026-09-30")["ceyrek"] == "2025-12-31"      # aynı gün verilen henüz bilinmez


def test_pay_sayisi_ve_bolunme():
    pay = [("dei", "2020-03-31", "2020-04-20", 100.0, None), ("dei", "2020-06-30", "2020-07-20", 110.0, None)]
    assert B.pay_sayisi(pay, "dei", "2020-07-20") == (100.0, "2020-04-20") and B.pay_sayisi(pay, "dei", "2020-07-21") == (110.0, "2020-07-20") and B.pay_sayisi(pay, "dei", "2020-04-20") is None
    x = pd.DataFrame({"Stock Splits": [0.0, 4.0, 0.0]}, index=pd.to_datetime(["2020-05-01", "2020-08-31", "2020-09-01"]))
    assert B.bolunme(x, "2020-07-20") == 4 and B.bolunme(x, "2020-08-31") == 1


@pytest.fixture
def fiyat(monkeypatch):
    ix = pd.bdate_range("2020-01-01", periods=400)
    def x(gunluk, ac=1.0):
        c = 100 * np.cumprod(np.full(len(ix), 1 + gunluk))
        return pd.DataFrame({"Open": c * ac, "High": c, "Low": c, "Close": c, "Adj Close": c, "Volume": 1.0, "Stock Splits": 0.0}, index=ix)
    d = {"SPY": x(.001), "A": x(.002, .99), "B": x(0.0)}
    d["C"] = d["B"].copy()
    d["C"].iloc[60:, [0, 1, 2, 3, 4]] *= 3                                        # bir günde %200: veri hatası sayılır
    monkeypatch.setattr(B, "fiyat_oku", lambda s: d[s])
    return ix, d


def test_dilim_elle_hesapla_ayni(fiyat):
    ix, d = fiyat
    F = B.Fiyatlar(["A", "B", "C"])
    b, r = F.dilim(ix[21], [("A", 22), ("B", 22)])
    assert b == 22 and len(r) == B.TUT
    elle = (d["A"]["Close"].iloc[22 + B.TUT - 1] / d["A"]["Open"].iloc[22] * (1 - 2 * B.MASRAF) + 1 - 2 * B.MASRAF) / 2      # al ve tut, iki hisse, iki masraf
    assert np.prod(1 + r) == pytest.approx(elle, rel=2e-3)
    b, r = F.dilim(ix[21], [("A", 30)])                                           # 8 gün SPY'de bekleyip 30. gün açılışında alır
    assert r[:8] == pytest.approx(np.full(8, .001)) and r[8] == pytest.approx(1 / .99 - 1 - B.MASRAF)
    assert F.dilim(ix[21], [("A", None)])[1] == pytest.approx(np.full(B.TUT, .001)) and F.dilim(ix[21], [])[1] == pytest.approx(np.full(B.TUT, .001))
    assert abs(F.dilim(ix[21], [("C", 22)])[1]).max() < .01                       # %200'lük gün getiri sayılmadı


def test_sartlar_on_kayitla_ayni():
    ix = pd.period_range("2012-02", "2026-12", freq="M")
    rng = np.random.default_rng(1)
    spy = pd.Series(.01 + rng.normal(0, .03, len(ix)), index=ix)
    ev = spy - .001
    assert B.t18(spy + .004, ev, spy, 25)["sonuc"] == "GEÇTİ" and B.t18(spy + .004, ev, spy, 9)["sonuc"] == "GEÇMEDİ"
    kotu = spy + .004
    kotu[kotu.index.year >= 2022] = ev[ev.index.year >= 2022] - .001              # tek dönem kötüyse geçmez
    assert B.t18(kotu, ev, spy, 25)["sonuc"] == "GEÇMEDİ"
    assert B.t19(spy + .0011, spy)["sonuc"] == "KATIYOR" and B.t19(spy + .0009, spy)["sonuc"] == "KATMIYOR"
    assert (B.TUT, B.BEKLE, B.MASRAF, B.EN_BUYUK, B.UCUZ_IYI) == (126, 63, .0015, 300, "İyi şirket, fiyatı benzerlerinden ucuz")
    assert B.dusus(pd.Series([.1, -.5, .2])) == pytest.approx(-.5)


def test_teknik_giris_gelecegi_gormez(monkeypatch):
    """Alım günü, o günden sonraki mumlar silinince de aynı çıkar."""
    from yardimci import sabit_ohlcv
    x = sabit_ohlcv()[["Open", "High", "Low", "Close", "Volume"]]
    x = x.assign(**{"Adj Close": x["Close"], "Stock Splits": 0.0})
    monkeypatch.setattr(B, "fiyat_oku", lambda s: x)
    aylar = [t for t in x.index[270:len(x) - 80:20]]
    tam = B.teknik_is(("A", aylar))
    for s, t, ana, g in tam:
        son = x.index.get_loc(pd.Timestamp(g)) if g else x.index.get_loc(t) + 1
        monkeypatch.setattr(B, "fiyat_oku", lambda s, son=son: x.iloc[:son + 1])
        k = B.teknik_is(("A", [t]))[0]
        assert k[2] == ana and k[3] == g, t


def test_sonuc_dosyasi_raporla_ayni():
    if not B.CIKTI.exists():
        pytest.skip("ölçüm yapılmadı")
    j, r = json.loads(B.CIKTI.read_text(encoding="utf-8")), B.RAPOR.read_text(encoding="utf-8")
    for ad in ("t18", "t19a", "t19b"):
        assert f"**{j[ad]['sonuc']}**" in r
    assert "Yatırım tavsiyesi değildir" in r and "hayatta kalma" in r


def test_ekrandaki_hukum_kayitli_sonuctan_gelir():
    from bilanco import karne as K
    m = K.sinav_notu()
    if not B.CIKTI.exists():
        assert "ölçülmedi" in m
        return
    j = json.loads(B.CIKTI.read_text(encoding="utf-8"))
    assert ("sınavı geçemedi" in m or "geçemedi" in m) == (j["t18"]["sonuc"] == "GEÇMEDİ") and "BIST'te sınanmadı" in m and ("katkı vermedi" in m) == (j["t19b"]["sonuc"] == "KATMIYOR")
