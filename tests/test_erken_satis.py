"""Erken satış ölçümü (RAPOR_12) ve kalan hipotezler (RAPOR_13): kural doğru uygulanıyor mu, geleceği görüyor mu?"""
import numpy as np
import pandas as pd

from gostergeler import gostergeler
from olcum import erken_satis_testi as E
from olcum import hipotez2_testi as H
from yardimci import sabit_ohlcv


class _Sahte:
    """Fiyatlar yerine: tek hisse, açılış 100, 101, 102, ... ve elle verilen uyarı günleri."""

    def __init__(self, idx, uyari_gunleri):
        self.idx = idx
        self._u = pd.DataFrame(False, index=idx, columns=list(E.UYARILAR))
        for t, k in uyari_gunleri:
            self._u.loc[t, k] = True

    def d(self, s):
        o = 100.0 + np.arange(len(self.idx))
        return pd.DataFrame({"Open": o, "High": o + 1, "Low": o - 1, "Close": o, "Volume": 1e6}, index=self.idx)

    def uyari(self, s):
        return self._u

    def supheli(self, s):
        return np.zeros(len(self.idx), bool)


def _ay(idx):
    return pd.DatetimeIndex([idx[idx.month == m][-1] for m in (1, 2, 3)])


def test_ay_icinde_uyari_ertesi_acilista_satar():
    idx = pd.bdate_range("2024-01-01", "2024-04-30")
    ay = _ay(idx)
    t = idx[idx.searchsorted(pd.Timestamp("2024-02-14"))]
    F = _Sahte(idx, [(t, "tuzak_yukari")])
    xu = pd.Series(1000.0, index=idx)
    P = E.pozisyonlar(ay, [["X"], ["X"], ["X"]], F, xu)
    r = P[P.ay == ay[0]].iloc[0]
    gi, ti = idx.searchsorted(ay[0], "right"), idx.get_loc(t)
    assert r["ikisi_sat"] and r["ikisi_gun"] == idx[ti + 1]
    assert np.isclose(r["ikisi"], (100 + ti + 1) / (100 + gi) - 1)
    assert r["tuzak_yukari_sat"] and not r["geritest_asagi_sat"]
    assert not P[P.ay == ay[1]].iloc[0]["ikisi_sat"]


def test_ayin_son_gunundeki_uyari_satis_degistirmez():
    """Ay sonu günündeki uyarı: ertesi açılış zaten normal çıkış günü, erken satış yok."""
    idx = pd.bdate_range("2024-01-01", "2024-04-30")
    ay = _ay(idx)
    F = _Sahte(idx, [(ay[1], "geritest_asagi")])
    P = E.pozisyonlar(ay, [["X"], ["X"], ["X"]], F, pd.Series(1000.0, index=idx))
    assert not P["ikisi_sat"].any()
    assert np.allclose(P["ikisi"], P["tut"])


def test_maliyet_erken_satilan_yeniden_alinirsa_odenir():
    idx = pd.bdate_range("2024-01-01", "2024-05-31")
    ay = pd.DatetimeIndex([idx[idx.month == m][-1] for m in (1, 2, 3, 4)])
    t = idx[idx.searchsorted(pd.Timestamp("2024-02-14"))]
    F = _Sahte(idx, [(t, "tuzak_yukari")])
    sec = [["X"], ["X"], ["X"], ["X"]]
    P = E.maliyet_ekle(E.pozisyonlar(ay, sec, F, pd.Series(1000.0, index=idx)), sec, ay)
    a0, a1 = P[P.ay == ay[0]].iloc[0], P[P.ay == ay[1]].iloc[0]
    tek = E.TEK_YON
    assert np.isclose(a0["tut_net"], a0["tut"] - tek)            # ilk giriş, çıkış yok (taşındı)
    assert np.isclose(a0["ikisi_net"], a0["ikisi"] - 2 * tek)    # giriş + erken çıkış
    assert np.isclose(a1["tut_net"], a1["tut"])                  # taşındı
    assert np.isclose(a1["ikisi_net"], a1["ikisi"] - tek)        # yeniden giriş


def _kes_ayni(fn, d, kesim):
    x = gostergeler(d)
    tam = fn(x)
    kes = fn(x.iloc[:kesim])
    for k in tam:
        assert (np.asarray(tam[k])[:kesim] == np.asarray(kes[k])).all(), k


def test_likidite_olaylari_gelecegi_gormuyor():
    d = sabit_ohlcv()

    def fn(x):
        h, l, c, a = (x[k].to_numpy(float) for k in ("High", "Low", "Close", "ATR"))
        return H.likidite_olaylari(h, l, c, a)

    for kesim in (300, 450):
        _kes_ayni(fn, d, kesim)


def test_fvg_olaylari_gelecegi_gormuyor():
    d = sabit_ohlcv()

    def fn(x):
        h, l, a = (x[k].to_numpy(float) for k in ("High", "Low", "ATR"))
        b, y, _ = H.fvg_olaylari(h, l, a)
        return {"b": b, "y": y}

    for kesim in (300, 450):
        _kes_ayni(fn, d, kesim)


def test_fvg_dolma_gunu():
    """Elle kurulmuş boğa FVG: 3. gün açılır, 6. gün dolar."""
    h = np.array([10, 10.5, 12.5, 12.8, 12.6, 12.0, 12.2, 12.4])
    l = np.array([9, 9.5, 11.5, 12.0, 11.8, 9.9, 11.0, 11.5])
    a = np.full(len(h), 1.0)
    b, y, _ = H.fvg_olaylari(h, l, a)
    assert b[5] and b.sum() == 1 and not y.any()
