"""Göstergeler ders kitabı formülüyle, motorun kodundan bağımsız (döngüyle) yeniden hesaplanır ve karşılaştırılır."""
import numpy as np
import pandas as pd
import pytest

import gostergeler as G
from kurum import gucler, risk, teknik
from olcum.maliyet import KOMISYON
from yardimci import sabit_ohlcv


@pytest.fixture(scope="module")
def x():
    return sabit_ohlcv()[["Open", "High", "Low", "Close", "Volume"]].astype(float)


def wilder(v, n, bas):
    """Wilder yumuşatması: ilk değer 'bas', sonra önceki*(n-1)/n + yeni/n."""
    out = [bas]
    for z in v:
        out.append(out[-1] * (n - 1) / n + z / n)
    return out[1:]


def test_rsi(x):
    f = np.diff(x["Close"].to_numpy())
    a, k = wilder(np.maximum(f, 0), 14, 0.0)[-1], wilder(np.maximum(-f, 0), 14, 0.0)[-1]
    assert teknik.hazirla(x)["RSI"].iloc[-1] == pytest.approx(100 - 100 / (1 + a / k), abs=1e-3)


def test_atr_ve_macd(x):
    h, l, c = (x[k].to_numpy() for k in ("High", "Low", "Close"))
    tr = [max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, len(c))]
    g = teknik.hazirla(x).iloc[-1]
    assert g["ATR"] == pytest.approx(wilder(tr, 14, h[0] - l[0])[-1], rel=1e-6)

    def ema(v, n):
        e = [v[0]]
        for z in v[1:]:
            e.append(e[-1] + 2 / (n + 1) * (z - e[-1]))
        return np.array(e)
    m = ema(c, 12) - ema(c, 26)
    assert g["MACD"] == pytest.approx(m[-1], abs=1e-4) and g["MACDS"] == pytest.approx(ema(m, 9)[-1], abs=1e-4)


def test_adx(x):
    h, l, c = (x[k].to_numpy() for k in ("High", "Low", "Close"))
    tr, p, m = [], [], []
    for i in range(1, len(c)):
        u, d = h[i] - h[i - 1], l[i - 1] - l[i]
        p.append(u if u > d and u > 0 else 0)
        m.append(d if d > u and d > 0 else 0)
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    t, p, m = (np.array(wilder(v, 14, 0.0)) for v in (tr, p, m))
    dp, dm = 100 * p / t, 100 * m / t
    dx = 100 * np.abs(dp - dm) / np.maximum(dp + dm, 1e-12)
    assert G.adx(x)[0].iloc[-1] == pytest.approx(wilder(dx, 14, 0.0)[-1], abs=0.05)


def test_bollinger_cmf_mfi(x):
    c, h, l, v = (x[k].to_numpy() for k in ("Close", "High", "Low", "Volume"))
    g = teknik.hazirla(x).iloc[-1]
    s = c[-20:]
    assert min(abs(g["BBU"] - s.mean() - 2 * s.std(ddof=q)) for q in (0, 1)) < 1e-6
    mfv = ((c - l) - (h - c)) / (h - l) * v
    hc = gucler.hacim(x)
    assert hc["cmf"] == pytest.approx(mfv[-20:].sum() / v[-20:].sum(), abs=1e-9)
    tp = (h + l + c) / 3
    art = sum(tp[i] * v[i] for i in range(len(c) - 14, len(c)) if tp[i] > tp[i - 1])
    eks = sum(tp[i] * v[i] for i in range(len(c) - 14, len(c)) if tp[i] < tp[i - 1])
    assert hc["mfi"] == pytest.approx(100 * art / (art + eks), abs=1e-6)


def test_risk_orani_elle():
    """Giriş 100, stop 95, hedef 110 ve 120: kayma birer fiyat adımı, komisyon iki yönde düşülür."""
    p = risk.plan("cekilme", dict(giris=100.0, stop=95.0, h1=110.0, h2=120.0), 101.0, 3.0, 100_000)
    net = lambda s: (s - .1) * (1 - KOMISYON) / (100.1 * (1 + KOMISYON)) - 1
    kayip, k1, k2 = net(95.0), net(110.0), net(120.0)
    assert p["ro"] == pytest.approx(.5 * (k1 + k2) / -kayip, rel=.03)
    assert p["en_cok_kayip"] <= 1_000.0001 and p["lot"] * p["giris"] <= 20_000.0001


