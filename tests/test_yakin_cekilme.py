"""Yakın geri çekilme planı (PLAN.md 54)."""
import numpy as np
import pytest

from kurum import teknik as T
from olcum.yakin_cekilme_testi import gecerli_plan, plan_dun
from yardimci import sabit_ohlcv


def b(alt, ust, puan):
    return dict(alt=alt, ust=ust, puan=puan, donus=0, neden=[])


def test_tuprs_ornegi():
    """TUPRS 21.12.2026: fiyat 351, ATR 12,06; asıl plan 320,25'te, arada 336,25–343 ara desteği var."""
    dr = [b(352, 356, 1.5), b(363, 369, 5), b(375.75, 382.5, 1), b(391.5, 397.5, 3)]
    ds = [b(347.75, 350.75, 1), b(336.25, 343, 1.2), b(324.5, 331.5, 1), b(313.25, 320.25, 5)]
    p = T.yakin_cekilme(351, 12.06, dr, ds)
    assert p["giris"] == 343 and p["stop"] == pytest.approx(343 - 12.06) and (p["h1"], p["h2"]) == (363, 391.5)        # ara dirençler hedef sayılmaz
    assert p["ro2"] > 1.5
    assert T.yakin_cekilme(351, 12.06, dr, [b(347.75, 350.75, 1), b(336.25, 343, 5)]) is None                         # orta/güçlü bölge: asıl plan zaten orada
    assert T.yakin_cekilme(351, 12.06, dr, [b(347.75, 350.75, 5), b(336.25, 343, 1)]) is None                         # daha yakında asıl plan var
    assert T.yakin_cekilme(351, 12.06, dr, [b(313.25, 320.25, 1)]) is None                                            # 2 ATR'den uzak


def test_gelecegi_gormez():
    x = sabit_ohlcv()[["Open", "High", "Low", "Close", "Volume"]].astype(float)
    tam, n = T.hazirla(x), 0
    for i in range(300, len(x) - 10, 17):
        a, k = plan_dun(tam, i), plan_dun(T.hazirla(x.iloc[:i + 1]), i)
        assert (a is None) == (k is None)
        if a:
            n += 1
            assert np.allclose([a[q] for q in ("giris", "stop", "h1", "h2")], [k[q] for q in ("giris", "stop", "h1", "h2")]) and a["stop"] < a["giris"] < a["h1"] <= a["h2"]
    assert n


def test_plan_on_gun_gecerli_kalir():
    import pandas as pd
    n = 30
    x = pd.DataFrame(dict(High=[101.0] * n, Close=[100.0] * n))
    pl = {k: None for k in range(n)}
    pl[10] = dict(giris=97.0, stop=94.0, h1=110.0)
    assert gecerli_plan(x, 11, 1, dict(pl)) and gecerli_plan(x, 20, 10, dict(pl)) and gecerli_plan(x, 21, 10, dict(pl)) is None and gecerli_plan(x, 12, 1, dict(pl)) is None
    y = x.copy()
    y.loc[14, "Close"] = 93.0
    z = x.copy()
    z.loc[14, "High"] = 111.0
    assert gecerli_plan(y, 14, 10, dict(pl)) and gecerli_plan(y, 15, 10, dict(pl)) is None and gecerli_plan(z, 15, 10, dict(pl)) is None      # iptal ertesi günden geçerli
    pl[12] = dict(giris=98.0, stop=95.0, h1=109.0)
    assert gecerli_plan(x, 16, 10, dict(pl))["giris"] == 98.0
