"""Teknik göstergeler: tek gerçek kaynak.

Bütün göstergeler burada hesaplanır; panel (yatirim_paneli.py) ve hisse_analiz.py buradan içe aktarır.
Sadece numpy/pandas kullanır (streamlit'e bağımlı değildir), böylece testlerden ve ölçüm betiklerinden
doğrudan çağrılabilir.

Geleceği görme yasağı: her gösterge t günündeki değeri yalnızca t gününe kadarki veriyle hesaplar
(rolling/ewm/shift(+n)). tests/test_gelecegi_gormuyor.py bunu doğrular.

Not (Aşama 0): Davranışı değiştirmemek için iki eski varyant parametre olarak korunuyor:
  - rsi(yontem="sma"): hisse_analiz.teknik()'in kullandığı basit ortalamalı RSI.
  - rsi(kayip_sifirsa_nan=True): walk-forward testindeki (_a1_rsi) davranış.
Tek Wilder sürümüne geçiş Aşama 3'te yapılacak.
"""
import numpy as np
import pandas as pd


def sma(c, n):
    """Basit hareketli ortalama."""
    return c.rolling(n).mean()


def ema(c, n):
    """Üssel hareketli ortalama (span=n, adjust=False)."""
    return c.ewm(span=n, adjust=False).mean()


def rsi(c, n=14, yontem="wilder", kayip_sifirsa_nan=False):
    """Göreceli güç endeksi.

    yontem="wilder": Wilder yumuşatması (ewm alpha=1/n). Panelin varsayılanı.
    yontem="sma":    kazanç/kayıp n günlük basit ortalaması (hisse_analiz.teknik() bunu kullanır).
    kayip_sifirsa_nan=True: ortalama kayıp 0 ise RSI 100 yerine NaN döner.
    """
    d = c.diff()
    kazanc, kayip = d.clip(lower=0), -d.clip(upper=0)
    if yontem == "wilder":
        up = kazanc.ewm(alpha=1 / n, adjust=False).mean()
        dn = kayip.ewm(alpha=1 / n, adjust=False).mean()
    elif yontem == "sma":
        up, dn = kazanc.rolling(n).mean(), kayip.rolling(n).mean()
    else:
        raise ValueError(f"Bilinmeyen RSI yöntemi: {yontem}")
    if kayip_sifirsa_nan:
        dn = dn.replace(0, np.nan)
    return 100 - 100 / (1 + up / dn)


def macd(c, hizli=12, yavas=26, sinyal=9):
    """(MACD çizgisi, sinyal çizgisi, histogram)."""
    line = c.ewm(span=hizli, adjust=False).mean() - c.ewm(span=yavas, adjust=False).mean()
    sig = line.ewm(span=sinyal, adjust=False).mean()
    return line, sig, line - sig


def bollinger(c, n=20, k=2):
    """(orta, üst, alt). TradingView (ta.bb) tanımı: basit ortalama ± k × standart sapma (bölen n).

    Her pencere ayrı hesaplanır: pandas'ın kayan sapması, çok eski düzeltilmiş dev fiyatlardan kalan yuvarlama hatasını
    bugüne taşıyordu (OYAKC 21.12.2026 üst bant 18,45 yerine 33,40 çıkıyordu).
    """
    v = c.to_numpy(dtype=float)
    orta, sapma = np.full(len(v), np.nan), np.full(len(v), np.nan)
    if len(v) >= n:
        p = np.lib.stride_tricks.sliding_window_view(v, n)
        orta[n - 1:], sapma[n - 1:] = p.mean(axis=1), p.std(axis=1)
    orta, sapma = pd.Series(orta, index=c.index), pd.Series(sapma, index=c.index)
    return orta, orta + k * sapma, orta - k * sapma


def kaufman(c, n=21, hizli=0.666, yavas=0.0645):
    """Kaufman uyarlanır ortalaması. Katsayılar TradingView'de yaygın kullanılan yuvarlanmış değerler (2/3 ve 2/31); yalnız çizim için."""
    v = c.to_numpy(dtype=float)
    yol = np.concatenate([[0.0], np.cumsum(np.abs(np.diff(v)))]) if len(v) else v
    out = v.copy()
    for i in range(1, len(v)):
        t = yol[i] - yol[i - n] if i >= n else 0.0
        a = ((abs(v[i] - v[i - n]) / t if t > 0 else 0.0) * (hizli - yavas) + yavas) ** 2
        out[i] = out[i - 1] + a * (v[i] - out[i - 1])
    out[:n] = np.nan
    return pd.Series(out, index=c.index)


def gercek_aralik(d):
    """Gerçek aralık (True Range)."""
    c = d["Close"]
    return pd.concat([d["High"] - d["Low"], (d["High"] - c.shift()).abs(),
                      (d["Low"] - c.shift()).abs()], axis=1).max(axis=1)


_tr = gercek_aralik  # eski isim


def atr(d, n=14):
    """Ortalama gerçek aralık: TR'nin n günlük basit ortalaması (mevcut davranış)."""
    return gercek_aralik(d).rolling(n).mean()


def stoch(d, n=14):
    """Yavaş stokastik: (%K, %D)."""
    alt, ust = d["Low"].rolling(n).min(), d["High"].rolling(n).max()
    k = ((d["Close"] - alt) / (ust - alt).replace(0, np.nan) * 100).rolling(3).mean()
    return k, k.rolling(3).mean()


def adx(d, n=14):
    """(ADX, +DI, -DI), Wilder yumuşatması."""
    yukari, asagi = d["High"].diff(), -d["Low"].diff()
    pdm = pd.Series(np.where((yukari > asagi) & (yukari > 0), yukari, 0.0), index=d.index)
    mdm = pd.Series(np.where((asagi > yukari) & (asagi > 0), asagi, 0.0), index=d.index)
    a = gercek_aralik(d).ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * mdm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean(), pdi, mdi


def obv(d):
    """Denge hacmi (On-Balance Volume)."""
    return (np.sign(d["Close"].diff()).fillna(0) * d["Volume"]).cumsum()


def gostergeler(df):
    """OHLCV tablosuna panelin kullandığı tüm gösterge kolonlarını ekler (kopya döner)."""
    d = df.copy()
    c = d["Close"]
    for n in (20, 50, 100, 200):
        d[f"SMA{n}"] = sma(c, n)
    _, d["BBu"], d["BBl"] = bollinger(c)
    d["RSI"] = rsi(c)
    d["MACD"], d["MACDs"], d["MACDh"] = macd(c)
    d["ATR"] = atr(d)
    d["STK"], d["STD"] = stoch(d)
    d["ADX"], d["PDI"], d["MDI"] = adx(d)
    d["OBV"] = obv(d)
    v_ = d["Volume"]
    d["HACIM_ORT"] = v_.rolling(20).mean()
    ust = c > d["High"].shift(1).rolling(20).max()
    alt = c < d["Low"].shift(1).rolling(20).min()
    d["KUST"] = ust & ~ust.shift(1, fill_value=False)      # 20 günlük zirve üstü ilk kapanış
    d["KALT"] = alt & ~alt.shift(1, fill_value=False)      # 20 günlük dip altı ilk kapanış
    d["KTEYIT"] = (v_ > 1.5 * d["HACIM_ORT"].shift(1)) & (v_ > 0)   # hacim teyidi
    return d
