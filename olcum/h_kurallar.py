"""Aşama 2 aday kuralları H1–H5: olay serileri ve işlem simülasyonu (PLAN.md 32). Canlı modüllere dokunmaz.

Her olay t günü kapanışında yalnızca t'ye kadarki veriyle bilinir; giriş t+1 açılış (maliyet.py ile dolum).
x: veri_paneli.hisse_hazirla çıktısı (+ CARPAN, SUPHELI).
"""
import numpy as np
import pandas as pd

import kurulumlar as K
from olcum.maliyet import KOMISYON, alis_fiyati, satis_fiyati

H1_SURE, KIRILIM_SURE, DIP_GUN = 10, 20, 10
STOP_ATR = 0.5


def yapisal_stop(x):
    """Son 10 günün (t dahil) en düşüğü − 0,5 ATR(14)."""
    return x["Low"].rolling(DIP_GUN).min() - STOP_ATR * x["ATR"]


def h1(x):
    return (x["Close"] > x["SMA200"]) & (x["RSI2"] < 10)


def h2(x):
    sik = ((x["ATR5"] / x["ATR50"]) < 0.6) | x["NR7"].astype(bool)
    return sik.shift(1, fill_value=False) & (x["Close"] > x["High"].shift(1).rolling(20).max())


def h3(x):
    zirve = x["High"].rolling(252).max()
    hacim = x["Volume"] > 1.5 * x["Volume"].shift(1).rolling(20).mean()
    return (x["Close"] >= 0.95 * zirve) & hacim & (x["Volume"] > 0)


def elder(x):
    h = x["MACD"] - x["MACDs"]
    yesil = (x["EMA13"] > x["EMA13"].shift(1)) & (h > h.shift(1))
    return yesil & ~yesil.shift(1, fill_value=False)


def weinstein2(x):
    e2 = (x["SMA150"] / x["SMA150"].shift(20) - 1 > 0.01) & (x["Close"] > x["SMA150"])
    return e2 & ~e2.shift(1, fill_value=False)


def altin_kesisim(x):
    k = x["SMA50"] > x["SMA200"]
    return k & ~k.shift(1, fill_value=False) & x["SMA200"].notna()


def _kurulum(fn):
    def f(x):
        var, _, _ = fn(x)
        return pd.Series(var, index=x.index).fillna(False).astype(bool)
    return f


KURALLAR = {   # kod: (ad, olay fonksiyonu, yönetim, ilk-5 şartı)
    "H1": ("RSI(2) < 10, SMA200 üstü (ilk-5)", h1, "h1", True),
    "H2": ("Sıkışma/NR7 sonrası 20 gün zirve kırılımı (ilk-5)", h2, "kirilim", True),
    "H3": ("52 hafta zirvesine %5 yakın + hacim 1,5×", h3, "kirilim", False),
    "H5_holy_grail": ("Holy grail (güçlü trendde EMA20)", _kurulum(K.holy_grail), "kirilim", True),
    "H5_spring": ("Wyckoff spring yaklaşığı (20 gün dibi altı dönüş)", _kurulum(K.basarisiz_kirilim_asagi), "kirilim", True),
    "H5_pocket_pivot": ("Pocket pivot", _kurulum(K.pocket_pivot), "kirilim", True),
    "H5_vcp": ("VCP yaklaşığı (daralma sonrası hacimli kırılım)", _kurulum(K.sikisma_kirilim), "kirilim", True),
    "H5_td9": ("DeMark TD9 alış", _kurulum(K.td9_alis), "kirilim", True),
    "H5_elder": ("Elder impulse yeşile dönüş", elder, "kirilim", True),
    "H5_weinstein2": ("Weinstein evre 2'ye giriş", weinstein2, "kirilim", True),
    "H5_altin_kesisim": ("50/200 altın kesişim", altin_kesisim, "kirilim", True),
}


def bayraklar(x):
    """Bütün kuralların olay bayrakları (0/1), model özelliği için."""
    return pd.DataFrame({k: v[1](x).astype(float) for k, v in KURALLAR.items()}, index=x.index)


def islemler(x, olay, yonetim, uygun, sembol):
    """Olay günlerinden işlemler (aynı hissede çakışma yok). Dönüş: DataFrame."""
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    k_ = x["CARPAN"].to_numpy(float)
    sma5 = x["SMA5"].to_numpy(float)
    dip10 = pd.Series(l).shift(1).rolling(DIP_GUN).min().to_numpy()
    stop_s = yapisal_stop(x).to_numpy(float)
    sup = x["SUPHELI"].to_numpy(bool)
    xo, xc, usd = (x[k].to_numpy(float) for k in ("XU_ACILIS", "XU_KAPANIS", "USD"))
    ev = (olay.to_numpy(bool) & uygun.to_numpy(bool))
    N, idx = len(x), x.index
    sure = H1_SURE if yonetim == "h1" else KIRILIM_SURE
    out, serbest = [], 0
    for t in np.flatnonzero(ev):
        if t < serbest or t + sure >= N or not np.isfinite(stop_s[t]):
            continue
        g = t + 1
        stop = stop_s[t]
        if yonetim != "h1" and o[g] <= stop:
            continue
        cikis, sebep, j_c = None, "sure", t + sure
        for j in range(g, t + sure + 1):
            if yonetim == "h1":
                if c[j] > sma5[j]:
                    cikis, sebep, j_c = c[j], "sma5", j
                    break
                continue
            if j > g and o[j] <= stop:
                cikis, sebep, j_c = o[j], "stop", j
                break
            if l[j] <= stop:
                cikis, sebep, j_c = stop, "stop", j
                break
            if c[j] < dip10[j]:
                cikis, sebep, j_c = c[j], "dip10", j
                break
        if cikis is None:
            cikis = c[t + sure]
        serbest = j_c + 1
        if sup[t:j_c + 1].any():
            continue
        al = float(alis_fiyati(o[g], k_[g]))
        sat = float(satis_fiyati(cikis, k_[j_c]))
        net = sat * (1 - KOMISYON) / (al * (1 + KOMISYON)) - 1
        risk = (al - stop) / al
        xu = xc[j_c] / xo[g] - 1
        out.append({"sembol": sembol, "t": t, "sinyal_tarih": idx[t], "giris_tarih": idx[g], "cikis_tarih": idx[j_c],
                    "gun": j_c - t, "giris": o[g], "cikis": cikis, "stop": stop, "sebep": sebep, "net": net,
                    "brut": cikis / o[g] - 1, "R": net / risk if risk > 0 else np.nan, "xu100": xu, "fazla": net - xu,
                    "usd": (1 + net) * usd[g] / usd[j_c] - 1})
    return pd.DataFrame(out)
