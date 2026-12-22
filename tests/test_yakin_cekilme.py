"""Yakın geri çekilme planı (PLAN.md 54)."""
import numpy as np
import pandas as pd
import pytest

from kurum import teknik as T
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
        a, k = T.yakin_gun(tam, i), T.yakin_gun(T.hazirla(x.iloc[:i + 1]), i)
        assert (a is None) == (k is None)
        if a:
            n += 1
            assert np.allclose([a[q] for q in ("giris", "stop", "h1", "h2")], [k[q] for q in ("giris", "stop", "h1", "h2")]) and a["stop"] < a["giris"] < a["h1"] <= a["h2"]
    assert n


def test_plan_on_gun_gecerli_kalir():
    n = 30
    x = pd.DataFrame(dict(High=[101.0] * n, Close=[100.0] * n))
    pl = {k: None for k in range(n)}
    pl[10] = dict(giris=97.0, stop=94.0, h1=110.0)
    assert T.gecerli_yakin(x, 11, 1, dict(pl)) and T.gecerli_yakin(x, 20, 10, dict(pl)) and T.gecerli_yakin(x, 21, 10, dict(pl)) is None and T.gecerli_yakin(x, 12, 1, dict(pl)) is None
    y = x.copy()
    y.loc[14, "Close"] = 93.0
    z = x.copy()
    z.loc[14, "High"] = 111.0
    assert T.gecerli_yakin(y, 14, 10, dict(pl)) and T.gecerli_yakin(y, 15, 10, dict(pl)) is None and T.gecerli_yakin(z, 15, 10, dict(pl)) is None      # iptal ertesi günden geçerli
    pl[12] = dict(giris=98.0, stop=95.0, h1=109.0)
    assert T.gecerli_yakin(x, 16, 10, dict(pl))["giris"] == 98.0


def _analizler():
    from test_kurum_tutarlilik import coz, seri
    for t in range(1, 9):
        for tur in ("yukselen", "oynak"):
            d = seri(tur, tohum=t)
            for i in range(620, 700, 16):
                yield coz(d.iloc[:i], simdi=(d.index[i - 1] + pd.Timedelta(days=1, hours=8)).to_pydatetime())


def test_motorda_yalniz_gozlemdir_ve_metin_kartla_ayni():
    from kurum import anlatim, grafik, yorum
    from kurum.bicim import f
    n = 0
    for a in _analizler():
        assert a["gecerli"] and a["hatalar"] == []
        p = a.get("senaryo") and a["senaryo"].get("yakin")
        if not p:
            continue
        n += 1
        assert a["karar"]["karar"] == "BEKLE" and a["okuma"]["ana"] >= 1                       # kararı değiştirmez, yalnız sınandığı yönde çıkar
        assert p["stop"] < p["giris"] < a["fiyat"] and p["giris"] < p["h1"] <= p["h2"] and p["ro"] >= 1.5 and 0 < p["kalan"] <= T.YAKIN_GUN
        assert a["birincil"] is not a["yollar"]["yakin"]
        m = next(q for q in yorum.ayrinti(a) if q["baslik"] == "Yakın geri çekilme planı")
        assert all(f(p[k]) in m["metin"] for k in ("tetik", "stop", "h1", "h2")) and "Yalnız gözlem" in m["kanit"]
        assert any(f(p["tetik"]) in s_ and f(p["stop"]) in s_ for s_ in anlatim.anlat(a))
        y = grafik._yol(a, "yakin")
        assert (y["tetik"], y["stop"], y["hedef"]) == (p["tetik"], p["stop"], [p["h1"], p["h2"]])
    assert n >= 3
