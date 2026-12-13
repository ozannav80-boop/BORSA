"""Model özellikleri (PLAN.md 33). Her değer t günü kapanışına kadarki veriyle hesaplanır.

Tek hisse: hisse_ozellikleri(x, xu) — x = olcum.veri_paneli.hisse_hazirla çıktısı, xu = veri_paneli.piyasa().
Evren içi sıra: sira_ozellikleri(tablo, evren_maskesi) — o günün likit-30'u içinde yüzdelikler.
"""
import numpy as np
import pandas as pd

from olcum.h_kurallar import KURALLAR, bayraklar, yapisal_stop

SIRA_ISARET = {"MOM_12_1": 1, "RS126": 1, "EGIM200": 1, "ADX": 1, "ATR_YUZDE": -1}   # siralama.FAKTORLER ile aynı

OZELLIKLER = (["RET21", "RET63", "RET126", "RET252", "RET63_21", "RET126_21", "RET252_21", "SIRA_PUAN", "SIRA_MOM",
               "Z52H", "Z52L", "P_SMA50", "P_SMA200", "EGIM200", "R1", "R2", "R3", "R4", "R5", "RSI2", "ATRP",
               "ATR5_50", "NR7", "RVOL", "XU_REJIM", "XU_VOLP", "USD20", "STOP_ATR", "ILK5"]
              + [f"B_{k}" for k in KURALLAR])

OZELLIK_AD = {"RET21": "1 aylık getiri", "RET63": "3 aylık getiri", "RET126": "6 aylık getiri", "RET252": "12 aylık getiri",
              "RET63_21": "3 ay (son ay hariç)", "RET126_21": "6 ay (son ay hariç)", "RET252_21": "12 ay (son ay hariç)",
              "SIRA_PUAN": "evren içi güç sırası", "SIRA_MOM": "evren içi momentum sırası", "Z52H": "52 hafta zirvesine uzaklık",
              "Z52L": "52 hafta dibine uzaklık", "P_SMA50": "fiyat / 50 gün ort.", "P_SMA200": "fiyat / 200 gün ort.",
              "EGIM200": "200 gün ort. eğimi", "RSI2": "RSI(2)", "ATRP": "günlük oynaklık (ATR %)",
              "ATR5_50": "kısa/uzun oynaklık", "NR7": "dar gün (NR7)", "RVOL": "göreli hacim", "XU_REJIM": "piyasa ($) 200 gün üstü",
              "XU_VOLP": "piyasa oynaklık yüzdeliği", "USD20": "dolar 20 gün değişim", "STOP_ATR": "stopa uzaklık (ATR)",
              "ILK5": "aylık ilk-5'te"}


def hisse_ozellikleri(x, xu, ilk5=None):
    """Tek hissenin özellik tablosu (sıra kolonları NaN; evren tablosunda doldurulur)."""
    c = x["Close"]
    f = pd.DataFrame(index=x.index)
    for n, k in ((21, "RET21"), (63, "RET63"), (126, "RET126"), (252, "RET252")):
        f[k] = c / c.shift(n) - 1
    for n, k in ((63, "RET63_21"), (126, "RET126_21"), (252, "RET252_21")):
        f[k] = c.shift(21) / c.shift(n) - 1
    f["SIRA_PUAN"], f["SIRA_MOM"] = np.nan, np.nan
    f["Z52H"] = c / x["High"].rolling(252).max() - 1
    f["Z52L"] = c / x["Low"].rolling(252).min() - 1
    f["P_SMA50"], f["P_SMA200"] = c / x["SMA50"] - 1, c / x["SMA200"] - 1
    f["EGIM200"] = x["EGIM200"] / 100
    for k in range(1, 6):
        f[f"R{k}"] = c / c.shift(k) - 1
    f["RSI2"] = x["RSI2"]
    f["ATRP"] = x["ATR"] / c
    f["ATR5_50"] = x["ATR5"] / x["ATR50"]
    f["NR7"] = x["NR7"].astype(float)
    f["RVOL"] = x["HACIM_ORAN"]
    m = xu.reindex(x.index, method="ffill")
    f["XU_REJIM"] = m["REJIM_USD"].astype(float)
    f["XU_VOLP"] = m["VOL_YUZDELIK"]
    f["USD20"] = m["USD20"]
    st = yapisal_stop(x)
    f["STOP_ATR"] = (c - st) / x["ATR"]
    f["ILK5"] = ilk5.astype(float) if ilk5 is not None else np.nan
    b = bayraklar(x)
    for k in KURALLAR:
        f[f"B_{k}"] = b[k]
    # sıra için ham işaretler
    for k in SIRA_ISARET:
        f[f"_{k}"] = x[k] if k in x else (x["MOM_12_1"] if k == "MOM_12_1" else np.nan)
    return f


def sira_ekle(uzun):
    """uzun: sembol, tarih, _MOM_12_1 … ve EVRENDE kolonlu tablo. Her gün EVRENDE olanlar içinde yüzdelikler."""
    e = uzun[uzun["EVRENDE"]].copy()
    g = e.groupby("tarih")
    yuz = []
    for k, yon in SIRA_ISARET.items():
        yuz.append((g[f"_{k}"].rank(pct=True) if yon > 0 else (-e[f"_{k}"]).groupby(e["tarih"]).rank(pct=True)))
    m = pd.concat(yuz, axis=1)
    e["SIRA_PUAN"] = m.mean(axis=1).where(m.notna().sum(axis=1) >= 3)
    e["SIRA_MOM"] = g["_MOM_12_1"].rank(pct=True)
    uzun.loc[e.index, "SIRA_PUAN"] = e["SIRA_PUAN"]
    uzun.loc[e.index, "SIRA_MOM"] = e["SIRA_MOM"]
    return uzun


def tek_hisse_sirasi(f_son, evren_son):
    """Canlı: bir hissenin son gün işaretlerini, evrenin son gün işaretlerine göre yüzdeliğe çevirir.
    f_son: Series (_MOM_12_1 … ), evren_son: DataFrame (satır = evrendeki hisse)."""
    yuz = []
    for k, yon in SIRA_ISARET.items():
        v, e = f_son.get(f"_{k}", np.nan), evren_son[f"_{k}"].dropna()
        if not np.isfinite(v) or len(e) < 5:
            continue
        yuz.append(float(((e * yon) <= v * yon).mean()))
    mom = evren_son["_MOM_12_1"].dropna()
    v = f_son.get("_MOM_12_1", np.nan)
    return (float(np.mean(yuz)) if len(yuz) >= 3 else np.nan,
            float((mom <= v).mean()) if np.isfinite(v) and len(mom) >= 5 else np.nan)
