"""AL sinyali listesi (AL_SINYALI_PLAN.md ön kaydı). Streamlit'ten bağımsız; canlı tarama ve ölçüm AYNI fonksiyonları kullanır.

Beş kurulum (A1–A5). Etiket elle verilmez: olcum/sonuclar/al_sinyali.json'daki ölçüm sonucundan gelir
(AL - ONAYLI / AL - DENEME / ALMA / İZLE). Sinyal t kapanışında, emir yalnız t+1 için. Yatırım tavsiyesi değildir.
"""
import csv
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from gostergeler import atr, ema, gercek_aralik, rsi
from olcum.maliyet import KOMISYON, alis_fiyati, fiyat_adimi, satis_fiyati

KOK = Path(__file__).resolve().parent
OLCUM = KOK / "olcum" / "sonuclar" / "al_sinyali.json"
LISTE = KOK / "olcum" / "sonuclar" / "al_listesi.json"
DEFTER = KOK / "al_sinyali_defteri.csv"
KOD = ("A1", "A2", "A3", "A4", "A5")
AD = {"A1": "Geri çekilme", "A2": "Sıkışmadan kırılım", "A3": "Aşırı satımdan dönüş",
      "A4": "Zirveye yakın güç (5 gün)", "A5": "Zirveye yakın güç (20 gün)"}
NEDEN = {"A1": "Yükselen hisse 20 günlük ortalamasına geri çekildi; dünün tepesi aşılırsa alım.",
         "A2": "Hisse 10 gün dar bir aralıkta bekledi ve bugün yüksek hacimle üstüne çıktı.",
         "A3": "Uzun vadede yükselen hisse üç günde sert düştü; kısa bir tepki beklenir.",
         "A4": "Hisse son bir yılın zirvesine çok yakın ve hacmi belirgin arttı.",
         "A5": "Hisse son bir yılın zirvesine çok yakın ve hacmi belirgin arttı."}
SURE = {"A1": 10, "A2": 10, "A3": 5, "A4": 5, "A5": 20}
NOTR_KOD = {"A1", "A3"}
MIN_GUN, MIN_TUTAR, N_MIN = 250, 50e6, 30
ONAYLI, DENEME, ALMA, IZLE = "AL - ONAYLI", "AL - DENEME", "ALMA", "İZLE"
TAVSIYE = "Yatırım tavsiyesi değildir."


# ---------------------------------------------------------------- seriler (hepsi geriye bakan)
def piyasa_rejimi(xu):
    c = xu["Close"].astype(float)
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    p = (c > s200).astype(int) + (s50 > s50.shift(10)).astype(int)
    out = p.map({2: "pozitif", 1: "notr", 0: "negatif"}).astype(object)
    out[s200.isna()] = None
    return out


def hazirla(d, xu):
    x = d[["Open", "High", "Low", "Close", "Volume"]].astype(float).copy()
    o, h, l, c, v = (x[k] for k in ("Open", "High", "Low", "Close", "Volume"))
    x["ATR"] = atr(x, 14)
    tr = gercek_aralik(x)
    x["ATR10"], x["ATR50"] = tr.rolling(10).mean(), tr.rolling(50).mean()
    for n in (5, 50, 200):
        x[f"SMA{n}"] = c.rolling(n).mean()
    x["EMA10"], x["EMA20"], x["RSI2"] = ema(c, 10), ema(c, 20), rsi(c, 2)
    x["VORT"] = v.shift(1).rolling(20).mean()
    x["ZIRVE"] = h.rolling(252, min_periods=MIN_GUN).max()
    x["TUTAR"] = (c * v).rolling(20).median()
    r = c.pct_change()
    ec = xu["Close"].astype(float).reindex(x.index, method="ffill")
    x["RS63"] = c.pct_change(63) - ec.pct_change(63)
    x["REJIM"] = piyasa_rejimi(xu).reindex(x.index, method="ffill")
    x["TEMEL"] = ((x["ATR"] / c <= 0.06) & ((r.abs() >= 0.095).rolling(10).sum() < 2)
                  & (np.arange(len(x)) >= MIN_GUN - 1) & (v > 0) & (x["ATR"] > 0))
    x["BANT_UST"], x["BANT_ALT"] = h.shift(1).rolling(10).max(), l.shift(1).rolling(10).min()
    x["DIP10"], x["DIP10_ONCE"] = l.rolling(10).min(), l.shift(1).rolling(10).min()
    return x


