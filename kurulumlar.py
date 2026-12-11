"""Kurulum kütüphanesi (PLAN.md 2.3). Her kurulum ayrı ölçülür.

Her kurulum ozellikler.hazirla() çıktısını alıp her gün için
  VAR (bool), YON (+1 al / -1 sat-uzak dur), STOP
üretir. GIRIS = o günün kapanışı, HEDEF = GIRIS + YON × 1,5 × risk (risk/ödül 1,5 sabit).
Sinyal gün sonu kapanışla bilinir; ölçümde işleme ertesi gün açılışta girilir.

Canlı: tespit(x) → son gün görülen kurulumların listesi
Ölçüm: tara(x) → {ad: DataFrame(VAR, YON, GIRIS, STOP, HEDEF)}
"""
import numpy as np
import pandas as pd

from rejim import DUSEN, OYNAK, YATAY, YUKSELEN

RISK_ODUL = 1.5
MAKS_RISK_ATR = 4.0


def _onceki(s, n=1):
    return s.shift(n)


def trend_geri_cekilme(x):
    """Yükselen trendde EMA20/EMA50'ye dokunup güçlü kapanışla dönüş."""
    c, o, h, l, a = x["Close"], x["Open"], x["High"], x["Low"], x["ATR"]
    dokundu = (l <= x["EMA20"] * 1.005) | (l <= x["EMA50"] * 1.005)
    donus = (c > o) & (c > x["EMA20"]) & ((c - l) >= 0.6 * (h - l))
    var = (x["REJIM"] == YUKSELEN) & (x["EMA20"] > x["EMA50"]) & dokundu & donus
    return var, 1, np.minimum(l, _onceki(l)) - 0.2 * a


def asiri_satim_donus(x):
    """RSI(2) < 10 ve fiyat SMA200 üstünde (kısa vadeli aşırı satım)."""
    c, a = x["Close"], x["ATR"]
    return (x["RSI2"] < 10) & (c > x["SMA200"]), 1, c - 1.5 * a


def sikisma_kirilim(x):
    """Bollinger daralması (son 120 günün en dar %25'i) sonrası hacimli 20 günlük zirve kırılımı."""
    c, l, a = x["Close"], x["Low"], x["ATR"]
    bw = (x["BBu"] - x["BBl"]) / x["SMA20"]
    dar = bw.rolling(120, min_periods=60).rank(pct=True).shift(1) <= 0.25
    kirilim = c > _onceki(x["High"]).rolling(20).max()
    hacim = x["HACIM_ORAN"] > 1.5
    stop = np.maximum(l.rolling(5).min(), c - 2.5 * a) - 0.1 * a
    return dar & kirilim & hacim, 1, stop


def _fitil(x):
    rng = (x["High"] - x["Low"]).replace(0, np.nan)
    alt = (np.minimum(x["Open"], x["Close"]) - x["Low"]) / rng
    ust = (x["High"] - np.maximum(x["Open"], x["Close"])) / rng
    return alt, ust


def destekten_ret(x):
    """Dün güçlü desteği iğneyle test edip üstünde kapattı, bugün dünün tepesi üstünde kapanış (onay)."""
    alt, _ = _fitil(x)
    a1, s1, l1, c1, h1 = _onceki(x["ATR"]), _onceki(x["S1"]), _onceki(x["Low"]), _onceki(x["Close"]), _onceki(x["High"])
    dun = (l1 <= s1 + 0.3 * a1) & (c1 > s1) & (_onceki(alt) >= 0.4)
    return dun & (x["Close"] > h1), 1, s1 - 0.5 * a1


def direncten_ret(x):
    """Dün güçlü direnci iğneyle test edip altında kapattı, bugün dünün dibi altında kapanış."""
    _, ust = _fitil(x)
    a1, r1, h1, c1, l1 = _onceki(x["ATR"]), _onceki(x["R1"]), _onceki(x["High"]), _onceki(x["Close"]), _onceki(x["Low"])
    dun = (h1 >= r1 - 0.3 * a1) & (c1 < r1) & (_onceki(ust) >= 0.4)
    return dun & (x["Close"] < l1), -1, r1 + 0.5 * a1


def basarisiz_kirilim_asagi(x):
    """20 günlük dibin altına sarkıp aynı gün ya da ertesi gün geri üstüne dönme (ayı tuzağı)."""
    c, l, a = x["Close"], x["Low"], x["ATR"]
    dip = _onceki(l).rolling(20).min()
    ayni_gun = (l < dip) & (c > dip)
    ertesi = (_onceki(c) < _onceki(dip)) & (c > _onceki(dip))
    return ayni_gun | ertesi, 1, np.minimum(l, _onceki(l)) - 0.2 * a


