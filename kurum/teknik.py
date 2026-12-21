"""Teknik okuma: bir grafikten yalnız üç şey çıkarır: yön, seviyeler, senaryo planları.

Kural sayısı bilerek az. Formasyon, Fibonacci, harmonik, dalga sayımı YOK: bu projede ölçüldü, tutmadı ya da ölçülemedi.
Bütün seriler t gününde yalnız t'ye kadarki veriyle hesaplanır; dönüş noktası (pivot) ancak PIVOT gün sonra bilinir.
Göstergeler TradingView ile aynı formüllerdir (gostergeler.py). Yatırım tavsiyesi değildir.
"""
import numpy as np
import pandas as pd

import gostergeler as G

PIVOT = 5                 # dönüş noktası: iki yanında 5 mum
PENCERE = 250             # seviyelere bakılan süre (yaklaşık 1 yıl)
BOLGE_ATR = 0.6           # bir bölgenin en çok genişliği
EN_AZ_PUAN = 1.5          # bundan zayıf bölge söylenmez
ARA_ATR = 0.75            # iki bölge arasında en az boşluk
RO_MIN = 1.5              # 1 lira riske en az 1,5 lira kazanç yeri
UZAMA_ATR = 2.5           # 20 günlük ortalamadan bu kadar uzaksa kovalama
HACIM_KAT = 1.2
AD = {"S20": "20 günlük ortalama", "S50": "50 günlük ortalama", "S100": "100 günlük ortalama", "S200": "200 günlük ortalama",
      "K21": "Kaufman ortalaması", "BBU": "Bollinger üst bandı", "BBL": "Bollinger alt bandı", "ZIRVE": "bir yılın zirvesi",
      "DIP": "bir yılın dibi", "TREND": "trend çizgisi", "DONUS": "dönüş yeri"}
AGIRLIK = {"S20": 0.5, "S50": 1.0, "S100": 1.0, "S200": 1.5, "K21": 0.75, "BBU": 0.5, "BBL": 0.5, "ZIRVE": 1.5, "DIP": 1.5, "TREND": 1.5}


def hazirla(d):
    """OHLCV -> gösterge kolonları eklenmiş tablo (her satır yalnız geçmişi kullanır)."""
    x = d[["Open", "High", "Low", "Close", "Volume"]].astype(float).copy()
    c, h, l = x["Close"], x["High"], x["Low"]
    for n in (20, 50, 100, 200):
        x[f"S{n}"] = G.sma(c, n)
    x["K21"] = G.kaufman(c)
    _, x["BBU"], x["BBL"] = G.bollinger(c)
    x["RSI"] = G.rsi(c)
    x["RSIO"] = x["RSI"].rolling(14).mean()
    x["MACD"], x["MACDS"], x["MACDH"] = G.macd(c)
    x["ATR"] = G.gercek_aralik(x).ewm(alpha=1 / 14, adjust=False).mean()
    x["ZIRVE"], x["DIP"] = h.rolling(PENCERE, min_periods=60).max(), l.rolling(PENCERE, min_periods=60).min()
    x["HK"] = x["Volume"] / x["Volume"].shift(1).rolling(20).mean().replace(0, np.nan)
    x["EGIM200"] = x["S200"] / x["S200"].shift(20) - 1
    x["EGIM50"] = x["S50"] / x["S50"].shift(10) - 1
    w = 2 * PIVOT + 1
    x["TEPE"] = (h == h.rolling(w, center=True).max()) & (h > h.shift(1))      # i'de; i+PIVOT gününde bilinir
    x["CUKUR"] = (l == l.rolling(w, center=True).min()) & (l < l.shift(1))
    return x


