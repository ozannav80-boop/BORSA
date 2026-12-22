"""T14 / T15 ölçümünün kuralları (PLAN.md 56-57): yalnız dünü görür, tanım ön kayıttaki gibidir."""
import pandas as pd
import pytest

from kurum import teknik as T
from olcum import plan_deneme_testi as PD
from test_kurum_tutarlilik import seri


def test_gelecegi_gormuyor():
    for tur in ("yukselen", "oynak"):
        x = seri(tur, tohum=3)
        n = len(x) - 40
        tam, kes = PD.dunku(T.hazirla(x), n - 1), PD.dunku(T.hazirla(x.iloc[:n]), n - 1)
        for k in tam:
            assert {a: (b["giris"], b["stop"], b["h1"], b["h2"]) for a, b in tam[k].items()} == {a: (b["giris"], b["stop"], b["h1"], b["h2"]) for a, b in kes[k].items()}


def test_mevcut_motorla_ayni_ve_yalniz_bir_sey_degisir():
    n = 0
    for tur in ("yukselen", "yatay", "oynak"):
        for t in range(1, 6):
            x = T.hazirla(seri(tur, tohum=t))
            i = len(x) - 1
            p, ok = PD.dunku(x, i), T.oku(x, i)
            m, m_dr = ok["plan"], ok["direnc"]
            for k, q in p["mevcut"].items():
                assert all(q[a] == pytest.approx(m[k][a]) for a in ("giris", "stop", "h1", "h2"))
                y = p["ara"][k]
                assert y["giris"] == q["giris"] and y["stop"] == q["stop"]
                assert y["h1"] <= q["h1"] + 1e-9 or not [b for b in m_dr if b["alt"] > q["giris"]]      # belirgin direnç varken hedef ancak yaklaşabilir
                if k in p["disi"]:
                    z = p["disi"][k]
                    assert z["stop"] <= q["stop"] + 1e-9 and (z["h1"], z["h2"]) == (q["h1"], q["h2"])
                    n += z["degisti"]
    assert n >= 1


def test_stop_disari_elle():
    b = [dict(alt=95.0, ust=97.0), dict(alt=93.0, ust=94.8)]
    assert PD.stop_disari(96.0, 100.0, 2.6, b) == pytest.approx(93 - .65)          # 94,35 ikinci bölgenin içinde: bir kez daha iner
    assert PD.stop_disari(98.0, 100.0, 2.0, b) == 98.0
    assert PD.stop_disari(96.0, 101.0, 2.0, b) is None                              # 3 ATR'den uzak: plan yok


def test_hukum_on_kayittaki_sart():
    e = {d: dict(n=100, ort=-.05, kontrol=.05) for d in PD.KT.DN}
    y = lambda o, k, n=40: {d: dict(n=n, ort=o, kontrol=k) for d in PD.KT.DN}
    assert PD.hukum(y(.0, -.01), e) == dict(plan_degisir=True, al_yazar=False, hukum="GEÇTİ")
    assert PD.hukum(y(.2, .05), e)["al_yazar"] and not PD.hukum(y(-.01, -.05), e)["plan_degisir"] and not PD.hukum(y(.1, .2), e)["plan_degisir"]
    assert "KARAR VERİLEMEZ" in PD.hukum(y(.5, 0, 12), e)["hukum"]


def test_kripto_gunleri_ve_masrafi():
    """Yuvarlanmış ya da bozuk günler sınava girmez; hafta pazar biter; masraf kriptonun fiyat adımıyla."""
    import numpy as np

    from kurum import pazar
    from olcum import kurum_kripto_testi as K
    d = seri("yukselen", tohum=2)
    d.index = pd.date_range(end="2026-12-21", periods=len(d), freq="D")
    assert K.temiz_gun(d)[100:].all()
    z = d.copy()
    z.iloc[200, z.columns.get_loc("High")] = z["Low"].iloc[200] * 6
    t = K.temiz_gun(z)
    assert not t[200:260].any() and t[261:].all() and t[100:200].all()
    assert not K.temiz_gun((d[["Open", "High", "Low", "Close"]] * 4e-8).round(6).assign(Volume=1.0))[100:].any()
    pazar.ayarla("kripto")
    try:
        o, h, l, c = (np.array(q, float) for q in ([100, 100, 100], [100, 121, 100], [99, 99, 99], [100, 120, 100]))
        r = K._sim(o, h, l, c, 0, 90.0, 110.0, 120.0)
        assert r[0] == pytest.approx((pazar.net_getiri(100, 110) + pazar.net_getiri(100, 120)) / 2) and r[1] == pytest.approx(r[0] / .1)
    finally:
        pazar.ayarla("bist")