def test_momentum_sozu_yone_uyar(x):
    """Satıcı baskınken MACD farkı artıyorsa 'hızlanıyor' denmez."""
    r = np.random.default_rng(5)
    for t in range(40):
        c = pd.Series(100 * np.exp(np.cumsum(r.normal(-.001, .02, 300))), index=pd.bdate_range("2024-01-01", periods=300))
        d = pd.DataFrame(dict(Open=c, High=c * 1.01, Low=c * .99, Close=c, Volume=1e6))
        m = gucler.momentum(d)
        h = G.macd(c)[2]
        if abs(m["oy"]) > .25:
            assert m["degisim"].startswith("hızlanıyor") == ((h.iloc[-1] - h.iloc[-4]) * m["oy"] > 0)
            h1, h3 = h.iloc[-1] - h.iloc[-2], h.iloc[-1] - h.iloc[-4]
            g, at = (c.iloc[-1] - c.iloc[-2]) * np.sign(m["oy"]), G.gercek_aralik(d).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1]
            fiyat = g <= -.5 * at if h3 * m["oy"] > 0 else g >= .5 * at                       # MACD geç döner; fiyatın sert ters günü de sayılır (BARMA)
            assert ("son gün" in m["degisim"]) == bool(h1 * h3 < 0 and abs(h1) >= .5 * abs(h3) or fiyat)      # ECILC 24.12.2026: %10 yükseldiği gün "satıcı hızlanıyor" yazıyordu
        else:
            assert m["degisim"].endswith("eğiliyor")


def test_kaufman(x):
    """Etkinlik oranı: 21 günde gidilen net yol / toplam yol; katsayı iki sınırın arasında, karesi alınır."""
    c = x["Close"].to_numpy()
    k = teknik.hazirla(x)["K21"].to_numpy()
    for i in range(60, len(c)):
        yol = sum(abs(c[j] - c[j - 1]) for j in range(i - 20, i + 1))
        s = (abs(c[i] - c[i - 21]) / yol * (0.666 - 0.0645) + 0.0645) ** 2
        assert k[i] == pytest.approx(k[i - 1] + s * (c[i] - k[i - 1]), abs=1e-6)


def test_capali_vwap(x):
    from kurum import bolgeler
    g = x.iloc[-40:]
    v = bolgeler.capali_vwap(x, g.index[0])
    pay = payda = 0.0
    for _, r in g.iterrows():
        pay, payda = pay + (r.High + r.Low + r.Close) / 3 * r.Volume, payda + r.Volume
    assert v["deger"] == pytest.approx(pay / payda) and len(v["seri"]) == 40


def test_hacim_profili(x):
    """Elle: hacmin %90'ı 100-101 arasında; en yoğun fiyat orada olmalı. Gerçek seride değer alanı hacmin en az %70'ini tutar."""
    from kurum import bolgeler
    gun = pd.bdate_range("2026-01-05", periods=20)
    alt = np.where(np.arange(20) < 10, 100.0, 110.0)
    d = pd.DataFrame(dict(Open=alt, High=alt + 1, Low=alt, Close=alt + .5, Volume=np.where(alt == 100, 9e6, 1e6)), index=gun)
    assert 100 <= bolgeler.profil(d)["poc"] <= 101
    p = bolgeler.profil(x)
    f, h = np.array(p["fiyat"]), np.array(p["hacim"])
    ic = (f >= p["val"]) & (f <= p["vah"])
    assert p["val"] <= p["poc"] <= p["vah"] and 0.70 <= h[ic].sum() / h.sum() < 0.85


# YouTube analistinin 21.12.2026 akşamı ekranında görünen TradingView değerleri (kullanıcının gönderdiği görüntülerden okundu)
TV = {"TUPRS": dict(Close=351.0, S20=331.49, S100=363.05, K21=342.97, BBU=352.46, BBL=310.51, RSI=57.71, RSIO=47.12, MACD=-1.83, MACDS=-4.76, MACDH=2.93),
      "ENJSA": dict(Close=106.4, S20=105.2, S100=111.1, K21=106.1, BBU=111.7, BBL=98.58, RSI=49.04, RSIO=41.12, MACD=-2.29, MACDS=-2.68, MACDH=0.39),
      "ASELS": dict(Close=358.5, S20=338.38, S50=340.06, S100=358.21, S200=366.46, K21=353.42, BBU=363.55, RSI=60.02, RSIO=53.57, MACD=3.86, MACDS=1.46, MACDH=2.40),
      "BIMAS": dict(Close=397.75, S20=376.18, S50=378.29, S200=382.17, BBU=398.34, RSI=60.78, RSIO=52.08, MACD=3.82, MACDS=0.80, MACDH=3.02)}


@pytest.mark.parametrize("s", TV)
def test_tradingview_ile_ayni(s):
    """Bağımsız kaynak: motorun göstergeleri TradingView ekranındaki değerlerle aynı çıkmalı."""
    from pathlib import Path
    d = pd.read_csv(Path(__file__).parent / "veri" / "tradingview_20261221.csv.gz", parse_dates=["gun"], index_col="gun")
    r = teknik.hazirla(d[d["sembol"] == s].drop(columns="sembol")).iloc[-1]
    for k, v in TV[s].items():
        assert abs(float(r[k]) - v) <= (.06 if v == round(v, 1) else .012), (s, k, float(r[k]), v)
