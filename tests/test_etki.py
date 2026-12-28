"""Özet'teki "Fiyatını ne etkiler?" kutusu (kurum/etki.py, 28.12.2026 kullanıcı isteği). Ağsız."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from kurum import etki

KOK = Path(__file__).resolve().parent.parent
B50 = json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))["semboller"]
KOL = json.loads((KOK / "olcum" / "sonuclar" / "temel_sektor.json").read_text(encoding="utf-8"))["kol"]


def _s(n=800, tohum=0, etken=None, b=0.0):
    r = np.random.default_rng(tohum).normal(0, .015, n) + (0 if etken is None else b * np.log(etken).diff().fillna(0).to_numpy())
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.bdate_range(end="2026-12-28", periods=n))


def test_kullanicinin_ornekleri_ve_butun_bist50():
    ad = lambda s: [q[0] for q in etki.etkenler(s, KOL.get(s))]
    assert "Petrol" in ad("TUPRS.IS") and "Petrol" in ad("THYAO.IS") and ad("TRALT.IS")[0] == "Altın" and ad("TUPRS.IS")[0] == "Rafineri marjı"
    for s in B50:
        l = etki.etkenler(s, KOL.get(s))
        assert 2 <= len(l) <= 3 and all(len(q) == 4 and q[2] in (-1, 0, 1) and q[3] and not q[3].endswith(".") for q in l), s
    assert not any("yakıt en büyük" in q[3] for q in etki.etkenler("TAVHL.IS"))                          # havalimanı yakıt almaz


def test_bilinmeyen_is_kolunda_etken_uydurulmaz():
    assert etki.etkenler("XXXX.IS", "Leisure") == [] == etki.etkenler("XXXX.IS", None) == etki.etkenler("ZZZZ", None) and etki.ozet([]) == ""
    assert etki.hesapla("XXXX.IS", None, _s(), None, lambda t: _s()) == []


def test_marj_dizelden_petrol_cikarilarak_bulunur_ve_yonu_dogrudur():
    ix = pd.bdate_range(end="2026-12-28", periods=300)
    dizel, petrol = pd.Series(3.7, index=ix), pd.Series(95., index=ix)
    dizel.iloc[-1], petrol.iloc[-1] = 3.2, 88.
    oku = {"HO=F": dizel, "BZ=F": petrol, "USDTRY=X": _s(300, 5)}.get
    m, p, k = etki.hesapla("TUPRS.IS", None, _s(300), _s(300, 1), oku)
    assert m["once"] == pytest.approx(3.7 * 42 - 95) and m["simdi"] == pytest.approx(3.2 * 42 - 88) and m["hal"] == "aleyhine"
    assert p["hal"] is None and k["hal"] is None                                 # iki yönlü etken ve kur için "lehine" denmez
    s = etki.satirlar([m, p, k], 1.13, "BIST 100")
    assert "60,40 dolardan 46,40 dolara" in s[0] and "**aleyhine**" in s[0] and "lehine" not in s[1].replace("aleyhine", "") and "%1,1" in s[3]
    assert "rafineri marjı (son ay aleyhine), petrol, dolar" in etki.ozet([m, p, k])
    petrol2 = petrol.copy(); petrol2.iloc[-1] = 80.
    t = etki.hesapla("THYAO.IS", None, _s(300), None, {"BZ=F": petrol2}.get)
    assert t[0]["hal"] == "lehine" and t[1]["degisim"] is None and t[2]["degisim"] is None               # yakıt ucuzladı; fiyatı gelmeyen yalnız adıyla yazılır


def test_iz_endeksten_ayri_olculur():
    xu, e = _s(tohum=1), _s(tohum=2)
    h = _s(tohum=3, etken=e, b=-1.0)
    h = h * xu / 100
    assert etki.iz(h, xu, e) < -.4 and abs(etki.iz(_s(tohum=9) * xu / 100, xu, xu * 1.0)) < .3 and etki.iz(h.tail(60), xu, e) is None
    q = dict(ad="Petrol", kod="BZ=F", yon=-1, neden="x", once=1, simdi=1, degisim=.0, hal="yatay")
    assert "izi görünüyor" in etki.satirlar([{**q, "iz": -.4}])[0] and "tersine oynadı" in etki.satirlar([{**q, "iz": .4}])[0] and "belirgin izi görünmüyor" in etki.satirlar([{**q, "iz": .1}])[0]


def test_bozuk_ya_da_eksik_fiyat_sayfayi_dusurmez():
    def patlar(t):
        raise OSError(t)
    for oku in (patlar, lambda t: None, lambda t: pd.Series(dtype=float), lambda t: _s(1)):
        l = etki.hesapla("TUPRS.IS", None, _s(), None, oku)
        assert len(l) == 3 and all(q["degisim"] is None for q in l) and all("nan" not in m for m in etki.satirlar(l))


def test_metinler_sade_ve_emir_vermez():
    for l in [*etki.HISSE.values(), *(l for _, l in etki.KOL), *etki.ABD.values(), *etki.ABD_SEKTOR.values()]:
        q = [dict(ad=a, kod=t, yon=y, neden=n, once=1., simdi=1.1, degisim=.1, hal="lehine", iz=.3) for a, t, y, n in l]
        m = " ".join(etki.satirlar(q)) + etki.ozet(q)
        assert not re.search(r"\bAL\b|\bSAT\b|garanti|kesin|\bNone\b|\bnan\b|\) \(", m), m
    assert "merkez Bankası" not in etki.ozet([dict(ad="Merkez Bankası faizi", hal=None)]) and "Yatırım tavsiyesi değildir" in etki.NOT