def yon(x, i):
    """Ana yön (haftalar-aylar) ve kısa yön (günler). Değer: 1 yukarı, 0 kararsız, -1 aşağı."""
    r = x.iloc[i]
    c = r["Close"]
    if not np.isfinite(r["S200"]) or not np.isfinite(r["EGIM200"]):
        ana = 0
    else:
        ana = 1 if c > r["S200"] and r["S50"] > r["S200"] * 0.98 and r["EGIM200"] > 0 else -1 if c < r["S200"] and r["S50"] < r["S200"] else 0
    n = sum(c > r[k] for k in ("S20", "K21", "S50") if np.isfinite(r[k]))
    kisa = 1 if n == 3 else -1 if n == 0 else 0
    return ana, kisa


def _trend(x, i, tur):
    """En az iki dönüş noktasından geçen ve arada hiçbir kapanışın bozmadığı çizginin bugünkü değeri. Dönüş: (değer, i1, p1, i2, p2) ya da None.
    tur 'TEPE': düşen direnç; 'CUKUR': yükselen destek."""
    bas = max(0, i - 160)
    v, yn = x["High" if tur == "TEPE" else "Low"].to_numpy(), 1 if tur == "TEPE" else -1
    c, a = x["Close"].to_numpy(), x["ATR"].iloc[i]
    p = np.flatnonzero(x[tur].to_numpy()[bas:i - PIVOT + 1]) + bas
    iyi = None
    for n1, k1 in enumerate(p):
        for k2 in p[n1 + 1:]:
            if k2 - k1 < 15 or (v[k2] - v[k1]) * yn >= 0:
                continue
            e = (v[k2] - v[k1]) / (k2 - k1)
            t = np.arange(k1, i + 1)
            cz = v[k1] + e * (t - k1)
            if (((c[k1:i + 1] - cz) * yn) > 0.25 * a).any():
                continue
            dg = sum(abs(v[k] - (v[k1] + e * (k - k1))) <= 0.35 * a for k in p if k >= k1)
            s = (dg, k2)
            if iyi is None or s > iyi[0]:
                iyi = (s, (float(cz[-1]), int(k1), float(v[k1]), int(k2), float(v[k2])))
    return iyi[1] if iyi else None


def seviyeler(x, i, esik=EN_AZ_PUAN):
    """(direnç bölgeleri yakından uzağa, destek bölgeleri yakından uzağa, trend çizgileri).
    Bölge: alt, ust, puan, neden (metin listesi), donus (kaç kez dönülmüş)."""
    r, bas = x.iloc[i], max(0, i - PENCERE)
    c, a = r["Close"], r["ATR"]
    aday = [(float(r[k]), AGIRLIK[k], k) for k in ("S20", "S50", "S100", "S200", "K21", "BBU", "BBL", "ZIRVE", "DIP") if np.isfinite(r[k])]
    cizgi = {}
    for tur in ("TEPE", "CUKUR"):
        t = _trend(x, i, tur)
        if t:
            cizgi[tur] = t
            aday.append((t[0], AGIRLIK["TREND"], "TREND"))
    for tur, kol in (("TEPE", "High"), ("CUKUR", "Low")):
        for k in np.flatnonzero(x[tur].to_numpy()[bas:i - PIVOT + 1]) + bas:
            aday.append((float(x[kol].iat[k]), 0.5 + 0.5 * np.exp(-(i - k) / 120), "DONUS"))
    return _bolgele([z for z in aday if z[0] > c], a, 1, esik), _bolgele([z for z in aday if z[0] <= c], a, -1, esik), cizgi


def _bolgele(aday, a, yn, esik):
    kalan, out = sorted(aday), []
    while kalan:
        p = np.array([z[0] for z in kalan])
        w = np.array([z[1] for z in kalan])
        ku = np.r_[0, np.cumsum(w)]
        son = np.searchsorted(p, p + BOLGE_ATR * a, side="right")
        top = ku[son] - ku[:-1]
        j = int(np.argmax(top))
        if top[j] < esik:
            break
        grup = kalan[j:son[j]]
        lo, hi = grup[0][0], grup[-1][0]
        dn = sum(z[2] == "DONUS" for z in grup)
        nd = [AD[z[2]] for z in sorted(grup, key=lambda q: -q[1]) if z[2] != "DONUS"]
        if dn:
            nd.insert(0, f"{dn} kez dönülmüş" if dn > 1 else "eski dönüş yeri")
        out.append(dict(alt=lo, ust=hi, puan=float(top[j]), donus=dn, neden=nd))
        kalan = [z for z in kalan if z[0] < lo - ARA_ATR * a or z[0] > hi + ARA_ATR * a]
    return sorted(out, key=lambda b: yn * b["alt"])


