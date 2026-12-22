"""Grafikte çizilen her çizgi, motorun fonksiyonları kullanılmadan ham mumdan yeniden hesaplanır. Ağsız: önbellek verisi."""
import numpy as np
import pandas as pd
import pytest

import analiz_motoru as AM
from kurum import grafik, motor

HISSE = ("TUPRS", "THYAO", "GARAN", "ASELS", "EREGL", "KCHOL")


def ema(c, n):
    o = np.empty(len(c))
    o[0] = c[0]
    for i in range(1, len(c)):
        o[i] = 2 / (n + 1) * c[i] + (1 - 2 / (n + 1)) * o[i - 1]
    return o


def kaufman(c, n=21):
    o = np.full(len(c), np.nan)
    for i in range(n, len(c)):
        yol = np.abs(np.diff(c[i - n:i + 1])).sum()
        k = ((abs(c[i] - c[i - n]) / yol if yol else 0) * (2 / 3 - 2 / 31) + 2 / 31) ** 2
        once = c[i - 1] if np.isnan(o[i - 1]) else o[i - 1]
        o[i] = once + k * (c[i] - once)
    return o


def rsi(c, n=14):
    d = np.diff(c)
    u, a = np.clip(d, 0, None), np.clip(-d, 0, None)
    o, U, A = np.full(len(c), np.nan), u[:n].mean(), a[:n].mean()
    for i in range(n, len(c)):
        if i > n:
            U, A = (U * (n - 1) + u[i - 1]) / n, (A * (n - 1) + a[i - 1]) / n
        o[i] = 100 - 100 / (1 + U / A) if A else 100
    return o


@pytest.fixture(scope="module")
def cizimler():
    e, out = AM.onbellek_yukle("XU100.IS"), []
    for s in HISSE:
        x = AM.onbellek_yukle(s + ".IS")
        if x is None or e is None:
            pytest.skip("önbellek yok")
        t = x.index[-1]
        p = float(x["Close"].iloc[-1])
        ac = pd.concat([x, pd.DataFrame([dict(Open=p, High=p * 1.004, Low=p * .996, Close=p, Volume=1e5)], index=[t + pd.offsets.BDay(1)])])
        a = motor.analiz(x, e, None, {}, s + ".IS", simdi=t.to_pydatetime().replace(hour=20))
        b = motor.analiz(ac, e, None, {}, s + ".IS", simdi=ac.index[-1].to_pydatetime().replace(hour=11))
        out.append((s, x, a, grafik.veri(a), b, grafik.veri(b)))
    return out


def test_gostergeler_ham_mumdan(cizimler):
    for s, x, a, g, *_ in cizimler:
        c, n = x["Close"].to_numpy(float), len(g["c"])

        def ayni(seri, beklenen, sinir, mutlak=False):
            u, v = np.array([np.nan if q is None else q for q in seri], float), np.asarray(beklenen, float)[-n:]
            m = np.isfinite(u) & np.isfinite(v)
            assert m.sum() > 150 and np.max(np.abs(u[m] - v[m]) if mutlak else np.abs(u[m] / v[m] - 1)) < sinir, s
        for k, b in (("S20", 20), ("S50", 50), ("S100", 100), ("S200", 200)):
            ayni(g["ort"][k], [np.nan if i < b - 1 else c[i - b + 1:i + 1].mean() for i in range(len(c))], 1e-3)
        ayni(g["ort"]["K21"], kaufman(c), 2e-3)
        o = np.array([np.nan if i < 19 else c[i - 19:i + 1].mean() for i in range(len(c))])
        sd = np.array([np.nan if i < 19 else c[i - 19:i + 1].std() for i in range(len(c))])
        ayni(g["bbu"], o + 2 * sd, 1e-3)
        ayni(g["bbl"], o - 2 * sd, 1e-3)
        ayni(g["rsi"], rsi(c), .05, True)
        m = ema(c, 12) - ema(c, 26)
        ayni(np.array(g["macd"], float) / c[-1], m / c[-1], 1e-3, True)
        ayni(np.array(g["macds"], float) / c[-1], ema(m, 9) / c[-1], 1e-3, True)


def test_kanal_ve_trend_cizgisi(cizimler):
    n = 0
    for s, x, a, g, *_ in cizimler:
        c, N = x["Close"].to_numpy(float), len(g["c"])
        y, t, k = np.log(c[-60:]), np.arange(60), g["kanal"]
        b, u = np.polyfit(t, y, 1)
        z = 2 * (y - u - b * t).std()
        assert (k["i0"], k["i1"]) == (N - 60, N - 1) and k["u1"] == pytest.approx(np.exp(u + 59 * b + z)) and k["a0"] == pytest.approx(np.exp(u - z))
        for q in g["cizgi"]:
            n += 1
            yn, at = 1 if q["tur"] == "TEPE" else -1, a["okuma"]["atr"]
            uc, cz = x["High" if yn > 0 else "Low"].to_numpy(float)[-N:], q["f0"] + q["egim"] * (np.arange(N) - q["i0"])
            assert sum(abs(uc[i] - cz[i]) <= .35 * at for i in range(q["i0"], N)) >= 2, s                       # en az iki uca değiyor
            assert not (((c[-N:] - cz) * yn)[q["i0"]:] > .26 * at).any() and cz[-1] == pytest.approx(q["f1"]), s      # hiçbir kapanış bozmuyor
    assert n >= 3


def test_acik_mum_cizgileri_kaydirmaz(cizimler):
    """22.12.2026: seans açıkken trend çizgisi ve kanal bir mum kayık çiziliyordu."""
    n = 0
    for s, x, _, g, _, h in cizimler:
        assert h["acik"] and h["t"][h["kanal"]["i1"]] == g["t"][g["kanal"]["i1"]] and h["t"][h["kanal"]["i0"]] == g["t"][g["kanal"]["i0"]], s
        gun = f"{x.index[-30]:%Y-%m-%d}"
        f = lambda v, q: q["f0"] + (q["f1"] - q["f0"]) / (q["i1"] - q["i0"]) * (v["t"].index(gun) - q["i0"])
        for q, w in zip(g["cizgi"], h["cizgi"]):
            n += 1
            assert f(h, w) == pytest.approx(f(g, q)), s
    assert n >= 3
