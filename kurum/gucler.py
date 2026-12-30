"""Trend, momentum, hacim, oynaklık ve göreli güç: her aile tek bir oy verir (aynı bilgi iki kez sayılmaz).

Her fonksiyon {oy: -1..+1 | None, ...ölçülen değerler} döndürür. Oy bir tariftir, başarı olasılığı değildir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import gostergeler as G
from kurum.anlam import BUYUK_HACIM
from rejim import hizala


def _s(v) -> float | None:
    return float(v) if v is not None and np.isfinite(v) else None


def trend(x: pd.DataFrame) -> dict:
    c = x["Close"]
    ema = {n: G.ema(c, n) for n in (9, 20, 50, 100, 200)}
    adx, pdi, mdi = G.adx(x)
    ly = np.log(c.tail(60).to_numpy())
    t = np.arange(len(ly))
    b, a = np.polyfit(t, ly, 1)
    tah = a + b * t
    r2 = 1 - ((ly - tah) ** 2).sum() / max(((ly - ly.mean()) ** 2).sum(), 1e-12)
    ust = c > G.sma(c, 50)                                                                 # ekranda ve yorumda görünen 50 günlük ortalama
    yas = int((ust[::-1] == ust.iloc[-1]).cumprod().sum())                                 # kaç gündür aynı tarafta
    e20, e20o = float(ema[20].iloc[-1] / ema[20].iloc[-6] - 1), float(ema[20].iloc[-6] / ema[20].iloc[-11] - 1)
    son = [float(ema[n].iloc[-1]) for n in (20, 50, 200)]
    dizilis = 1 if son[0] > son[1] > son[2] else -1 if son[0] < son[1] < son[2] else 0
    yay = 2 * float(np.std(ly - tah))
    kanal = dict(gun=len(ly), ust0=float(np.exp(tah[0] + yay)), alt0=float(np.exp(tah[0] - yay)), ust=float(np.exp(tah[-1] + yay)), alt=float(np.exp(tah[-1] - yay)))
    kanal["yer"] = float((c.iloc[-1] - kanal["alt"]) / (kanal["ust"] - kanal["alt"])) if kanal["ust"] > kanal["alt"] else .5
    p = np.sign(c.iloc[-1] / son[2] - 1) * 0.4 + dizilis * 0.3 + np.clip(b * 60 / 0.15, -1, 1) * r2 * 0.3
    ax = _s(adx.iloc[-1])
    return dict(oy=float(np.clip(p, -1, 1)), adx=ax, di_fark=_s(pdi.iloc[-1] - mdi.iloc[-1]), guc="güçlü" if (ax or 0) >= 25 else "orta" if (ax or 0) >= 18 else "zayıf",
                egim60=float(np.expm1(b * 60)), r2=float(r2), yas=yas, yas_yon=1 if ust.iloc[-1] else -1, dizilis=dizilis,
                hiz="hızlanıyor" if abs(e20) > abs(e20o) * 1.15 and e20 * e20o > 0 else "yavaşlıyor" if abs(e20) < abs(e20o) * 0.85 and e20 * e20o > 0 else "yön değiştiriyor" if e20 * e20o < 0 else "sabit",
                ema={n: float(s.iloc[-1]) for n, s in ema.items()}, kanal=kanal)


def uyumsuzluk(x: pd.DataFrame, rsi: pd.Series, n: int = 5, en_yeni: int = 25) -> dict | None:
    """Yalnız onaylı iki dönüş noktası arasında. Klasik: fiyat yeni uç, RSI değil. Gizli: tersi (trend devamı)."""
    h, l, c, r = x["High"].to_numpy(), x["Low"].to_numpy(), x["Close"].to_numpy(), rsi.to_numpy()
    N = len(x)
    out = []
    for v, y in ((h, 1), (l, -1)):
        s = pd.Series(v * y)
        p = np.flatnonzero((s == s.rolling(2 * n + 1, center=True).max()).to_numpy())
        p = [i for k, i in enumerate(p) if k == 0 or i - p[k - 1] > 1]
        if len(p) < 2:
            continue
        a, b = p[-2], p[-1]
        if N - 1 - b > en_yeni or not 5 <= b - a <= 60 or not np.isfinite(r[a]):
            continue
        if (y * (c[b + 1:] - v[b]) > 0).any():                                    # fiyat o tepenin üstünde (dibin altında) kapandı: uyumsuzluk bozuldu (30.12.2026 taraması: 14 hissede hâlâ yazıyordu)
            continue
        fiyat, mom = np.sign(v[b] / v[a] - 1) if abs(v[b] / v[a] - 1) > 0.005 else 0, r[b] - r[a]
        if fiyat == y and y * mom < -3:
            out.append(dict(tur="negatif" if y > 0 else "pozitif", gizli=False, yon=-y, i=b))
        elif fiyat == -y and y * mom > 3:
            out.append(dict(tur="gizli negatif" if y > 0 else "gizli pozitif", gizli=True, yon=-y, i=b))
    if not out:
        return None
    e = max(out, key=lambda z: z["i"])
    return {**e, "tarih": x.index[e["i"]]}


def momentum(x: pd.DataFrame, rejim_yonu: int = 0) -> dict:
    c = x["Close"]
    rsi = G.rsi(c)
    m, s, h = G.macd(c)
    k, dd = G.stoch(x)
    roc = c.pct_change(10)
    r, ro = float(rsi.iloc[-1]), float(rsi.rolling(14).mean().iloc[-1])
    uy = uyumsuzluk(x, rsi)
    h3 = float(h.iloc[-1] - h.iloc[-4])
    p = np.clip((r - 50) / 20, -1, 1) * 0.5 + np.sign(h.iloc[-1]) * 0.25 + np.sign(h3) * 0.25
    if uy and not uy["gizli"]:
        p += 0.25 * uy["yon"]
    p = float(np.clip(p, -1, 1))
    taraf = 1 if p > .25 else -1 if p < -.25 else 0                              # MACD farkı artıyorsa alıcı hızlanır, satıcı yavaşlar
    h1, gun = float(h.iloc[-1] - h.iloc[-2]), float(c.iloc[-1] - c.iloc[-2]) * taraf      # ECILC 24.12.2026: %10 yükseldiği gün "satıcı hızlanıyor" yazıyordu; üç günlük yönü son gün tersine çevirdiyse öyle denir
    at = float(G.gercek_aralik(x).ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])       # MACD geç döner: fiyat son gün yarım günlük oynamadan çok ters gittiyse o da ters gündür (BARMA 24.12.2026: %4 yükselen gün)
    ters = h1 * h3 < 0 and abs(h1) >= .5 * abs(h3) or (gun <= -.5 * at if h3 * taraf > 0 else gun >= .5 * at)
    degisim = ("yukarı eğiliyor" if h3 > 0 else "aşağı eğiliyor") if not taraf else ("hızlanıyordu ama son gün hız kesti" if ters else "hızlanıyor") if h3 * taraf > 0 else "yavaşlıyordu ama son gün yeniden hızlandı" if ters else "yavaşlıyor"
    asiri = None
    if r >= 70:
        asiri = "güçlü trendde normal" if rejim_yonu > 0 else "yorulma belirtisi"
    elif r <= 30:
        asiri = "düşüş trendinde uzun sürebilir" if rejim_yonu < 0 else "tepki yeri olabilir"
    return dict(oy=p, rsi=r, rsi_ort=ro, macd=float(m.iloc[-1]), macd_sinyal=float(s.iloc[-1]), macd_hist=float(h.iloc[-1]), stok=_s(k.iloc[-1]),
                roc10=_s(roc.iloc[-1]), degisim=degisim, egim3=h3, uyumsuzluk=uy, asiri=asiri)


def hacim(x: pd.DataFrame, var: bool = True) -> dict:
    if not var:
        return dict(oy=None, var=False)
    c, h, l, v = x["Close"], x["High"], x["Low"], x["Volume"]
    ort = v.shift(1).rolling(20).mean()
    rv = v / ort.replace(0, np.nan)
    mfm = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    cmf = (mfm.fillna(0) * v).rolling(20).sum() / v.rolling(20).sum().replace(0, np.nan)
    tp = (h + l + c) / 3
    yon = tp.diff()
    mp, mn = (tp * v).where(yon > 0, 0).rolling(14).sum(), (tp * v).where(yon < 0, 0).rolling(14).sum()
    mfi = 100 * mp / (mp + mn).replace(0, np.nan)
    obv = G.obv(x)
    g = c.diff().tail(20)
    vy, vd = float(v.tail(20)[g > 0].mean()), float(v.tail(20)[g < 0].mean())
    oran = vy / vd if vd and np.isfinite(vy) and np.isfinite(vd) else None
    ot = float(obv.iloc[-1] - obv.rolling(20).mean().iloc[-1])
    p = np.clip((cmf.iloc[-1] if np.isfinite(cmf.iloc[-1]) else 0) / 0.2, -1, 1) * 0.4 + (np.clip(np.log(oran) / 0.4, -1, 1) * 0.4 if oran else 0) + np.sign(ot) * 0.2
    buyuk = [dict(tarih=t, kat=float(rv[t]), yon=1 if x["Close"][t] > x["Open"][t] else -1) for t in rv.tail(20).index[rv.tail(20) >= BUYUK_HACIM]]
    son5 = c.iloc[-1] / c.iloc[-6] - 1
    sessiz = bool(son5 < 0 and v.tail(5).mean() < ort.iloc[-5])
    return dict(oy=float(np.clip(p, -1, 1)), var=True, bugun=_s(rv.iloc[-1]), cmf=_s(cmf.iloc[-1]), mfi=_s(mfi.iloc[-1]), yukselis_dusus=oran, obv_yon=int(np.sign(ot)),
                buyuk=buyuk, sessiz_dusus=sessiz)


def oynaklik(x: pd.DataFrame) -> dict:
    c = x["Close"]
    tr = G.gercek_aralik(x)
    a = tr.ewm(alpha=1 / 14, adjust=False).mean()
    orta, u, d = G.bollinger(c)
    bg = (u - d) / orta
    e20 = G.ema(c, 20)
    sik = (u < e20 + 1.5 * a) & (d > e20 - 1.5 * a)                                         # Bollinger, Keltner'in içinde
    sira = bg.tail(250).rank(pct=True).iloc[-1]
    r = np.log(c).diff()
    ay = a / c
    return dict(oy=None, atr=float(a.iloc[-1]), atr_yuzde=float(ay.iloc[-1]), bant_sira=_s(sira), sikisma=bool(sik.iloc[-1]), sikisma_gun=int((sik[::-1].cumprod()).sum()),
                genisleme=bool(tr.tail(5).mean() > 1.4 * tr.tail(60).mean()), yillik=float(r.tail(20).std() * np.sqrt(252)), atr_sira=_s(ay.tail(250).rank(pct=True).iloc[-1]),
                anormal=bool(tr.iloc[-1] > 2.5 * a.iloc[-2]))


def goreli(x: pd.DataFrame, endeks: pd.DataFrame | None, sektor: dict[str, pd.Series] | None = None, sektor_endeks: tuple[str, pd.Series] | None = None) -> dict:
    """XU100'e ve (varsa) aynı sektörün ortalamasına göre fark. Sektör: {sembol: kapanış}."""
    if endeks is None or len(endeks) < 130:
        return dict(oy=None, var=False)
    c = x["Close"]
    e = hizala(endeks["Close"], x.index)
    f = {n: float((c.iloc[-1] / c.iloc[-1 - n]) - (e.iloc[-1] / e.iloc[-1 - n])) for n in (5, 20, 60, 120)}
    oran = c / e
    es = {n: float(e.iloc[-1] / e.iloc[-1 - n] - 1) for n in (20, 60)}
    s200 = e.rolling(200).mean()
    out = dict(oy=float(np.clip(f[20] / 0.10, -1, 1) * 0.4 + np.clip(f[60] / 0.20, -1, 1) * 0.6), var=True, fark=f, endeks=es,
               endeks_yon=0 if not np.isfinite(s200.iloc[-1]) else 1 if e.iloc[-1] > s200.iloc[-1] and s200.iloc[-1] > s200.iloc[-21] else -1 if e.iloc[-1] < s200.iloc[-1] else 0,
               oran_zirve=bool(oran.iloc[-1] >= oran.tail(120).max() * 0.995), sektor=None, sektor_endeks=None)
    if sektor_endeks and len(sektor_endeks[1].dropna()) > 80:
        q = hizala(sektor_endeks[1].dropna(), x.index)
        if np.isfinite(q.iloc[-61]):
            out["sektor_endeks"] = dict(ad=sektor_endeks[0], fark={n: float(c.iloc[-1] / c.iloc[-1 - n] - q.iloc[-1] / q.iloc[-1 - n]) for n in (20, 60)}, yon60=float(q.iloc[-1] / q.iloc[-61] - 1))
    if sektor and len(sektor) >= 3:
        sg = [float(s.dropna().iloc[-1] / s.dropna().iloc[-61] - 1) for s in sektor.values() if len(s.dropna()) > 61]
        if len(sg) >= 3:
            out["sektor"] = dict(n=len(sg), fark60=float(c.iloc[-1] / c.iloc[-61] - 1 - np.median(sg)))
    return out
