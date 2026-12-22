"""Plan rakamları motorun fonksiyonları kullanılmadan yeniden kurulur: fiyat adımı, masraf, kazanç/risk, lot, sıra. Ağsız: önbellek verisi."""
import pytest

import analiz_motoru as AM
from kurum import canli, motor


def adim(p):
    for ust, a in ((20, .01), (50, .02), (100, .05), (250, .10), (500, .25), (1000, .5), (2500, 1.)):
        if p < ust:
            return a
    return 2.5


def net(g, c):
    return (c - adim(c)) * (1 - .0015) / ((g + adim(g)) * (1 + .0015)) - 1


def test_plan_rakamlari():
    ev = {s: d for s in AM.bist50() if (d := AM.onbellek_yukle(s)) is not None}
    e = AM.onbellek_yukle("XU100.IS")
    if len(ev) < 20 or e is None:
        pytest.skip("önbellek yok")
    n = 0
    for j in (-1, -70):
        t = e.index[j]
        v, ee = {s: x[x.index <= t] for s, x in ev.items()}, e[e.index <= t]
        g, gen = canli.guc_puanlari(v, ee), canli.genislik(v)
        for s, x in v.items():
            if len(x) < 400 or x.index[-1] != t:
                continue
            a = motor.analiz(x, ee, None, {"guc": g.get(s)}, s, genislik=gen, simdi=t.to_pydatetime().replace(hour=20, tzinfo=None))
            if not a["gecerli"]:
                continue
            for p in (a["senaryo"]["kirilim"], a["senaryo"]["cekilme"]):
                if not p:
                    continue
                n += 1
                for k in ("tetik", "giris", "giris_ust", "stop", "h1", "h2"):
                    q = p[k] / adim(p[k])
                    assert abs(q - round(q)) < 1e-6, (s, k, p[k])
                ka, k1, k2 = net(p["giris"], p["stop"]), net(p["giris"], p["h1"]), net(p["giris"], p["h2"])
                assert abs(ka - p["kayip"]) < 1e-4 and (ka >= 0 or abs(.5 * (k1 + k2) / -ka - p["ro"]) < .02), s
                assert p["lot"] * p["giris"] * -ka <= 1000.5 and p["lot"] * p["giris"] <= 20000.5, s        # 100.000 TL'de %1 risk, %20 pay
                if p["uygun"]:
                    assert p["stop"] < p["giris"] <= p["giris_ust"] < p["h1"] <= p["h2"], (s, p)
    assert n > 80
