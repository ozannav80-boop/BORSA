"""Yeni taban (PLAN.md 55): onaylanmamış, yalnız gösterim."""
import numpy as np
import pandas as pd
import pytest

from kurum import teknik as T
from yardimci import sabit_ohlcv


def _x(low, c, atr):
    n = len(low)
    return pd.DataFrame(dict(Low=np.array(low, float), Close=[*([c] * n)], ATR=[atr] * n))


def test_elle_cizilen_ornekler():
    tcell = _x([84.55, 80.45, 80.5, 75.15, 75.7, 76.4, 77.8, 79, 79.5, 79.45, 79.95], 82.55, 2.98)
    b = T.yeni_taban(tcell, 10, [dict(alt=75.1, ust=75.2)])
    assert (b["alt"], b["ust"], b["gun"], b["adet"]) == (79, 79.95, 4, 4)
    eregl = _x([29.9, 29.92, 29.58, 29.48, 30.52, 30.22, 30, 29.86, 29.42, 29.64, 29.9], 30.18, .99)
    b = T.yeni_taban(eregl, 10, [dict(alt=28.62, ust=29.16)])
    assert b["alt"] == pytest.approx(29.42) and b["ust"] == pytest.approx(29.9)
    assert T.yeni_taban(eregl, 10, [dict(alt=29.2, ust=29.5)]) is None          # haritada zaten var
    assert T.yeni_taban(_x(list(np.linspace(100, 70, 11)), 72, 1), 10, []) is None                  # düşen fiyatta taban yok


def test_gelecegi_gormez():
    x = sabit_ohlcv()[["Open", "High", "Low", "Close", "Volume"]].astype(float)
    tam, n = T.hazirla(x), 0
    for i in range(300, len(x) - 5, 7):
        a, b = T.yeni_taban(tam, i, []), T.yeni_taban(T.hazirla(x.iloc[:i + 1]), i, [])
        assert (a is None) == (b is None) and (a is None or np.allclose([a["alt"], a["ust"]], [b["alt"], b["ust"]]))
        n += a is not None
    assert n
