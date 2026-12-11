"""Çoklu zaman dilimi (PLAN.md 2.2).

- Haftalık yön: günlükten türetilen haftalık mumlar. t günü için sadece TAMAMLANMIŞ önceki hafta
  kullanılır (içinde bulunulan hafta henüz bitmediği için). Test ve canlı aynı kuralı kullanır.
- 60 dakikalık onay: günün son saatlik kapanışı gün içi VWAP'ın üstündeyse +1, altındaysa -1.
  yfinance sadece son ~730 günün 60 dakikalık verisini verir.
"""
import numpy as np
import pandas as pd


def _hafta_etiketi(idx):
    idx = pd.DatetimeIndex(idx)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    return idx.to_period("W-FRI")


def haftalik_yon_serisi(d):
    """+1: haftalık kapanış > 10 hf. ort. > 30 hf. ort.; -1: tersi; 0: karışık. NaN: veri yetersiz."""
    hafta = _hafta_etiketi(d.index)
    c = pd.Series(d["Close"].to_numpy(), index=hafta)
    w = c.groupby(level=0).last()
    s10, s30 = w.rolling(10).mean(), w.rolling(30).mean()
    yon = pd.Series(np.where((w > s10) & (s10 > s30), 1.0, np.where((w < s10) & (s10 < s30), -1.0, 0.0)), index=w.index)
    yon[s30.isna()] = np.nan
    onceki = yon.shift(1)                       # tamamlanmış bir önceki hafta
    return pd.Series(onceki.reindex(hafta).to_numpy(), index=d.index, name="HAF_YON")


def haftalik_yuksek_dusuk(d):
    """Her gün için tamamlanmış önceki haftanın yükseği ve düşüğü."""
    hafta = _hafta_etiketi(d.index)
    g = pd.DataFrame({"H": d["High"].to_numpy(), "L": d["Low"].to_numpy()}, index=hafta).groupby(level=0)
    hh, ll = g["H"].max().shift(1), g["L"].min().shift(1)
    return (pd.Series(hh.reindex(hafta).to_numpy(), index=d.index),
            pd.Series(ll.reindex(hafta).to_numpy(), index=d.index))


def saatlik_onay(d60):
    """60 dakikalık veriden günlük onay serisi (index: gün). +1 VWAP üstü kapanış, -1 altı."""
    if d60 is None or len(d60) == 0:
        return pd.Series(dtype=float, name="SAAT_ONAY")
    x = d60.copy()
    idx = pd.DatetimeIndex(x.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    x.index = idx
    x["gun"] = idx.normalize()
    tp = (x["High"] + x["Low"] + x["Close"]) / 3
    x["tpv"], x["tp"] = tp * x["Volume"], tp
    g = x.groupby("gun")
    hacim = g["Volume"].sum()
    vwap = (g["tpv"].sum() / hacim.replace(0, np.nan)).fillna(g["tp"].mean())
    son = g["Close"].last()
    return pd.Series(np.where(son > vwap, 1.0, -1.0), index=son.index, name="SAAT_ONAY")
