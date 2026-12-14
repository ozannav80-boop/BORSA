"""Ölçüm altyapısı: işlem simülasyonu, maliyet, özet ölçütler, tablo yazımı.

İşlem kuralı (bütün ölçümlerde aynı):
  - Sinyal t günü kapanışında bilinir, işleme t+1 açılışında girilir.
  - Stop ve hedef her gün gün içi yüksek/düşükle kontrol edilir. İkisi aynı gün görülürse STOP sayılır (temkinli).
  - Açılış stopun/hedefin ötesinde açılırsa işlem açılış fiyatından kapanır.
  - Vade dolarsa vadenin son günü kapanışından çıkılır.
  - Maliyet: gidiş-dönüş %0,30 (tek yön %0,10 komisyon + %0,05 kayma).
  - İsteğe bağlı fiyat adımı kayması (`adim`, 14.12.2026 denetimi): alış gerçek fiyat + 1 BIST fiyat adımı, satış − 1 adım
    (`olcum.maliyet`). `adim` = gerçek fiyat çarpanı (skaler ya da gün dizisi; 1.0 = veri fiyatı gerçek fiyat). Varsayılan
    None: eski raporlar aynen yeniden üretilir. Yalnız BIST hisseleri için anlamlıdır.
  - Veri hatası şüpheli günler (BIST'te ±%10,5'u aşan günlük hareket, ABD'de ±%35) işlem penceresindeyse işlem sayılmaz.
"""
import numpy as np
import pandas as pd

from olcum.evren import GIDIS_DONUS


def supheli_gunler(x, sembol):
    esik = 0.105 if sembol.endswith(".IS") else 0.35
    r = x["Close"].pct_change().abs()
    return (r > esik).to_numpy()


