"""27.12.2026 taraması: "Alış tarafındakiler" listesi, ana sayfadaki gram altın değişimi, grafikteki kırılım işareti ve plan. Ağsız."""
import math
from datetime import date

import pandas as pd
import pytest

from kurum import ekran, grafik, kisa_trade as K, liste, pazar
from test_kurum_tutarlilik import coz, seri

TUR = ("yukselen", "dusen", "yatay", "oynak")


@pytest.fixture(scope="module")
def analizler():
    return [a for a in (coz(seri(t, tohum=k)) for t in TUR for k in range(1, 13)) if a["gecerli"]]


def test_liste_karttaki_araligin_aynisidir(analizler):
    z = [liste.satir(a) | {"sembol": f"H{i}.IS"} for i, a in enumerate(analizler)]
    l = K.satirlar(dict(kararlar=z))
    assert {q["kod"] for q in l} == {f"H{i}" for i, a in enumerate(analizler) if a["anlam"]["aralik"] and a["anlam"]["aralik"]["yer"] == "alis" and not a["anlam"]["aralik"]["dar"]} and l
    for q in l:
        a = analizler[int(q["kod"][1:])]["anlam"]["aralik"]
        assert (q["a0"], q["s1"]) == (a["alis"]["alt"], a["satis"]["ust"]) and q["kayip"] < q["kazanc"]
    assert [q["etiket"] == "UZAK DUR" for q in l] == sorted(q["etiket"] == "UZAK DUR" for q in l)
    assert not liste.denetle(dict(tarih="2026-12-21", yazildi="x", kararlar=z), {q["sembol"] for q in z})
    kotu = [{**z[0], "aralik": {"adet": 5}}]
    assert liste.denetle(dict(tarih="2026-12-21", yazildi="x", kararlar=kotu), {z[0]["sembol"]})
    t = K.tablo(l)[0]
    assert t["Dirence kadar"].startswith("%") and t["Destek bozulursa"].startswith("%−") and not K.var_mi(dict(kararlar=[{"sembol": "A"}])) and K.satirlar(None) == []


def test_kazanc_ve_kayip_elle():
    pazar.ayarla("bist")
    q = K.satirlar(dict(kararlar=[dict(sembol="X.IS", fiyat=100., etiket="BEKLE", aralik=dict(a0=98., a1=99., s0=106., s1=108., yer="alis"))]))[0]
    assert q["kazanc"] == pytest.approx(pazar.net_getiri(100., 106.)) and q["kayip"] == pytest.approx(pazar.net_getiri(100., 98.)) and q["kazanc"] < .06 and q["kayip"] < -.02


def test_gram_altinda_ayni_gunun_kuru():
    """27.12.2026: kur cumartesi satırıyla bir gün ilerideydi; ana sayfa %+0,90, gram altın sayfası %+1,17 yazıyordu."""
    from sayfalar import ana
    kur = pd.DataFrame(dict(Close=[51.4592, 51.485661, 51.616798, math.nan, 51.609798]), index=pd.to_datetime(["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26"], utc=True))
    c = lambda s: dict(gun=date(2026, 12, 24), Close=3651.5, onceki=3618.6) if s == "GC=F" else None
    v = ana._al(c, lambda s: kur, "GRAM-ALTIN")
    assert v[0] == pytest.approx(3651.5 * 51.616798 / 31.1035) and v[0] / v[1] - 1 == pytest.approx(.011662, abs=1e-5)
    c2 = lambda s: dict(gun=date(2026, 12, 28), Close=3700., onceki=3651.5) if s == "GC=F" else dict(gun=date(2026, 12, 28), Close=51.9)
    v = ana._al(c2, lambda s: kur, "GRAM-ALTIN")
    assert v == (pytest.approx(3700 * 51.9 / 31.1035), pytest.approx(3651.5 * 51.609798 / 31.1035)) and ana._al(lambda s: None, lambda s: kur, "GRAM-ALTIN") is None


def test_grafikteki_kirilim_isareti_kutuyla_ayni(analizler):
    n = 0
    for a in analizler:
        k = a["anlam"]["kirilim"]
        if not k:
            continue
        v = grafik.veri(a)
        e = next(q for q in v["yapi"] if abs(q["f"] - k["seviye"]) < 1e-9 and v["t"][q["i1"]] == f"{k['tarih']:%Y-%m-%d}")
        assert e["bozuk"] == (k["hal"] in ("yalanci", "yeniden"))
        n += 1
    assert n >= 5


def test_guc_sirasi_her_hissede_yeniden_hesaplanmaz():
    x = seri("yatay", tohum=1)
    ev = {"A": x, "B": seri("oynak", tohum=2)}
    k = ekran._evren_anahtari(ev, x)
    assert k == ekran._evren_anahtari(dict(reversed(ev.items())), x) and k != ekran._evren_anahtari({"A": x}, x) and k != ekran._evren_anahtari(ev, None) and k != ekran._evren_anahtari({**ev, "B": ev["B"].iloc[:-1]}, x)


def test_plan_varsa_grafik_onu_cizer(analizler):
    """COST, DIS, ENERY 27.12.2026: Plan kutusunda plan vardı, grafik başka bir yolu çiziyordu. Ekran, motorun seçimi planda yoksa Plan'daki yolu seçer."""
    ad = {"yakin": "yakin", "cekilme": "cekilme", "kirilim": "kirilim"}
    n = 0
    for a in analizler:
        sn = {p["kod"]: k for k in ad if (p := a["senaryo"].get(k))}
        if a["anlam"]["planlar"]:
            n += 1
            assert grafik._planli(a, None) or any(grafik._planli(a, sn[p["kod"]]) for p in a["anlam"]["planlar"])
    assert n >= 5
