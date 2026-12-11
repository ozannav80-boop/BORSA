"""Göstergeler için sabit veri testleri (elle bilinen sonuçlar)."""
import numpy as np
import pandas as pd
import pytest

import gostergeler as g


def _ohlc_from_close(c, aralik=0.0, hacim=1000.0):
    c = pd.Series(c, dtype=float, index=pd.bdate_range("2024-01-01", periods=len(c)))
    return pd.DataFrame({"Open": c, "High": c + aralik / 2, "Low": c - aralik / 2, "Close": c,
                         "Volume": hacim}, index=c.index)


def test_rsi_surekli_yukselen_100():
    c = pd.Series(np.arange(1.0, 51.0))
    assert (g.rsi(c).iloc[1:] == 100).all()
    assert (g.rsi(c, yontem="sma").iloc[14:] == 100).all()


def test_rsi_surekli_dusen_0():
    c = pd.Series(np.arange(50.0, 0.0, -1))
    assert np.allclose(g.rsi(c).iloc[1:], 0)


def test_rsi_kayip_sifirsa_nan():
    c = pd.Series(np.arange(1.0, 51.0))
    assert g.rsi(c, kayip_sifirsa_nan=True).iloc[1:].isna().all()


def test_rsi_wilder_bagimsiz_referans(ohlcv):
    """Wilder RSI'yi döngüyle ayrı hesaplayıp karşılaştır."""
    c, n = ohlcv["Close"], 14
    d = c.diff().to_numpy()
    up = dn = None
    ref = []
    for x in d:
        if np.isnan(x):
            ref.append(np.nan)
            continue
        k, z = max(x, 0.0), max(-x, 0.0)
        up = k if up is None else up + (k - up) / n
        dn = z if dn is None else dn + (z - dn) / n
        ref.append(100 - 100 / (1 + up / dn))
    assert np.allclose(g.rsi(c, n).to_numpy(), np.array(ref), equal_nan=True)


def test_rsi_sma_elle():
    # 15 günlük seri: 14 fark, 10 artış (+1) ve 4 düşüş (-1) → RS = 10/4 → RSI = 100 - 100/3.5
    farklar = [1] * 10 + [-1] * 4
    c = pd.Series(np.concatenate([[100.0], 100 + np.cumsum(farklar)]))
    assert g.rsi(c, 14, yontem="sma").iloc[-1] == pytest.approx(100 - 100 / 3.5)


def test_rsi_bilinmeyen_yontem():
    with pytest.raises(ValueError):
        g.rsi(pd.Series([1.0, 2.0]), yontem="yok")


def test_macd_sabit_seri_sifir():
    c = pd.Series([10.0] * 60)
    line, sig, hist = g.macd(c)
    assert (line == 0).all() and (sig == 0).all() and (hist == 0).all()


def test_atr_sabit_aralik():
    d = _ohlc_from_close([10.0] * 30, aralik=2.0)
    a = g.atr(d, 14)
    assert a.iloc[:13].isna().all()
    assert np.allclose(a.iloc[13:], 2.0)


def test_gercek_aralik_bosluk():
    # İkinci gün boşlukla açılış: TR = |High - önceki kapanış|
    d = pd.DataFrame({"High": [11.0, 21.0], "Low": [9.0, 19.0], "Close": [10.0, 20.0]})
    assert list(g.gercek_aralik(d)) == [2.0, 11.0]
    assert g._tr is g.gercek_aralik


def test_sma_ema_elle():
    c = pd.Series([1.0, 2.0, 3.0, 4.0])
    assert list(g.sma(c, 2).iloc[1:]) == [1.5, 2.5, 3.5]
    # span=3 → alpha=0.5: 1, 1.5, 2.25, 3.125
    assert list(g.ema(c, 3)) == [1.0, 1.5, 2.25, 3.125]


def test_obv_elle():
    d = pd.DataFrame({"Close": [10.0, 11.0, 10.0, 10.0, 12.0], "Volume": [100.0, 200.0, 50.0, 70.0, 30.0]})
    assert list(g.obv(d)) == [0.0, 200.0, 150.0, 150.0, 180.0]


def test_stokastik_ve_adx_araligi(ohlcv):
    k, dd = g.stoch(ohlcv)
    a, pdi, mdi = g.adx(ohlcv)
    for s in (k, dd, a, pdi, mdi):
        x = s.dropna()
        assert len(x) > 500
        assert (x >= -1e-9).all() and (x <= 100 + 1e-9).all()   # kayan nokta payı


def test_adx_yukselen_trend():
    d = _ohlc_from_close(np.arange(100.0, 200.0), aralik=1.0)
    a, pdi, mdi = g.adx(d)
    assert a.iloc[-1] > 50 and pdi.iloc[-1] > mdi.iloc[-1]


def test_gostergeler_kolonlari(ohlcv):
    d = g.gostergeler(ohlcv)
    beklenen = {"SMA20", "SMA50", "SMA100", "SMA200", "BBu", "BBl", "RSI", "MACD", "MACDs", "MACDh", "ATR",
                "STK", "STD", "ADX", "PDI", "MDI", "OBV", "HACIM_ORT", "KUST", "KALT", "KTEYIT"}
    assert beklenen <= set(d.columns)
    assert "SMA20" not in ohlcv.columns  # girdi değişmemeli