def adim_orani(fiyat, carpan=1.0):
    """Veri ölçeğindeki fiyat için 1 fiyat adımının fiyata oranı (gerçek fiyat = fiyat × carpan)."""
    from olcum.maliyet import fiyat_adimi
    g = np.asarray(fiyat, float) * np.asarray(carpan, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(g > 0, fiyat_adimi(np.where(g > 0, g, 1.0)) / np.where(g > 0, g, 1.0), np.nan)


def ileri_getiri(x, ufuk, supheli=None, maliyet=GIDIS_DONUS, adim=None):
    """Her gün için: t+1 açılışta al, t+ufuk kapanışta sat, maliyet sonrası getiri (stop yok).
    adim verilirse alış 1 fiyat adımı yukarıdan, satış 1 adım aşağıdan dolar."""
    o, c = x["Open"].to_numpy(float), x["Close"].to_numpy(float)
    N = len(c)
    r = np.full(N, np.nan)
    if N > ufuk + 1:
        g, k = o[1:N - ufuk + 1], c[ufuk:]
        if adim is not None:
            car = np.broadcast_to(np.asarray(adim, float), (N,))
            g = g * (1 + adim_orani(g, car[1:N - ufuk + 1]))
            k = k * (1 - adim_orani(k, car[ufuk:]))
        r[:N - ufuk] = k / g - 1 - maliyet
    if supheli is not None:
        kotu = pd.Series(supheli).rolling(ufuk + 1).max().shift(-ufuk).fillna(1).astype(bool).to_numpy()
        r[kotu] = np.nan
    return r


def simule(x, giris_gunleri, yon, stop, hedef, ufuk, supheli=None, maliyet=GIDIS_DONUS, adim=None):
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
        if adim is not None:            # alıcı yukarıdan, satıcı aşağıdan 1 fiyat adımı öder
            car = np.broadcast_to(np.asarray(adim, float), (N,))
            ag, ac = float(adim_orani(g, car[t + 1])), float(adim_orani(cikis, car[t + gun]))
            brut = y * ((cikis * (1 - y * ac)) / (g * (1 + y * ag)) - 1)
        else:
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


def fazla_getiri(getiri, endeks_getiri):
    """Endekse göre fazla getiri: işlem getirisi − aynı tarihlerdeki endeks getirisi.
    BIST'te enflasyon dönemleri mutlak getiriyi şişirir; seçicilik gücü bu sütunla görülür."""
    g, e = np.asarray(getiri, float), np.asarray(endeks_getiri, float)
    return g - e


def endeks_donemi_getirisi(endeks_close, giris_tarih, cikis_tarih):
    """Her işlem için endeksin giriş ve çıkış günleri arasındaki getirisi (kapanıştan kapanışa, yaklaşık).
    endeks_close: tarih indeksli Series. Tarihler endekste yoksa önceki son değer kullanılır."""
    ec = endeks_close.dropna().sort_index()
    gi = ec.reindex(pd.DatetimeIndex(giris_tarih), method="ffill").to_numpy(float)
    ci = ec.reindex(pd.DatetimeIndex(cikis_tarih), method="ffill").to_numpy(float)
    return ci / gi - 1


def tarih_bootstrap(getiri, tarih, n=2000, kume="W", guven=0.90, tohum=0):
    """İşlem başı ortalama getiri için güven aralığı. Aynı haftada açılan işlemler birbirine bağlı olduğu için
    işlemler giriş haftasına göre kümelenir ve kümeler (haftalar) yeniden örneklenir.
    Dönüş: {ort, alt, ust, kume_sayisi, pozitif_olasilik}."""
    r = np.asarray(getiri, float)
    t = pd.DatetimeIndex(tarih)
    m = np.isfinite(r)
    r, t = r[m], t[m]
    if len(r) < 5:
        return {"ort": float(r.mean()) if len(r) else np.nan, "alt": np.nan, "ust": np.nan, "kume_sayisi": 0,
                "pozitif_olasilik": np.nan}
    k = pd.Series(r, index=t).groupby(t.to_period(kume))
    top, say = k.sum().to_numpy(float), k.count().to_numpy(float)
    K = len(top)
    rng = np.random.default_rng(tohum)
    sec = rng.integers(0, K, size=(n, K))
    ortlar = top[sec].sum(axis=1) / say[sec].sum(axis=1)
    a = (1 - guven) / 2
    return {"ort": float(r.mean()), "alt": float(np.quantile(ortlar, a)), "ust": float(np.quantile(ortlar, 1 - a)),
            "kume_sayisi": int(K), "pozitif_olasilik": float((ortlar > 0).mean())}


MALIYET_SENARYO = (0.001, 0.002, 0.003)   # gidiş-dönüş: düşük komisyonlu kurum / orta / varsayılan


def maliyet_duyarlilik(brut_getiri, senaryolar=MALIYET_SENARYO):
    """Maliyet ÖNCESİ işlem getirilerinden, farklı gidiş-dönüş maliyetlerinde beklenen getiri ve isabet.
    Dönüş: [(maliyet, beklenen, isabet)]."""
    r = np.asarray(brut_getiri, float)
    r = r[np.isfinite(r)]
    return [(m, float((r - m).mean()) if len(r) else np.nan, float(((r - m) > 0).mean()) if len(r) else np.nan)
            for m in senaryolar]


def bh_duzeltme(p_degerleri, q=0.10):
    """Benjamini–Hochberg: çoklu testte 'şans eseri iyi görünen' kurulumları ayıklar.
    Dönüş: her test için bool (yanlış keşif oranı q altında anlamlı mı)."""
    p = np.asarray(p_degerleri, float)
    n = len(p)
    if n == 0:
        return np.array([], bool)
    sira = np.argsort(p)
    esik = q * (np.arange(1, n + 1) / n)
    gecen = p[sira] <= esik
    k = np.max(np.where(gecen)[0]) + 1 if gecen.any() else 0
    out = np.zeros(n, bool)
    out[sira[:k]] = True
    return out


def bootstrap_p(getiri, tarih, n=2000, kume="W", tohum=0):
    """Tek yönlü p değeri (ortalama > 0 hipotezi için): kümelenmiş bootstrap'ta ortalamanın ≤ 0 çıkma oranı."""
    b = tarih_bootstrap(getiri, tarih, n=n, kume=kume, tohum=tohum)
    return 1.0 - b["pozitif_olasilik"] if np.isfinite(b["pozitif_olasilik"]) else 1.0


def portfoy_ozet(aylik_getiri, yil_periyot=12):
    """Periyodik (ör. aylık) portföy getirisinden yıllık getiri, oynaklık, Sharpe (risksiz 0), en büyük düşüş."""
    r = pd.Series(aylik_getiri, dtype=float).dropna()
    if len(r) < 3:
        return {"n": len(r)}
    egri = (1 + r).cumprod()
    yil = len(r) / yil_periyot
    yg = float(egri.iloc[-1] ** (1 / yil) - 1)
    vol = float(r.std(ddof=1) * np.sqrt(yil_periyot))
    dd = float((egri / egri.cummax() - 1).min())
    return {"n": len(r), "yillik": yg, "oynaklik": vol, "sharpe": yg / vol if vol > 0 else np.nan, "en_buyuk_dusus": dd,
            "toplam": float(egri.iloc[-1] - 1), "isabet": float((r > 0).mean())}


def kalibrasyon(p, y, kutular=(0, .3, .4, .5, .6, .7, 1.01)):
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = []
    for lo, hi in zip(kutular[:-1], kutular[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append((f"%{lo * 100:.0f}–{min(hi, 1) * 100:.0f}", int(m.sum()), float(p[m].mean()), float(y[m].mean())))
    return out
