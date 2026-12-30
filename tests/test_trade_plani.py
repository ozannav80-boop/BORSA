"""29.12.2026, kullanıcı isteği: "planlama trade için uygun hale gelsin, fırsatı söylesin". Plan bölümü alış bölgesini, şimdi alınırsa ne olacağını ve elindeki hissenin çıkış yerlerini yazar; seviye, stop ve karar değişmez."""
import re

import pytest

from kurum import anlam, cumle, kutu, yakin
from kurum.bicim import f
from kurum.risk import _oran
from test_kurum_tutarlilik import coz, seri


@pytest.fixture(scope="module")
def analizler():
    return [a for t in ("yukselen", "yatay", "oynak", "dusen") for k in range(1, 30) if (a := coz(seri(t, tohum=k)))["gecerli"]]


def test_hal_elle():
    p = dict(kod="cekilme", stop=398., giris_ust=413.25)
    assert [anlam.trade_hali(p, v) for v in (409., 413.25, 414., 398., 390.)] == ["bolgede", "bolgede", "gec", "alti", "alti"]
    assert anlam.trade_hali({**p, "calisti": "cekilme"}, 420.) == "geldi" and anlam.trade_hali({**p, "kod": "yukari"}, 409.) == "kirilim"
    assert yakin.bolgede("cekilme", 398., 413.25, 409.) and not yakin.bolgede("yukari", 398., 413.25, 409.)


def test_plan_satirlari_motorla_ve_ham_fiyatla_ayni(analizler):
    n = {}
    for a in analizler:
        tr, k = a["anlam"]["trade"], kutu.trade_kartlari(a)
        assert len(tr) == len(k) and not a.get("cumle_hatasi"), a.get("cumle_hatasi")
        assert not tr or a["karar"]["karar"] != "UZAK DUR" or tr[0]["kod"] == "guclu"               # UZAK DUR'da motor planı yazılmaz
        for p, l in zip(tr, k):
            n[p["hal"]] = n.get(p["hal"], 0) + 1
            assert f(p["stop"]) in l[0] and f(p["h1"]) in l[0] and f(p["h2"]) in l[0] and f(p["giris_ust"]) in l[0] and "Onay" in l[1]
            simdi = [q for q in l if q.startswith("**Şimdi (")]
            assert bool(simdi) == (p["hal"] in ("bolgede", "sisti", "gec")) and (not simdi or p["simdi"] == pytest.approx(_oran(a["fiyat"], p["stop"], p["h1"], p["h2"])))
            assert not re.search(r"\bAL\b|garanti|kesin kazan", " ".join(l))
            u = p["alti"]
            assert not u or u["fiyat"] < p["stop"] and (not u["ic"] or u["bolge"]["alt"] < p["stop"] <= u["bolge"]["ust"] + 1e-9)
    assert n.get("bolgede", 0) >= 2 and n.get("gec", 0) >= 2 and n.get("kirilim", 0) >= 2, n


def test_yanlis_plan_sozu_yakalanir(analizler):
    a = next(a for a in analizler if a["anlam"]["trade"] and a["anlam"]["trade"][0]["hal"] == "bolgede")
    m = kutu.trade_kartlari(a)[0]
    p, k = a["anlam"]["trade"][0], lambda z: [q for q, _ in cumle.hatalar(z, a)]
    assert not k(m[0]) and "trade satırı" in k(m[0].replace(f(p["h2"]), f(p["h2"] * 1.2))) and "trade satırı" in k(re.sub(r"%−[\d,]+", "%−9,9", m[0]))
    assert "şimdi alınırsa" in k(f"**Şimdi ({f(a['fiyat'])}) alınırsa:** 1 TL riske 9,9 TL kazanç yeri") and "stop desteğin içinde" in k("stop 1–2 desteğinin içinde, desteğin altı 0,50 (%−1,0)")


def test_elindekinin_cikis_plani_elle(analizler):
    a = next(a for a in analizler if (t := a["anlam"]["trade"]) and t[0]["kod"] == "cekilme" and t[0]["hal"] == "bolgede" and a["anlam"]["kilit"]["alt"])
    p = a["anlam"]["trade"][0]
    v = a["fiyat"]
    h = " ".join(kutu.elde_hesabi(a, v, 100))
    assert f"{f(p['stop'])} (plan stopu) %−{abs(100 * (p['stop'] / v - 1)):.1f}".replace(".", ",") in h.replace(".", ",") and f"−{f(round((v - p['stop']) * 100))} TL" in h
    assert f"{f(p['h2'])} (2. satış)" in h and "Aldığın fiyata göre" in h and "üstünde almışsın" not in h
    pahali = (p["giris_ust"] + p["h1"]) / 2
    if pahali > p["giris_ust"]:
        assert "üstünde almışsın" in " ".join(kutu.elde_hesabi(a, pahali, None))
    kes = re.findall(r"([\d.]*\d(?:,\d+)?) \(", next(q for q in kutu.elde_hesabi(a, v, None) if "kesersin" in q))
    s = [cumle.sayi(q) for q in kes]
    assert s == sorted(s, reverse=True) and all(q < v for q in s)


def test_listede_alis_bolgesi_sayfayla_ayni(analizler):
    from kurum import liste as L
    for a in analizler:
        z = {**L.satir(a), "sembol": "TEST.IS"}
        for q in yakin.satirlar(dict(kararlar=[z])):
            p = next(p for p in a["anlam"]["planlar"] if p["kod"] == q["tur"] and p["tetik"] == q["tetik"])
            assert q["bolgede"] == (anlam.trade_hali(p, a["fiyat"], a["okuma"]["uzama"] > anlam.UZAMA[1]) == "bolgede") and q["oran"] == round(p["ro"], 2)