def basarisiz_kirilim_yukari(x):
    """20 günlük zirvenin üstüne çıkıp aynı gün ya da ertesi gün altına dönme (boğa tuzağı)."""
    c, h, a = x["Close"], x["High"], x["ATR"]
    tepe = _onceki(h).rolling(20).max()
    ayni_gun = (h > tepe) & (c < tepe)
    ertesi = (_onceki(c) > _onceki(tepe)) & (c < _onceki(tepe))
    return ayni_gun | ertesi, -1, np.maximum(h, _onceki(h)) + 0.2 * a


def bosluk_devam(x):
    """En az 0,5 ATR yukarı boşlukla açılış ve gün boyu tutunma (devam eğilimi)."""
    c, o, h, l, a = x["Close"], x["Open"], x["High"], x["Low"], x["ATR"]
    bosluk = (o > _onceki(h)) & ((o - _onceki(c)) >= 0.5 * _onceki(a))
    return bosluk & (c >= o) & ((c - l) >= 0.5 * (h - l)), 1, l - 0.1 * a


def bosluk_dolma(x):
    """Yukarı boşluk açılışı tutunamadı (açılışın ve günün ortasının altında kapanış): dolma eğilimi."""
    c, o, h, l, a = x["Close"], x["Open"], x["High"], x["Low"], x["ATR"]
    bosluk = (o > _onceki(h)) & ((o - _onceki(c)) >= 0.5 * _onceki(a))
    return bosluk & (c < o) & ((c - l) < 0.5 * (h - l)), -1, h + 0.1 * a


def _uyumsuzluk(x, yon, n=3, en_az=5, en_cok=60):
    """Swing dipte fiyat daha düşük dip, RSI daha yüksek dip (pozitif) ya da tersi; ve seviyeye yakın."""
    fiy = (x["Low"] if yon > 0 else x["High"]).to_numpy(float)
    r = x["RSI"].to_numpy(float)
    a = x["ATR"].to_numpy(float)
    c = x["Close"].to_numpy(float)
    seviye = (x["S1"] if yon > 0 else x["R1"]).to_numpy(float)
    s200 = x["SMA200"].to_numpy(float)
    N = len(x)
    var = np.zeros(N, bool)
    stop = np.full(N, np.nan)
    piv = []
    for i in range(n, N - n):
        pencere = fiy[i - n:i + n + 1]
        if (yon > 0 and fiy[i] == pencere.min()) or (yon < 0 and fiy[i] == pencere.max()):
            piv.append(i)
    for k, i in enumerate(piv):
        t = i + n                      # pivot bu gün teyit olur
        onceki = [j for j in piv[:k] if en_az <= i - j <= en_cok]
        if not onceki or not np.isfinite(a[i]):
            continue
        j = onceki[-1]
        if yon > 0:
            ok = fiy[i] < fiy[j] and r[i] > r[j]
        else:
            ok = fiy[i] > fiy[j] and r[i] < r[j]
        yakin = (np.isfinite(seviye[i]) and abs(fiy[i] - seviye[i]) <= a[i]) or \
                (np.isfinite(s200[i]) and abs(fiy[i] - s200[i]) <= a[i])
        onay = c[t] > c[i] if yon > 0 else c[t] < c[i]
        if ok and yakin and onay:
            var[t] = True
            stop[t] = fiy[i] - 0.3 * a[i] if yon > 0 else fiy[i] + 0.3 * a[i]
    return pd.Series(var, index=x.index), yon, pd.Series(stop, index=x.index)


def uyumsuzluk_pozitif(x):
    """RSI pozitif uyumsuzluğu, sadece destek ya da SMA200 yakınında."""
    return _uyumsuzluk(x, 1)


def uyumsuzluk_negatif(x):
    """RSI negatif uyumsuzluğu, sadece direnç ya da SMA200 yakınında."""
    return _uyumsuzluk(x, -1)


def holy_grail(x):
    """ADX > 30 ve yükseliyor, +DI > -DI, EMA20'ye geri çekilme (L. Raschke)."""
    c, l, a = x["Close"], x["Low"], x["ATR"]
    adx_ = x["ADX"]
    var = (adx_ > 30) & (adx_ >= adx_.shift(5)) & (x["PDI"] > x["MDI"]) & (l <= x["EMA20"] * 1.005) & (c > x["EMA20"])
    return var, 1, np.minimum(l, _onceki(l)) - 0.2 * a


