"""Bir hissenin günlük verisine motorun ve kurulumların kullandığı bütün kolonları ekler.

Tek giriş: hazirla(d, endeks=None, d60=None, seviye=True)
Hepsi t günü için yalnızca t gününe kadarki veriyle hesaplanır (tests/test_asama2.py doğrular).
"""
import numpy as np
import pandas as pd

from gostergeler import ema, gostergeler, rsi
from rejim import hizala, rejim_serisi
from seviyeler import seviye_serisi
from zaman_dilimi import haftalik_yon_serisi, saatlik_onay


def normalize(d):
    """Saat dilimini at, günü normalize et, çift günleri temizle."""
    x = d[["Open", "High", "Low", "Close", "Volume"]].copy()
    idx = pd.DatetimeIndex(x.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    x.index = idx.normalize()
    x = x[~x.index.duplicated(keep="last")].sort_index()
    return x.dropna(subset=["Close"])


def hazirla(d, endeks=None, d60=None, seviye=True, seviye_son=None):
    """seviye_son: S1/R1 yalnızca son bu kadar gün için hesaplanır (canlı karar için; ölçümde None = bütün geçmiş)."""
    x = gostergeler(normalize(d))
    c, v = x["Close"], x["Volume"]
    x["EMA20"], x["EMA50"] = ema(c, 20), ema(c, 50)
    x["RSI2"] = rsi(c, 2)
    x["EMA20_UZAK"] = (c - x["EMA20"]) / x["ATR"]
    x["HACIM_ORAN"] = v / v.rolling(20).mean().shift(1).replace(0, np.nan)
    x["GETIRI1"] = c.pct_change()
    x["MOM20"], x["MOM63"] = c.pct_change(20), c.pct_change(63)
    x["MOM_12_1"] = c.shift(21) / c.shift(252) - 1
    x["ZIRVE52_UZAK"] = c / x["High"].rolling(252, min_periods=120).max() - 1
    x = x.join(rejim_serisi(x).drop(columns=["ADX"]))   # ADX gostergeler()'de zaten var (aynı hesap)
    x["HAF_YON"] = haftalik_yon_serisi(x)
    x["SMA150"] = c.rolling(150).mean()
    if endeks is not None and len(endeks):
        e = normalize(endeks)
        ec = hizala(e["Close"], x.index)
        x["ENDEKS_REJIM"] = hizala(rejim_serisi(e)["REJIM"], x.index)
        x["ENDEKS_GETIRI1"] = ec.pct_change()
        for n in (20, 63, 126, 252):
            x[f"RS{n}"] = c.pct_change(n) - ec.pct_change(n)
    else:
        x["ENDEKS_REJIM"] = None
        for k in ("ENDEKS_GETIRI1", "RS20", "RS63", "RS126", "RS252"):
            x[k] = np.nan
    if seviye:
        x = x.join(seviye_serisi(x, bas=0 if seviye_son is None else len(x) - seviye_son))
    x["SAAT_ONAY"] = saatlik_onay(d60).reindex(x.index) if d60 is not None else np.nan
    return x
