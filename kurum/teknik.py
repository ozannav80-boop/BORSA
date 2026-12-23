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
ESIK = {1: (0.75, 1.5, 3.0), 2: (0.75, 2.3, 4.1)}       # bölge puanı: haritada göster, orta (plan kurulur), güçlü
SURUM = 2                 # seviye sürümü: 1 = RAPOR_39, 2 = ara dönüşler ve hacim yığılması da sayılır (PLAN.md 50)
ARA_ATR = {1: 0.75, 2: 0.35}          # iki bölge arasında en az boşluk
KUCUK = 2                 # ara dönüş: iki yanında 2 mum; büyük dönüşün yarısı kadar sayılır
HACIM_GUN, HACIM_KUTU = 120, 60
RO_MIN = 1.5              # 1 lira riske en az 1,5 lira kazanç yeri
UZAMA_ATR = 2.5           # 20 günlük ortalamadan bu kadar uzaksa kovalama
HACIM_KAT = 1.2
AD = {"S20": "20 günlük ortalama", "S50": "50 günlük ortalama", "S100": "100 günlük ortalama", "S200": "200 günlük ortalama",
      "K21": "Kaufman ortalaması", "BBU": "Bollinger üst bandı", "BBL": "Bollinger alt bandı", "ZIRVE": "bir yılın zirvesi",
      "DIP": "bir yılın dibi", "TREND": "trend çizgisi", "DONUS": "dönüş yeri", "ARA": "ara dönüş yeri", "POC": "en çok işlem gören fiyat", "YIGIN": "işlemlerin yığıldığı yer"}
AGIRLIK = {"S20": 0.5, "S50": 1.0, "S100": 1.0, "S200": 1.5, "K21": 0.75, "BBU": 0.5, "BBL": 0.5, "ZIRVE": 1.5, "DIP": 1.5, "TREND": 1.5, "POC": 1.0, "YIGIN": 0.75}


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
    w = 2 * KUCUK + 1
    x["ATEPE"] = (h == h.rolling(w, center=True).max()) & (h > h.shift(1)) & ~x["TEPE"]        # i'de; i+KUCUK gününde bilinir
    x["ACUKUR"] = (l == l.rolling(w, center=True).min()) & (l < l.shift(1)) & ~x["CUKUR"]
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


def hacim_yerleri(x, i):
    """Son 120 günlük yaklaşık hacim profilinden (mumun hacmi alt-üst arasına eşit dağılır) en yoğun fiyat ve yığılma tepeleri."""
    b = max(0, i - HACIM_GUN + 1)
    h, l, v = (x[k].to_numpy()[b:i + 1] for k in ("High", "Low", "Volume"))
    lo, hi = l.min(), h.max()
    if not v.sum() > 0 or not hi > lo:
        return []
    k = np.linspace(lo, hi, HACIM_KUTU + 1)
    p = (np.clip(np.minimum(h[:, None], k[1:]) - np.maximum(l[:, None], k[:-1]), 0, None) * (v / np.maximum(h - l, 1e-9))[:, None]).sum(axis=0)
    m, d = (k[:-1] + k[1:]) / 2, np.convolve(p, [.25, .5, .25], mode="same")
    t = np.flatnonzero((d[1:-1] > d[:-2]) & (d[1:-1] >= d[2:]) & (d[1:-1] > 1.25 * d.mean())) + 1
    en = int(p.argmax())
    return [(float(m[en]), AGIRLIK["POC"], "POC")] + [(float(m[j]), AGIRLIK["YIGIN"], "YIGIN") for j in t if abs(j - en) > 1]


def seviyeler(x, i, esik=None):
    """(direnç bölgeleri yakından uzağa, destek bölgeleri yakından uzağa, trend çizgileri).
    Bölge: alt, ust, puan, neden (metin listesi), donus (kaç kez dönülmüş)."""
    esik = ESIK[SURUM][1] if esik is None else esik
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
    if SURUM >= 2:                                                                # büyük dönüş sonradan ara dönüşten çıkar: i gününde bilinen ne ise o sayılır
        for tur, ara, kol in (("TEPE", "ATEPE", "High"), ("CUKUR", "ACUKUR", "Low")):
            b, ar = x[tur].to_numpy()[bas:i - KUCUK + 1], x[ara].to_numpy()[bas:i - KUCUK + 1]
            for k in np.flatnonzero(ar | (b & (np.arange(bas, i - KUCUK + 1) > i - PIVOT))) + bas:
                aday.append((float(x[kol].iat[k]), 0.5 * (0.5 + 0.5 * np.exp(-(i - k) / 120)), "ARA"))
        aday += hacim_yerleri(x, i)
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
        if top[j] < esik - 1e-9:                                                 # tam eşikteki tek çizgi ondalık artığı yüzünden bir gün görünüp bir gün kaybolmasın
            break
        grup = kalan[j:son[j]]
        lo, hi = grup[0][0], grup[-1][0]
        dn = sum(z[2] == "DONUS" for z in grup)
        ar = sum(z[2] == "ARA" for z in grup)
        nd = list(dict.fromkeys(AD[z[2]] for z in sorted(grup, key=lambda q: -q[1]) if z[2] not in ("DONUS", "ARA")))
        if ar:
            nd.insert(0, f"{ar} küçük tepe/dip" if ar > 1 else "küçük bir tepe/dip")
        if dn:
            nd.insert(0, f"{dn} eski tepe/dip" if dn > 1 else "eski bir tepe/dip")
        out.append(dict(alt=lo, ust=hi, puan=float(top[j]), donus=dn, neden=nd))
        kalan = [z for z in kalan if z[0] < lo - ARA_ATR[SURUM] * a or z[0] > hi + ARA_ATR[SURUM] * a]
    return sorted(out, key=lambda b: yn * b["alt"])


