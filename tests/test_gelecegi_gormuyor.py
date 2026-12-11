"""Geleceği görme (lookahead) testi.

Seri t gününde kesildiğinde, t'ye kadarki gösterge değerleri tam seriyle hesaplananla aynı olmalı.
Değişiyorsa gösterge gelecekteki veriyi kullanıyor demektir.
"""
import numpy as np
import pandas as pd
import pytest

import gostergeler as g

KESIMLER = [250, 333, 480, 599]

TEKIL = {
    "rsi_wilder": lambda d: g.rsi(d["Close"]),
    "rsi_sma": lambda d: g.rsi(d["Close"], yontem="sma"),
    "rsi2": lambda d: g.rsi(d["Close"], 2),
    "macd": lambda d: pd.concat(g.macd(d["Close"]), axis=1),
    "atr": lambda d: g.atr(d),
    "tr": lambda d: g.gercek_aralik(d),
    "stoch": lambda d: pd.concat(g.stoch(d), axis=1),
    "adx": lambda d: pd.concat(g.adx(d), axis=1),
    "obv": lambda d: g.obv(d),
    "sma50": lambda d: g.sma(d["Close"], 50),
    "ema20": lambda d: g.ema(d["Close"], 20),
    "gostergeler": lambda d: g.gostergeler(d),
}


def _ayni(tam, kesik):
    tam = tam.loc[kesik.index]
    if isinstance(tam, pd.Series):
        tam, kesik = tam.to_frame(), kesik.to_frame()
    for kol in tam.columns:
        a, b = tam[kol].to_numpy(), kesik[kol].to_numpy()
        if a.dtype == bool or b.dtype == bool:
            assert (a == b).all(), kol
        else:
            assert np.allclose(a.astype(float), b.astype(float), equal_nan=True, rtol=1e-9, atol=1e-9), kol


@pytest.mark.parametrize("ad", list(TEKIL))
def test_gelecegi_gormuyor(ohlcv, ad):
    fn = TEKIL[ad]
    tam = fn(ohlcv)
    for k in KESIMLER:
        _ayni(tam, fn(ohlcv.iloc[:k]))


def test_son_gunu_degistirmek_gecmisi_etkilemez(ohlcv):
    """Son mumu bozunca önceki günlerin hiçbir gösterge değeri değişmemeli."""
    bozuk = ohlcv.copy()
    bozuk.iloc[-1, :] = bozuk.iloc[-1, :] * 3
    a, b = g.gostergeler(ohlcv).iloc[:-1], g.gostergeler(bozuk).iloc[:-1]
    _ayni(a, b)
