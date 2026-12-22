"""İşlem planı kartı: yeni fiyat üretmez, sınanan kuralı yazar."""
import re
from datetime import date

import pytest

import olcum.kurum_testi as KT
from kurum import islem_plani as P
from kurum.bicim import f
from olcum.kurum_tarama import fiyatlar
from test_kurum_tutarlilik import coz, seri


@pytest.fixture(scope="module")
def analizler():
    return [coz(seri(t, tohum=n)) for t in ("yukselen", "dusen", "yatay", "oynak") for n in range(1, 6)]


def test_sure_sinavla_ayni():
    assert P.SURE == KT.SURE


def test_fiyatlar_motordan_gelir_ve_kartla_ayni(analizler):
    n = 0
    for a in analizler:
        izin = {f(v) for v in fiyatlar(a)}
        ad = dict(P.adimlar(a, None, date(2026, 12, 22)))
        for p in P.planlar(a):
            n += 1
            assert p["uygun"] and p["stop"] < p["tetik"] < p["h1"] <= p["h2"]
            st = next(v for k, v in ad.items() if k.startswith("Stop"))
            assert any(f(p["stop"]) in m for m in st) and any(f(p["h1"]) in m and f(p["h2"]) in m for m in ad["Satış"])
        assert all(f(v) in izin for v, _ in P.dikkat(a))
        v = [q for q, _ in P.dikkat(a)]
        assert v == sorted(set(v), reverse=True)
        metin = " ".join(m for l in ad.values() for m in l)
        assert not re.search(r"kesin kazan|garanti|mutlaka|\bAL\b", metin)
    assert n >= 5


def test_uzak_dur_plan_yazmaz(analizler):
    u = [a for a in analizler if a["karar"]["karar"] == "UZAK DUR"]
    assert u
    for a in u:
        b = [k for k, _ in P.adimlar(a, None, date(2026, 12, 22))]
        assert P.planlar(a) == [] and not any(k.startswith(("Alım şartı", "Satış")) for k in b) and "Yeni alım yok" in P.adimlar(a)[0][1][0]


def test_bilanco_uyarisi():
    assert "Dikkat" in P._bilanco(date(2027, 1, 5), date(2026, 12, 22))
    assert "görünmüyor" in P._bilanco(date(2027, 2, 12), date(2026, 12, 22))
    assert "KAP" in P._bilanco(None, date(2026, 12, 22)) and "kaynakta yok" in P._bilanco(date(2026, 12, 1), date(2026, 12, 22))


def test_stop_her_yerde_deginceyle_anlatilir(analizler):
    """Kart, yorum ve anlatım plan stopunu 'altında günlük kapanış' diye anlatmaz: sınav fiyat değince çıkar."""
    from kurum import anlatim, yorum
    for a in analizler:
        t = " ".join(q["metin"] for q in yorum.ayrinti(a)) + " ".join(anlatim.anlat(a))
        assert not re.search(r"[Ss]top [\d.,]+ altında", t)
