"""Koşullu işlem planı: alım bölgesi, zarar kes, hedefler ve planın geçmiş karnesi.

Kural (canlıda ve geçmiş testte aynı):
  alım bölgesi = en yakın güçlü destek (S1) ile S1 + 0,25 ATR arası; limit emir S1 + 0,25 ATR
  zarar kes    = S1 − 1 ATR (bu seviyeye inilirse çıkılır)
  hedef 1      = en yakın direnç (R1), girişin en az 1 ATR üstündeyse; değilse giriş + 2 × risk
  hedef 2      = ikinci direnç ya da giriş + 3 × risk (yalnızca bilgi)
  kırılım      = R1 üzerinde günlük kapanış olursa alım, zarar kes R1 − 1 ATR, hedef R1 + 2 ATR
Geçmiş test: emir 10 işlem günü geçerli, pozisyon en çok 40 gün tutulur; aynı gün hem stop hem
hedef görülürse zarar sayılır (temkinli). Maliyet her yönde komisyon + kayma.
Bu bir kuraldır, tavsiye değildir; karnesi planın yanında gösterilir.
"""
import math

import numpy as np

from seviyeler import KAYNAK_AD, seviye_serisi, seviyeler

BOLGE_ATR = 0.25
STOP_ATR = 1.0
GECERLILIK = 10
MAKS_TUTMA = 40
TEST_GUN = 1250          # yaklaşık 5 yıl
MALIYET = 0.0015         # tek yön (komisyon + kayma), motorla aynı


def fiyat_adimi(fiyat, bist=True):
    """Borsa İstanbul fiyat adımı. Öteki piyasalarda 0,01; 1'in altındaki fiyatta dört anlamlı basamak (XRP 0,7497 -> 0,0001; SHIB 0,000007930 -> 0,000000001)."""
    if not bist:
        return 0.01 if not 0 < fiyat < 1 else 10.0 ** (math.floor(math.log10(fiyat)) - 3)
    for sinir, adim in ((20, 0.01), (50, 0.02), (100, 0.05), (250, 0.10), (500, 0.25), (1000, 0.5), (2500, 1.0)):
        if fiyat < sinir:
            return adim
    return 2.5


def _yuvarla(p, adim, yon=0):
    if p is None or not math.isfinite(p):
        return None
    k = p / adim
    k = math.floor(k + 1e-9) if yon < 0 else math.ceil(k - 1e-9) if yon > 0 else round(k)
    return round(k * adim, 4 if adim >= 1e-4 else 12)


def _kural(c, a, s1, r1):
    """Tek gün için plan sayıları (yuvarlamasız). s1/r1 NaN olabilir."""
    if not (np.isfinite(a) and a > 0 and np.isfinite(s1)):
        return None
    giris = s1 + BOLGE_ATR * a
    stop = s1 - STOP_ATR * a
    risk = giris - stop
    h1 = r1 if np.isfinite(r1) and r1 >= giris + a else giris + 2 * risk
    return giris, stop, h1


def haftalik_dip(d, giris, a, n=2, bakis=52):
    """Girişin altındaki en yakın TEYİTLİ haftalık dip (yalnızca bilgi; olcum/RAPOR_10_STOP.md). Haftalık dip: düşüğü iki
    önceki ve iki sonraki haftanınkinden küçük; içinde bulunulan (tamamlanmamış) hafta kullanılmaz. Yoksa None."""
    import pandas as pd
    if giris is None or not a or len(d) < 60:
        return None
    _ix = pd.DatetimeIndex(d.index)
    hafta = (_ix.tz_localize(None) if _ix.tz is not None else _ix).to_period("W-FRI")   # yerel gün korunur
    L = pd.Series(d["Low"].to_numpy(float), index=hafta).groupby(level=0).min()
    if hafta[-1] == L.index[-1] and pd.Timestamp(d.index[-1]).weekday() < 4:
        L = L.iloc[:-1]                                   # bu hafta bitmedi
    v = L.to_numpy()
    aday = [v[w] for w in range(max(n, len(v) - bakis), len(v) - n)
            if v[w] < v[w - n:w].min() and v[w] < v[w + 1:w + 1 + n].min() and v[w] < giris - 0.1 * a]
    return max(aday) if aday else None