def pocket_pivot(x):
    """Yükselen gün hacmi, son 10 günün en büyük düşüş günü hacminden fazla; fiyat SMA50 üstünde."""
    c, o, v, a = x["Close"], x["Open"], x["Volume"], x["ATR"]
    dusus_hacmi = v.where(c < o, 0).shift(1).rolling(10).max()
    var = (c > o) & (c > _onceki(c)) & (v > dusus_hacmi) & (dusus_hacmi > 0) & (c > x["SMA50"])
    return var, 1, c - 1.5 * a


def td9_alis(x):
    """TD Sequential alış kurulumu: 9 gün üst üste kapanış, 4 gün önceki kapanışın altında."""
    c, l, a = x["Close"], x["Low"], x["ATR"]
    asagi = (c < c.shift(4)).astype(int)
    sayac = asagi.groupby((asagi == 0).cumsum()).cumsum()
    return sayac == 9, 1, l.rolling(9).min() - 0.1 * a


KURULUMLAR = {
    "trend_geri_cekilme": ("Trendde geri çekilme", trend_geri_cekilme),
    "asiri_satim_donus": ("Kısa vadeli aşırı satım dönüşü", asiri_satim_donus),
    "sikisma_kirilim": ("Sıkışma sonrası kırılım", sikisma_kirilim),
    "destekten_ret": ("Destekten dönüş", destekten_ret),
    "direncten_ret": ("Dirençten ret", direncten_ret),
    "basarisiz_kirilim_asagi": ("Başarısız aşağı kırılım (ayı tuzağı)", basarisiz_kirilim_asagi),
    "basarisiz_kirilim_yukari": ("Başarısız yukarı kırılım (boğa tuzağı)", basarisiz_kirilim_yukari),
    "bosluk_devam": ("Boşluk sonrası devam", bosluk_devam),
    "bosluk_dolma": ("Tutunamayan boşluk", bosluk_dolma),
    "uyumsuzluk_pozitif": ("Pozitif uyumsuzluk (destekte)", uyumsuzluk_pozitif),
    "uyumsuzluk_negatif": ("Negatif uyumsuzluk (dirençte)", uyumsuzluk_negatif),
    "holy_grail": ("Güçlü trendde EMA20 dokunuşu", holy_grail),
    "pocket_pivot": ("Cep pivotu (hacimli yükseliş)", pocket_pivot),
    "td9_alis": ("TD 9 alış (yorulan düşüş)", td9_alis),
}

# Ölçümden önceki varsayım: her kurulumun çalışması beklenen rejimler. Ölçümde gerçek rejim tablosu çıkar.
VARSAYILAN_REJIM = {
    "trend_geri_cekilme": [YUKSELEN], "holy_grail": [YUKSELEN], "pocket_pivot": [YUKSELEN],
    "sikisma_kirilim": [YUKSELEN, YATAY], "asiri_satim_donus": [YATAY, YUKSELEN],
    "destekten_ret": [YATAY, YUKSELEN], "direncten_ret": [YATAY, DUSEN],
    "basarisiz_kirilim_asagi": [YATAY, YUKSELEN], "basarisiz_kirilim_yukari": [YATAY, DUSEN],
    "bosluk_devam": [YUKSELEN], "bosluk_dolma": [YATAY, DUSEN, OYNAK],
    "uyumsuzluk_pozitif": [YATAY, DUSEN], "uyumsuzluk_negatif": [YATAY, YUKSELEN], "td9_alis": [YATAY, DUSEN],
}


def tara(x, adlar=None):
    """Her kurulum için her günün VAR/YON/GIRIS/STOP/HEDEF tablosu."""
    out = {}
    c, a = x["Close"], x["ATR"]
    for ad in adlar or KURULUMLAR:
        var, yon, stop = KURULUMLAR[ad][1](x)
        var = pd.Series(var, index=x.index).fillna(False).astype(bool)
        stop = pd.Series(stop, index=x.index).astype(float)
        risk = (c - stop) * yon
        gecerli = var & (risk > 0) & (risk <= MAKS_RISK_ATR * a) & a.notna()
        out[ad] = pd.DataFrame({"VAR": gecerli, "YON": yon, "GIRIS": c, "STOP": stop.where(gecerli),
                                "HEDEF": (c + yon * RISK_ODUL * risk).where(gecerli)}, index=x.index)
    return out


def tespit(x, adlar=None):
    """Son gün görülen kurulumlar: [{"ad", "baslik", "var", "yon", "giris", "stop", "hedef"}]."""
    sonuc = []
    for ad, df in tara(x, adlar).items():
        s = df.iloc[-1]
        if bool(s["VAR"]):
            sonuc.append({"ad": ad, "baslik": KURULUMLAR[ad][0], "var": True, "yon": int(s["YON"]),
                          "giris": float(s["GIRIS"]), "stop": float(s["STOP"]), "hedef": float(s["HEDEF"])})
    return sonuc
