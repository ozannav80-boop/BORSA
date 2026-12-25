"""Plan kontrolü: her sayı ham fiyattan ayrıca hesaplanır; liste karar ya da puan üretmez, eski motora bağlı değildir."""
import ast
import re
from datetime import date
from pathlib import Path

import pytest

from kurum import cumle, grafik, kutu, plan_denetim as D
from kurum.bicim import f
from test_kurum_tutarlilik import coz, seri

KOK = Path(__file__).resolve().parents[1]
sayi = lambda m: float(m.replace(".", "").replace(",", "."))


@pytest.fixture(scope="module")
def planli():
    l = [a for t in ("yukselen", "yatay", "oynak") for n in range(1, 9) for a in [coz(seri(t, tohum=n), guc=80.)] if a["gecerli"] and a["anlam"]["planlar"]]
    assert len(l) >= 5
    return l


def test_engel_ve_oran_ham_hesapla_ayni(planli):
    n = 0
    for a in planli:
        for p in a["anlam"]["planlar"]:
            t = " ".join(m for _, m in D.denetle(a, p))
            en = min((b["alt"] for b in a["seviyeler"]["direnc"] if p["giris"] < b["alt"] < p["h1"] - 1e-9), default=None)
            assert ("İlk satıştan önce" in t) == (en is not None)
            assert ("yolda önce" in kutu._plan(p, a)) == (en is not None)
            k = p["masraf"] / 2                                                       # tek yön komisyon ve bir kademe kayma (yaklaşık)
            if en:
                n += 1
                r = ((en / p["giris"] - 1) - 2 * k) / ((1 - p["stop"] / p["giris"]) + 2 * k)
                assert D.engel_orani(p, en) == pytest.approx(r, abs=.03)
    assert n >= 2


def test_kotu_gun_tabandan_satis(planli):
    """En geç girişten alınıp ertesi gün %10 aşağıda satılınca kayıp; olağan stop kaybından az olamaz."""
    for a in planli:
        for p in a["anlam"]["planlar"]:
            kg = D.kotu_gun(a, p)
            if p["lot"]:
                assert kg >= p["en_cok_kayip"] - 1e-6
                assert kg == pytest.approx(p["lot"] * p["giris_ust"] * (.10 + p["masraf"]), rel=.08) or p["giris_ust"] * .9 > p["stop"]


def test_takvim_uyarisi(planli):
    a = planli[0]
    p, g = a["anlam"]["planlar"][0], date(2026, 12, 24)
    t = lambda **k: [m for iyi, m in D.denetle(a, p, bugun=g, **k) if not iyi and "tahminen" in m]
    assert t(bilanco=date(2027, 1, 4)) and "Bilanço" in t(bilanco=date(2027, 1, 4))[0]
    assert t(temettu=date(2026, 12, 30)) and not t(bilanco=date(2027, 3, 4)) and not t(temettu=date(2026, 9, 1))


def test_adet_buyuyunce_hacim_uyarisi(planli):
    a = planli[0]
    p = a["anlam"]["planlar"][0]
    az = {**a, "islem": {**a["islem"], "ciro": p["lot"] * p["giris_ust"] * 20}}
    if a["hacim"].get("var") and p["lot"]:
        assert any("parçaya böl" in m for iyi, m in D.denetle(az, p) if not iyi)
        assert not any("parçaya böl" in m for _, m in D.denetle({**a, "islem": {**a["islem"], "ciro": 1e15}}, p))


def test_grafik_cizgileri_secilen_planla_ayni(planli):
    """Grafikte çizilen koşul, stop ve satış yerleri kutudaki planla aynı sayılar olmalı."""
    n = 0
    for a in planli:
        for p in a["anlam"]["planlar"]:
            if p.get("calisti") or p.get("son_calisti"):
                continue
            b = grafik.veri(a, {"yukari": "kirilim"}.get(p["kod"], p["kod"]))["birincil"]
            n += 1
            assert (b["tetik"], b["iptal"], b["hedef"][:2]) == (p["tetik"], p["stop"], [p["h1"], p["h2"]][:len(b["hedef"][:2])])
    assert n >= 5


def test_kutudaki_yanlis_engel_yakalanir(planli):
    for a in planli:
        for p in a["anlam"]["planlar"]:
            m = kutu._plan(p, a)
            q = re.search(r"yolda önce ([\d.,]*\d)", m)
            if q:
                assert not [k for k, _ in cumle.hatalar(m, a) if k == "yolda ilk direnç"]
                assert "yolda ilk direnç" in [k for k, _ in cumle.hatalar(m.replace(f"yolda önce {q[1]}", f"yolda önce {f(sayi(q[1]) * 1.03)}"), a)]
                return
    pytest.fail("engelli plan yok")


def test_onceki_motor_arka_planda_calismaz():
    k = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    assert 'if vturu == "hisse" and not yeni_motor:' in k and "if yeni_motor else karar_verisi(" in k
    d = (KOK / "kurum" / "plan_denetim.py").read_text(encoding="utf-8")
    ithal = {n.module or "" for n in ast.walk(ast.parse(d)) if isinstance(n, ast.ImportFrom)}
    assert all(m.startswith(("kurum", "olcum.maliyet", "datetime", "__future__")) for m in ithal)