def planlar(x, i, dr, ds):
    """Üç senaryo: yukarı kırılım, geri çekilme, aşağı kırılım. Fiyatlar yalnız bölgelerden; bölge yoksa ATR hedefi ('acik')."""
    r = x.iloc[i]
    c, a = float(r["Close"]), float(r["ATR"])
    out = {}

    def hedef(giris):
        """İlk engel hiç atlanmaz. Engel çok uzaksa 1-4 haftada ulaşılabilecek ara hedef yazılır (3 ve 5 ATR)."""
        h = [b["alt"] for b in dr if b["alt"] > giris][:2]
        h1 = min(h[0] if h else giris + 2 * a, giris + 3 * a)
        h2 = min(h[1] if len(h) > 1 else max(h1 + a, giris + 3 * a), giris + 5 * a)
        return h1, max(h1, h2), not h or h[0] > giris + 3 * a

    if dr:
        b = dr[0]
        g = b["ust"]
        zk = max(min(b["alt"] - 0.3 * a, g - a), g - 2 * a)
    else:
        b, g, zk = None, c, c - 1.5 * a
    h1, h2, ac = hedef(g)
    out["yukari"] = dict(bolge=b, giris=g, stop=zk, h1=h1, h2=h2, acik=ac)
    if ds:
        b = ds[0]
        g = b["ust"]
        zk = max(min(b["alt"] - 0.4 * a, g - a), g - 2 * a)
        h1, h2, ac = hedef(g)
        out["cekilme"] = dict(bolge=b, giris=g, stop=zk, h1=h1, h2=h2, acik=ac)
        out["asagi"] = dict(bolge=b, giris=b["alt"], h1=max(ds[1]["ust"], b["alt"] - 3 * a) if len(ds) > 1 else b["alt"] - 2 * a,
                             acik=len(ds) < 2 or ds[1]["ust"] < b["alt"] - 3 * a)
    for k in ("yukari", "cekilme"):
        if k in out:
            p = out[k]
            m = 0.004 * p["giris"]                                   # gidiş-dönüş komisyon ve kayma payı
            p["ro"] = (p["h1"] - p["giris"] - m) / (p["giris"] - p["stop"] + m)
            p["ro2"] = (0.5 * (p["h1"] + p["h2"]) - p["giris"] - m) / (p["giris"] - p["stop"] + m)
    return out


def oku(x, i=None):
    """hazirla() tablosunun i. günü için bütün teknik okuma."""
    i = len(x) - 1 if i is None else i
    r = x.iloc[i]
    dr, ds, cizgi = seviyeler(x, i)
    ana, kisa = yon(x, i)
    c, a = float(r["Close"]), float(r["ATR"])
    onceki = float(x["Close"].iloc[i - 1])
    return dict(tarih=x.index[i], fiyat=c, atr=a, degisim=c / onceki - 1, ana=ana, kisa=kisa, direnc=dr, destek=ds, cizgi=cizgi,
                plan=planlar(x, i, dr, ds), rsi=float(r["RSI"]), rsio=float(r["RSIO"]), macdh=float(r["MACDH"]), macd=float(r["MACD"]),
                macdh_once=float(x["MACDH"].iloc[i - 1]), hacim=float(r["HK"]) if np.isfinite(r["HK"]) else None,
                uzama=(c - r["S20"]) / a, yesil=bool(c > r["Open"]), dusuk=float(r["Low"]), ort={k: float(r[k]) for k in ("S20", "S50", "S100", "S200", "K21", "BBU", "BBL")})
