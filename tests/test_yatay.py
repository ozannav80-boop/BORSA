"""27.12.2026: yatay gidenler listesi (kurum/yatay.py). Ağsız."""
import json

import numpy as np
import pytest

from kurum import liste, yatay as Y


def dalga(n=60, alt=100., ust=110., tam=4, kayma=0., son=None):
    t = np.linspace(0, tam * 2 * np.pi, n)
    c = (alt + ust) / 2 + (ust - alt) / 2 * np.sin(t) + np.linspace(0, kayma, n)
    if son is not None:
        c[-1] = son
    return c


def test_gidip_gelen_hisse_bulunur():
    b = Y.bant(dalga())
    assert b["gun"] == 60 and b["gidis"] >= 6 and 99.5 <= b["alt"] <= 101 and 109 <= b["ust"] <= 110.5


@pytest.mark.parametrize("c", [np.linspace(100, 120, 60), dalga(kayma=25), dalga(ust=102), dalga(ust=150), dalga(tam=.5), dalga(son=120.), dalga(son=90.), np.full(60, 100.), dalga(n=20), np.r_[np.nan, dalga(59)][-60:] * np.nan])
def test_trend_dar_genis_kirilmis_ya_da_eksik_veri_yatay_sayilmaz(c):
    assert Y.bant(c) is None


def _d(*z):
    return dict(tarih="2026-12-25", kararlar=[dict(sembol=s, fiyat=v, etiket=e, bant=b) for s, v, e, b in z])


def test_siralama_ve_yer():
    b = dict(gun=60, alt=100., ust=110., gidis=4)
    d = _d(("A.IS", 109., "BEKLE", b), ("B.IS", 101., "UZAK DUR", b), ("C.IS", 101., "BEKLE", b), ("D.IS", 105., "BEKLE", None))
    l = Y.satirlar(d)
    assert [q["kod"] for q in l] == ["C", "A", "B"] and [q["yer"] for q in l] == ["alt sınıra yakın", "üst sınıra yakın", "alt sınıra yakın"]
    assert Y.tablo(l)[0]["Bant"] == "100–110" and Y.tablo(l)[2]["Teknik kararı"] == "UZAK DUR"
    assert Y.yer(99.9, b) == "alt sınırın altına indi" and Y.yer(110.1, b) == "üst sınırın üstüne çıktı" and Y.yer(105., b) == "ortada"      # ÇİMSA 27.12.2026: bandın altındayken "yakın" yazıyordu
    assert Y.satirlar(None) == [] and not Y.var_mi(dict(kararlar=[dict(sembol="A.IS")])) and Y.var_mi(d)
    assert "alım listesi değildir" in Y.NOT


def test_liste_alani_denetimden_gecer_yabanci_alan_gecmez():
    from test_kurum_tutarlilik import coz, seri
    a = coz(seri("yatay", tohum=1), guc=60.) if _var("yatay") else coz(seri("oynak", tohum=1), guc=60.)
    z = liste.satir({**a, "sembol": "THYAO.IS"})
    assert "bant" in z and json.loads(json.dumps(z))["bant"] == z["bant"]
    z["bant"] = dict(gun=60, alt=1., ust=2., gidis=3)
    d = dict(tarih="2026-12-25", yazildi="x", kararlar=[z], denetim={})
    assert liste.denetle(d, {"THYAO.IS"}) == []
    z["bant"]["adet"] = 5
    assert liste.denetle(d, {"THYAO.IS"})


def _var(tur):
    from test_kurum_tutarlilik import seri
    try:
        return seri(tur, tohum=1) is not None
    except Exception:
        return False