def _hedefler(giris, a, dr):
    """İlk engel hiç atlanmaz. Engel çok uzaksa 1-4 haftada ulaşılabilecek ara hedef yazılır (3 ve 5 ATR). Dönüş: (h1, h2, açık mı)."""
    h = [b["alt"] for b in dr if b["alt"] > giris][:2]
    h1 = min(h[0] if h else giris + 2 * a, giris + 3 * a)
    h2 = min(h[1] if len(h) > 1 else max(h1 + a, giris + 3 * a), giris + 5 * a)
    return h1, max(h1, h2), not h or h[0] > giris + 3 * a


def _oranlar(p):
    m = 0.004 * p["giris"]                                           # gidiş-dönüş komisyon ve kayma payı
    p["ro"] = (p["h1"] - p["giris"] - m) / (p["giris"] - p["stop"] + m)
    p["ro2"] = (0.5 * (p["h1"] + p["h2"]) - p["giris"] - m) / (p["giris"] - p["stop"] + m)
    return p


YAKIN_ATR = (0.5, 2.0)     # yakın geri çekilme: destek fiyatın bu kadar ATR altında olmalı (PLAN.md 54; sonuçtan sonra oynatılmaz)


def yakin_cekilme(c, a, dr, ds):
    """Asıl plan uzaktayken yakındaki ara desteğe geri çekilme planı ya da None. dr, ds: en düşük eşikle (ESIK[0]) bulunan bütün bölgeler, yakından uzağa.
    Stop ve hedef formülü asıl planla aynıdır; hedefler yalnız orta ve güçlü dirençlerdir. Kararı değiştirmez (PLAN.md 54)."""
    orta = ESIK[SURUM][1]
    b = next((z for z in ds if YAKIN_ATR[0] * a <= c - z["ust"] <= YAKIN_ATR[1] * a), None)
    if b is None or b["puan"] >= orta or any(z["puan"] >= orta and z["ust"] > b["ust"] for z in ds):
        return None
    g = b["ust"]
    h1, h2, ac = _hedefler(g, a, [z for z in dr if z["puan"] >= orta])
    return _oranlar(dict(bolge=b, giris=g, stop=max(min(b["alt"] - 0.4 * a, g - a), g - 2 * a), h1=h1, h2=h2, acik=ac))


YAKIN_GUN = 10             # yakın geri çekilme planı kurulduğu günün fiyatlarıyla bu kadar işlem günü geçerlidir (PLAN.md 54, T12b)


def yakin_gun(x, k):
    """k. günün kapanışında kurulan yakın geri çekilme planı (yalnız geçmişi kullanır) ya da None."""
    dr, ds, _ = seviyeler(x, k, ESIK[SURUM][0])
    return yakin_cekilme(float(x["Close"].iloc[k]), float(x["ATR"].iloc[k]), dr, ds)


def gecerli_yakin(x, i, sure=YAKIN_GUN, planlar=None):
    """i. gün hâlâ geçerli olan en son plan: son `sure` günde kurulmuş, arada stop altında kapanış ya da ilk hedef görülmemiş. planlar: hesaplananları saklar.
    Dönüş plana 'kuruldu' (kaçıncı gün) ekler. i = len(x) yarın için geçerli planı verir."""
    planlar = {} if planlar is None else planlar
    h, c = x["High"].to_numpy(), x["Close"].to_numpy()
    for k in range(i - 1, max(i - 1 - sure, 0), -1):
        if k not in planlar:
            planlar[k] = yakin_gun(x, k)
        p = planlar[k]
        if p and not (c[k + 1:i] <= p["stop"]).any() and not (h[k + 1:i] >= p["h1"]).any():
            return {**p, "kuruldu": k}
    return None


TABAN_GUN, TABAN_ATR, TABAN_N, TABAN_UZAK = (10, 4), 0.5, 4, 0.25     # PLAN.md 55; sonuçtan sonra oynatılmaz


def yeni_taban(x, i, ds):
    """Son günlerde aynı yerde tutunan dipler: tepe/dip onayı beklemeyen, HENÜZ ONAYLANMAMIŞ taban ya da None. ds: haritadaki destekler (zaten varsa yazılmaz).
    Yalnız i. güne kadarki kapanmış mumları kullanır; plan, stop ve karar buna dayanmaz."""
    a, c, low = float(x["ATR"].iloc[i]), float(x["Close"].iloc[i]), x["Low"].to_numpy()[:i + 1]
    if not np.isfinite(a) or a <= 0:
        return None
    for n in range(TABAN_GUN[0], TABAN_GUN[1] - 1, -1):
        d = low[-n:]
        alt = d.min()
        ic = d[d <= alt + TABAN_ATR * a]
        if len(ic) < TABAN_N:
            continue
        ust = float(ic.max())
        if c <= ust or any(max(b["alt"] - ust, alt - b["ust"], 0) < TABAN_UZAK * a for b in ds):
            return None
        return dict(alt=float(alt), ust=ust, gun=n, adet=len(ic))
    return None


def planlar(x, i, dr, ds):
    """Üç senaryo: yukarı kırılım, geri çekilme, aşağı kırılım. Fiyatlar yalnız bölgelerden; bölge yoksa ATR hedefi ('acik')."""
    r = x.iloc[i]
    c, a = float(r["Close"]), float(r["ATR"])
    out = {}

    def hedef(giris):
        return _hedefler(giris, a, dr)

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
            _oranlar(out[k])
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
