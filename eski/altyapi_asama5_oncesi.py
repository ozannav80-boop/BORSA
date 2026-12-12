"""Ölçüm altyapısı: işlem simülasyonu, maliyet, özet ölçütler, tablo yazımı.

İşlem kuralı (bütün ölçümlerde aynı):
  - Sinyal t günü kapanışında bilinir, işleme t+1 açılışında girilir.
  - Stop ve hedef her gün gün içi yüksek/düşükle kontrol edilir. İkisi aynı gün görülürse STOP sayılır (temkinli).
  - Açılış stopun/hedefin ötesinde açılırsa işlem açılış fiyatından kapanır.
  - Vade dolarsa vadenin son günü kapanışından çıkılır.
  - Maliyet: gidiş-dönüş %0,30 (tek yön %0,10 komisyon + %0,05 kayma).
  - Veri hatası şüpheli günler (BIST'te ±%10,5'u aşan günlük hareket, ABD'de ±%35) işlem penceresindeyse işlem sayılmaz.
"""
import numpy as np
import pandas as pd

from olcum.evren import GIDIS_DONUS


def supheli_gunler(x, sembol):
    esik = 0.105 if sembol.endswith(".IS") else 0.35
    r = x["Close"].pct_change().abs()
    return (r > esik).to_numpy()


def ileri_getiri(x, ufuk, supheli=None, maliyet=GIDIS_DONUS):
    """Her gün için: t+1 açılışta al, t+ufuk kapanışta sat, maliyet sonrası getiri (stop yok)."""
    o, c = x["Open"].to_numpy(float), x["Close"].to_numpy(float)
    N = len(c)
    r = np.full(N, np.nan)
    if N > ufuk + 1:
        r[:N - ufuk] = c[ufuk:] / o[1:N - ufuk + 1] - 1 - maliyet
    if supheli is not None:
        kotu = pd.Series(supheli).rolling(ufuk + 1).max().shift(-ufuk).fillna(1).astype(bool).to_numpy()
        r[kotu] = np.nan
    return r


def simule(x, giris_gunleri, yon, stop, hedef, ufuk, supheli=None, maliyet=GIDIS_DONUS):
    """giris_gunleri: sinyal günlerinin konumları (t). yon/stop/hedef: aynı uzunlukta diziler (stop/hedef NaN olabilir).
    Dönüş: DataFrame(t, yon, giris, cikis, sonuc, gun, getiri, R)."""
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    N = len(c)
    satir = []
    for t, y, s, hd in zip(giris_gunleri, yon, stop, hedef):
        if t + ufuk >= N:
            continue
        if supheli is not None and supheli[t:t + ufuk + 1].any():
            continue
        g = o[t + 1]
        if not np.isfinite(g) or g <= 0:
            continue
        cikis, sonuc, gun = None, "sure", ufuk
        stoplu = np.isfinite(s) and np.isfinite(hd)
        for k in range(1, ufuk + 1):
            j = t + k
            if stoplu:
                if y > 0:
                    if o[j] <= s:
                        cikis, sonuc = o[j], "stop"
                    elif o[j] >= hd:
                        cikis, sonuc = o[j], "hedef"
                    elif l[j] <= s:
                        cikis, sonuc = s, "stop"
                    elif h[j] >= hd:
                        cikis, sonuc = hd, "hedef"
                else:
                    if o[j] >= s:
                        cikis, sonuc = o[j], "stop"
                    elif o[j] <= hd:
                        cikis, sonuc = o[j], "hedef"
                    elif h[j] >= s:
                        cikis, sonuc = s, "stop"
                    elif l[j] <= hd:
                        cikis, sonuc = hd, "hedef"
            if cikis is not None:
                gun = k
                break
        if cikis is None:
            cikis = c[t + ufuk]
        brut = y * (cikis / g - 1)
        risk = abs(g - s) / g if stoplu and s != g else np.nan
        satir.append((t, y, g, cikis, sonuc, gun, brut - maliyet, (brut - maliyet) / risk if risk else np.nan))
    return pd.DataFrame(satir, columns=["t", "yon", "giris", "cikis", "sonuc", "gun", "getiri", "R"])


def ozet(df, getiri="getiri"):
    """İsabet, ortalama kazanç/kayıp, beklenen getiri (maliyet sonrası), işlem sayısı, en büyük düşüş."""
    if df is None or len(df) == 0:
        return {"n": 0}
    r = df[getiri].to_numpy(float)
    kaz, kay = r[r > 0], r[r <= 0]
    sirali = df.sort_values("tarih")[getiri].to_numpy(float) if "tarih" in df else r
    egri = np.cumsum(sirali)
    dd = float((egri - np.maximum.accumulate(np.concatenate([[0], egri]))[1:]).min()) if len(egri) else 0.0
    o = {"n": int(len(r)), "isabet": float((r > 0).mean()),
         "ort_kazanc": float(kaz.mean()) if len(kaz) else 0.0, "ort_kayip": float(kay.mean()) if len(kay) else 0.0,
         "beklenen": float(r.mean()), "medyan": float(np.median(r)), "en_buyuk_dusus": dd,
         "pf": float(kaz.sum() / -kay.sum()) if kay.sum() < 0 else np.inf}
    if "sonuc" in df:
        o["hedef_once"] = float((df["sonuc"] == "hedef").mean())
        o["stop_once"] = float((df["sonuc"] == "stop").mean())
    o["t"] = float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))) if len(r) > 2 and r.std() > 0 else 0.0
    return o


def yuzde(x, nd=1, isaret=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    s = f"{x * 100:+.{nd}f}" if isaret else f"{x * 100:.{nd}f}"
    return "%" + s.replace(".", ",")


def sayi(x, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{x:.{nd}f}".replace(".", ",")


def md_tablo(satirlar, basliklar):
    out = ["| " + " | ".join(basliklar) + " |", "|" + "|".join(["---"] * len(basliklar)) + "|"]
    out += ["| " + " | ".join(str(v) for v in s) + " |" for s in satirlar]
    return "\n".join(out)


def brier(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(p) else np.nan


def kalibrasyon(p, y, kutular=(0, .3, .4, .5, .6, .7, 1.01)):
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = []
    for lo, hi in zip(kutular[:-1], kutular[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append((f"%{lo * 100:.0f}–{min(hi, 1) * 100:.0f}", int(m.sum()), float(p[m].mean()), float(y[m].mean())))
    return out