def goreli_esik(paket, uyeler=None):
    """{sembol: bool dizi} — RS63 o günkü evrenin en iyi %30'unda mı. uyeler: {sembol: bool Series} (geçmiş üyelik)."""
    t = pd.DataFrame({s: (x["RS63"].where(uyeler[s]) if uyeler else x["RS63"]) for s, x in paket.items()})
    y = t.rank(axis=1, pct=True)
    return {s: (y[s].reindex(x.index) >= 0.70) for s, x in paket.items()}


def kosullar(x, guclu):
    """{kod: bool Series}; A1'in tepe/stop şartı plan() içinde."""
    c, a = x["Close"], x["ATR"]
    tp = c.shift(3).rolling(6).max()                                   # t−8 … t−3
    gs = guclu.fillna(False).astype(bool) & (c >= 0.75 * x["ZIRVE"])
    k = {
        "A1": ((c > x["SMA50"]) & (x["SMA50"] > x["SMA200"]) & (x["SMA50"] > x["SMA50"].shift(10)) & (tp - c >= 1.5 * a)
               & ((c - x["EMA20"]).abs() <= 0.5 * a) & ((x["High"] - x["EMA20"]).abs() <= 0.5 * a) & gs),
        "A2": (((x["BANT_UST"] - x["BANT_ALT"]) / c.shift(1) <= 0.08) & ((x["ATR10"] / x["ATR50"]).shift(1) <= 0.75)
               & (x["BANT_UST"] >= 0.90 * x["ZIRVE"]) & (c > x["BANT_UST"]) & (x["Volume"] >= 1.5 * x["VORT"])
               & (c.pct_change() < 0.07) & gs),
        "A3": (c > x["SMA200"]) & (x["RSI2"] < 10) & (c.shift(3) - c >= 2 * a),
        "A4": (c >= 0.95 * x["ZIRVE"]) & (x["Volume"] > 1.5 * x["VORT"]),
    }
    k["A5"] = k["A4"]
    for kod in KOD:
        izin = (x["REJIM"] == "pozitif") | ((x["REJIM"] == "notr") & (kod in NOTR_KOD))
        k[kod] = k[kod].fillna(False).astype(bool) & x["TEMEL"].fillna(False).astype(bool) & izin
    return k


def plan(x, t, kod):
    """t günü emri: {alt, ust, tetik, stop, hedef1, hedef2} ya da None (stop çok uzak vb.). Fiyatlar veri ölçeğinde."""
    c, a = float(x["Close"].iloc[t]), float(x["ATR"].iloc[t])
    if kod == "A1":
        p = x["Close"].iloc[t - 8:t - 2].to_numpy(float)
        j = t - 8 + int(len(p) - 1 - np.argmax(p[::-1]))
        if not x["Volume"].iloc[j + 1:t + 1].mean() < x["VORT"].iloc[t]:
            return None
        alt = float(x["High"].iloc[t])
        stop = float(x["Low"].iloc[j + 1:t + 1].min()) - 0.25 * a
        if not 0 < alt - stop <= 1.5 * a:
            return None
        return dict(alt=alt, ust=alt + 0.25 * a, tetik=True, stop=stop, hedef1=alt + 2 * (alt - stop),
                    hedef2=alt + 3 * (alt - stop))
    if kod == "A2":
        alt = float(x["BANT_UST"].iloc[t])
        ust = alt + 0.5 * a
        g = min(max(c, alt), ust)
        stop = max(float(x["BANT_ALT"].iloc[t]), g - 1.5 * a)
        return dict(alt=alt, ust=ust, tetik=False, stop=stop, hedef1=g + 2 * (g - stop), hedef2=None)
    if kod == "A3":
        g = c - 0.25 * a
        return dict(alt=c - 0.5 * a, ust=g, tetik=False, stop=g - 1.5 * a, hedef1=g + 2.25 * a, hedef2=None)
    stop = float(x["DIP10"].iloc[t]) - 0.5 * a
    return dict(alt=c - 0.5 * a, ust=c, tetik=False, stop=stop, hedef1=None, hedef2=None) if stop < c else None


# ---------------------------------------------------------------- işlem (ölçüm ve canlı defter ortak)
def giris(x, t, kod, p):
    """t+1 dolum fiyatı ya da None."""
    o, h, l = (float(x[k].iloc[t + 1]) for k in ("Open", "High", "Low"))
    if not (np.isfinite(o) and o > 0) or o <= p["stop"]:
        return None
    if kod in ("A4", "A5"):
        return o
    if p["tetik"]:
        if o > p["ust"]:
            return None
        return o if o >= p["alt"] else (p["alt"] if h >= p["alt"] else None)
    if o <= p["ust"]:
        return o
    return p["ust"] if l <= p["ust"] else None


