"""Motor BIST dışındaki pazarlarda da çalışır; BIST'in fiyat adımı ve masrafı değişmez."""
import re
from datetime import datetime

import numpy as np
import pytest

from kurum import motor, pazar, saglama, veri_motoru
from olcum.maliyet import fiyat_adimi, net_getiri
from test_kurum_tutarlilik import ENDEKS, seri


@pytest.fixture(autouse=True)
def bist_sonra():
    yield
    pazar.ayarla("bist")


def test_bul():
    assert [pazar.bul(s) for s in ("TUPRS.IS", "AAPL", "GC=F", "GRAM-ALTIN", "")] == ["bist", "abd", "ons", "gram", "bist"]


def test_adim_ve_masraf():
    pazar.ayarla("bist")
    for f in (3.33, 27.9, 351.0, 1234.0):
        assert pazar.fiyat_adimi(f) == fiyat_adimi(f) and pazar.net_getiri(f, f * 1.1) == pytest.approx(float(net_getiri(f, f * 1.1)))
    pazar.ayarla("abd")
    assert pazar.fiyat_adimi(342.01) == .01 and veri_motoru.adima_yuvarla(342.017, -1) == 342.01
    assert pazar.net_getiri(100, 100) == pytest.approx(99.99 * .9985 / (100.01 * 1.0015) - 1)


@pytest.mark.parametrize("sembol,kod", [("AAPL", "abd"), ("GC=F", "ons"), ("GRAM-ALTIN", "gram")])
def test_motor_baska_pazarda(sembol, kod):
    for t in (2, 3):
        d = seri("yukselen", tohum=t)
        if kod == "gram":
            d["Volume"] = 0.0
        a = motor.analiz(d, ENDEKS if kod == "abd" else None, None, {}, sembol, simdi=datetime(2026, 12, 22, 9, 0), bist=False)
        assert a["gecerli"] and a["pazar"] == kod and not a["hatalar"]
        assert [q["ad"] for q in saglama.kontrol(a) if not q["tamam"]] == []
        assert a["islem"]["tavan"] is None and a["karar"]["etiket"] != "AL"


def test_abd_acik_mum_new_york_saatiyle():
    """Türkiye saatiyle 20:00'de New York açıktır: o günün mumu kapanmış sayılmaz; ertesi sabah sayılır."""
    d = seri("yukselen", tohum=2)
    k = lambda s: motor.analiz(d, None, None, {}, "AAPL", simdi=s, bist=False)
    assert k(datetime(2026, 12, 21, 20, 0))["veri"]["acik_mum"] and not k(datetime(2026, 12, 22, 9, 0))["veri"]["acik_mum"]
    assert np.isfinite(k(datetime(2026, 12, 22, 9, 0))["fiyat"])


def _hepsi(a):
    from kurum import anlatim, sorular, yorum
    return " ".join([yorum.kisa(a), a["karar"]["not"], *anlatim.anlat(a), *(q["bulgu"] for q in anlatim.zincir(a)), *(q["metin"] + " " + q["kanit"] for q in yorum.ayrinti(a)), *(q + " " + c for q, c in sorular.cevaplar(a))])


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay"])
def test_metin_pazara_uygun(tur):
    """ABD'de lira ve BIST 100, altında 'hisse' yazmaz; ölçülmemiş pazarda yüzde ve kanıtlı karar sözü yoktur."""
    for t in range(1, 5):
        for s, e in (("AAPL", ENDEKS), ("GC=F", None), ("GRAM-ALTIN", None)):
            a = motor.analiz(seri(tur, tohum=t), e, None, {}, s, simdi=datetime(2026, 12, 22, 9, 0), bist=False)
            m = _hepsi(a).replace("yalnız BIST'te sınandı", "")
            assert "BIST" not in m and "100 kerede" not in m and a["karar"]["etiket"] in ("BEKLE", "GÖZLEM") and not a["bant"] and not a["senaryo"]["once"]
            assert s == "GRAM-ALTIN" or ("lira" not in m and " TL" not in m)
            assert s == "AAPL" or "hisse" not in m.lower(), [c for c in m.split(".") if "hisse" in c.lower()][:3]


def test_abd_temel():
    """ABD şirketi ABD emsalleriyle kıyaslanır; metinde lira, BIST ve enflasyon muhasebesi geçmez."""
    from kurum import temel, temel_yorum
    hep = temel.oku_abd()["hisseler"]
    assert len(hep) >= 60
    n = 0
    for s in hep:
        a = temel.analiz(s)
        if a is None:
            continue
        n += 1
        m = temel_yorum.kisa(a) + " " + " ".join(q["metin"] for q in temel_yorum.bolumler(a))
        assert "ABD" in a["emsal"] and not re.search(r"lira|\bTL\b|BIST|nflasyon|\bnan\b|None", m), (s, m[:300])
    assert n >= 60