def islem_plani(d, sembol=""):
    """Son gün için koşullu plan. d: OHLCV (fiyatsız satırlar atılmış)."""
    bist = sembol.upper().endswith(".IS")
    sv = seviyeler(d)
    c, a = sv["fiyat"], sv["atr"]
    if not a:
        return None
    des, dir_ = sv["destek"], sv["direnc"]
    adim = fiyat_adimi(c, bist)
    p = {"fiyat": c, "atr": a, "adim": adim, "bist": bist}

    s1 = des[0]["p"] if des else float("nan")
    r1 = dir_[0]["p"] if dir_ else float("nan")
    k = _kural(c, a, s1, r1)
    if k:
        giris, stop, h1 = k
        risk = giris - stop
        h2 = dir_[1]["p"] if len(dir_) > 1 and dir_[1]["p"] > h1 else giris + 3 * risk
        p.update(
            alim_alt=_yuvarla(s1, adim, -1), alim_ust=_yuvarla(giris, adim, 1),
            stop=_yuvarla(stop, adim, -1), hedef1=_yuvarla(h1, adim, -1), hedef2=_yuvarla(h2, adim, -1),
            destek_kaynak=des[0]["kaynak"], destek_guc=des[0]["guc"],
            destek_kaynak_ad=[KAYNAK_AD.get(k_, k_) for k_ in des[0]["kaynak"]],
        )
        p["risk_odul"] = round((p["hedef1"] - p["alim_ust"]) / max(p["alim_ust"] - p["stop"], 1e-9), 2)
        p["stop_yuzde"] = p["stop"] / p["alim_ust"] - 1
        p["hedef1_yuzde"] = p["hedef1"] / p["alim_ust"] - 1
        p["hedef2_yuzde"] = p["hedef2"] / p["alim_ust"] - 1
        hd = haftalik_dip(d, giris, a)
        if hd is not None and hd - 0.5 * a > 0:
            p["haftalik_stop"] = _yuvarla(hd - 0.5 * a, adim, -1)
            p["haftalik_stop_yuzde"] = p["haftalik_stop"] / p["alim_ust"] - 1
        uzak = (c - p["alim_ust"]) / a
        if c <= p["alim_ust"]:
            p["durum"], p["durum_kod"] = "Fiyat alım bölgesinde", "bolgede"
        elif uzak <= 1.5:
            p["durum"], p["durum_kod"] = f"Fiyat bölgeye yakın, %{(c / p['alim_ust'] - 1) * 100:.1f} üstünde", "yakin"
        else:
            p["durum"], p["durum_kod"] = f"Fiyat bölgenin %{(c / p['alim_ust'] - 1) * 100:.1f} üstünde; limit emirle bekle", "uzak"
    else:
        p["durum"], p["durum_kod"] = "Yakında güçlü destek yok; alım planı kurulamadı", "yok"

    if dir_:
        r = dir_[0]["p"]
        p.update(kirilim=_yuvarla(r, adim, 1), kirilim_stop=_yuvarla(r - STOP_ATR * a, adim, -1),
                 kirilim_hedef=_yuvarla(r + 2 * STOP_ATR * a, adim, -1), direnc_kaynak=dir_[0]["kaynak"])
    return p


def _simule(o, h, l, c, giris_gunu, giris_fiyat, stop, hedef):
    """Girişten sonra stop/hedef/süre. Dönüş: (çıkış_günü, çıkış_fiyatı, sonuç)."""
    n = len(c)
    son = min(n - 1, giris_gunu + MAKS_TUTMA)
    if l[giris_gunu] <= stop:                 # giriş günü stop da görüldüyse: zarar (temkinli)
        return giris_gunu, min(giris_fiyat, stop), "stop"
    for j in range(giris_gunu + 1, son + 1):
        if l[j] <= stop:                       # aynı gün ikisi de görülürse zarar sayılır
            return j, min(o[j], stop), "stop"
        if h[j] >= hedef:
            return j, max(o[j], hedef), "hedef"
    return son, c[son], "sure"


def plan_karnesi(d, test_gun=TEST_GUN):
    """Aynı kuralın bu hissenin geçmişindeki sonucu (geleceği görmeden, maliyet sonrası)."""
    if len(d) < 300:
        return None
    sv = seviye_serisi(d, bas=max(250, len(d) - test_gun))   # kural yalnızca bu günlerde çalışır; öncesi gereksiz
    from gostergeler import atr
    A = atr(d).to_numpy(float)
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    S1, R1 = sv["S1"].to_numpy(float), sv["R1"].to_numpy(float)
    n = len(d)
    t = max(250, n - test_gun)
    islemler, sureler = [], []
    while t < n - 1:
        k = _kural(c[t], A[t], S1[t], R1[t])
        if not k or k[1] <= 0:
            t += 1
            continue
        giris, stop, hedef = k
        girdi = None
        for j in range(t + 1, min(n, t + 1 + GECERLILIK)):
            if l[j] <= giris:
                girdi = (j, min(o[j], giris))
                break
        if girdi is None:
            t += GECERLILIK
            continue
        j, gf = girdi
        cj, cf, sonuc = _simule(o, h, l, c, j, gf, stop, hedef)
        if sonuc == "sure" and cj >= n - 1 and cj - j < MAKS_TUTMA:
            break  # henüz bitmemiş işlem sayılmaz
        net = (cf * (1 - MALIYET)) / (gf * (1 + MALIYET)) - 1
        islemler.append((sonuc, net))
        sureler.append(cj - j + 1)
        t = cj + 1
    if not islemler:
        return {"n": 0}
    nets = np.array([x[1] for x in islemler])
    ort_sure = float(np.mean(sureler))
    gun = int(round(ort_sure))
    # karşılaştırma: aynı dönemde herhangi bir günde alıp ortalama süre kadar tutmak
    bas = max(250, n - test_gun)
    taban = c[bas + gun:] / c[bas:n - gun] - 1 if n - gun > bas else np.array([])
    return {
        "n": len(islemler),
        "hedef_orani": float(np.mean([s == "hedef" for s, _ in islemler])),
        "stop_orani": float(np.mean([s == "stop" for s, _ in islemler])),
        "kazanan_orani": float(np.mean(nets > 0)),
        "ortalama": float(nets.mean()),
        "toplam": float(np.prod(1 + nets) - 1),
        "ort_sure": ort_sure,
        "taban": float(np.mean(taban) - 2 * MALIYET) if len(taban) else None,
        "yil": round(min(test_gun, n - 250) / 250, 1),
    }