def islem(x, t, kod, p, carpan=None):
    """Dönüş: {durum: bekliyor|acilmadi|kapandi, t_cikis, gun, net, R, sebep, giris}. Zarar kes her zaman önce."""
    n, sure = len(x), SURE[kod]
    if t + 1 >= n:
        return {"durum": "bekliyor"}
    g = giris(x, t, kod, p)
    if g is None:
        return {"durum": "acilmadi"}
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    st = max(p["stop"], g - 1.5 * float(x["ATR"].iloc[t])) if kod == "A2" else (
        g - 1.5 * float(x["ATR"].iloc[t]) if kod == "A3" else p["stop"])
    R = g - st
    if R <= 0:
        return {"durum": "acilmadi"}
    h1 = {"A1": g + 2 * R, "A2": g + 2 * R, "A3": g + 1.5 * R}.get(kod)
    h2 = g + 3 * R if kod == "A1" else None
    parca, kalan, simdi, bir_r, sebep = [], 1.0, st, False, None
    ilk = t + 1
    gun_ici = g != o[ilk]        # emir gün içinde dolduysa o günün yükseği dolumdan önce olabilir: hedef sayılmaz
    for j in range(ilk, min(t + sure, n - 1) + 1):
        if j > ilk and o[j] <= simdi:
            parca.append((kalan, o[j], j)); kalan, sebep = 0, "stop"; break
        if l[j] <= simdi:
            parca.append((kalan, simdi, j)); kalan, sebep = 0, "stop"; break
        hedef_var = not (j == ilk and gun_ici)
        bir_r = bir_r or (hedef_var and h[j] >= g + R)
        if hedef_var and h1 is not None and kalan == 1.0 and h[j] >= h1:
            f = o[j] if j > ilk and o[j] >= h1 else h1
            if kod == "A3":
                parca.append((1.0, f, j)); kalan, sebep = 0, "hedef"; break
            parca.append((0.5, f, j)); kalan, simdi = 0.5, g
            if l[j] <= g:                # aynı gün girişe de inildi: kalan yarı girişten (temkinli)
                parca.append((0.5, g, j)); kalan, sebep = 0, "basabas"; break
        if h2 is not None and kalan == 0.5 and h[j] >= h2:
            parca.append((0.5, o[j] if j > ilk and o[j] >= h2 else h2, j)); kalan, sebep = 0, "hedef2"; break
        kural = ((kod == "A1" and (c[j] < x["SMA50"].iloc[j] or (j == t + 5 and not bir_r)))
                 or (kod == "A2" and ((j <= t + 3 and c[j] < p["alt"]) or (kalan == 0.5 and c[j] < x["EMA10"].iloc[j])))
                 or (kod == "A3" and c[j] > x["SMA5"].iloc[j])
                 or (kod == "A5" and c[j] < x["DIP10_ONCE"].iloc[j]))
        if kural:
            parca.append((kalan, c[j], j)); kalan, sebep = 0, "kural"; break
    if kalan > 0:
        if t + sure > n - 1:
            return {"durum": "bekliyor", "giris": g}
        parca.append((kalan, c[t + sure], t + sure)); sebep = "sure"
    car = np.ones(n) if carpan is None else np.asarray(carpan, float)
    al = float(alis_fiyati(g, car[ilk])) * (1 + KOMISYON)
    sat = sum(w * float(satis_fiyati(f, car[j])) * (1 - KOMISYON) for w, f, j in parca)
    jc = parca[-1][2]
    net = sat / al - 1
    return {"durum": "kapandi", "t_cikis": jc, "gun": jc - t, "net": net, "R": net / (R / g), "sebep": sebep, "giris": g}


# ---------------------------------------------------------------- etiket
def etiket(o, canli=None):
    """o: {'birlikte': {n, net, fazla}, 'gecti': bool}; canli: {n, net, fazla}."""
    b = (o or {}).get("birlikte") or {}
    if (b.get("n") or 0) < N_MIN:
        return IZLE
    if not (b["net"] > 0 and b["fazla"] > 0):
        return ALMA
    k = canli or {}
    if o.get("gecti") and (k.get("n") or 0) >= N_MIN and k["net"] > 0 and k["fazla"] > 0:
        return ONAYLI
    return DENEME


def olcum_oku(dosya=None):
    try:
        return json.loads(Path(dosya or OLCUM).read_text(encoding="utf-8"))
    except Exception:
        return {}
