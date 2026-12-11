"""Piyasa rejimi (PLAN.md 2.1): YUKSELEN / DUSEN / YATAY / OYNAK.

Ölçütler: SMA50–SMA200 dizilişi, SMA200'ün 20 günlük eğimi, ADX(14), ATR yüzdesinin 1 yıllık
dağılımdaki yeri. Her gün için sadece o güne kadarki veriyle hesaplanır.
"""
import numpy as np
import pandas as pd

from gostergeler import adx, atr, sma

YUKSELEN, DUSEN, YATAY, OYNAK = "YUKSELEN", "DUSEN", "YATAY", "OYNAK"
REJIMLER = (YUKSELEN, DUSEN, YATAY, OYNAK)
AD = {YUKSELEN: "Yükselen trend", DUSEN: "Düşen trend", YATAY: "Yatay", OYNAK: "Aşırı oynak"}

OYNAK_ESIK = 0.90      # ATR yüzdesi son 1 yılın en yüksek %10'unda → aşırı oynak
EGIM_GUN = 20


def rejim_serisi(d):
    """d: OHLC tablosu. Dönüş: REJIM, EGIM200 (%), ADX, ATR_YUZDE, ATR_SIRA kolonları."""
    c = d["Close"]
    s50, s200 = sma(c, 50), sma(c, 200)
    egim = (s200 / s200.shift(EGIM_GUN) - 1) * 100
    a = atr(d)
    atr_y = a / c
    sira = atr_y.rolling(252, min_periods=120).rank(pct=True)
    adx_ = adx(d)[0]

    yuk = (c > s200) & (s50 > s200) & (egim > 0)
    dus = (c < s200) & (s50 < s200) & (egim < 0)
    # Aşırı oynak: ATR yüzdesi hem son 1 yılın en üst %10'unda hem de 1 yıllık medyanının 1,2 katından fazla
    # (yavaş ve düzenli bir artış tek başına "aşırı oynak" sayılmasın).
    genis = atr_y > 1.2 * atr_y.rolling(252, min_periods=120).median()
    r = np.where((sira >= OYNAK_ESIK) & genis, OYNAK, np.where(yuk, YUKSELEN, np.where(dus, DUSEN, YATAY)))
    r = pd.Series(r, index=d.index, dtype=object)
    r[s200.isna() | egim.isna()] = None
    return pd.DataFrame({"REJIM": r, "EGIM200": egim, "ADX": adx_, "ATR_YUZDE": atr_y, "ATR_SIRA": sira})


def hizala(seri, idx):
    """Endeks gibi başka bir takvimdeki seriyi hissenin günlerine taşır (sadece geçmiş değerlerle)."""
    s = seri.copy()
    s.index = _gun(s.index)
    s = s[~s.index.duplicated(keep="last")]
    hedef = _gun(idx)
    return s.reindex(s.index.union(hedef)).ffill().reindex(hedef).set_axis(idx)


def _gun(idx):
    idx = pd.DatetimeIndex(idx)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.normalize()
