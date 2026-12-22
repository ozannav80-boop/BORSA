"""Kontrol listesi (kontrol_listesi.isiklar) işe yarıyor mu? Ön kayıt: aşağıdaki kurallar sonuca bakılmadan yazıldı.

Olay: tepki_motoru planı t-1'e kadarki veriyle; tepki = bölgeye değip üstünde yeşil kapanış, tetik = tetiğin üstünde kapanış (hacim
şartı burada aranmaz, ışıklardan biridir). Işıklar t kapanışıyla. Giriş t+1 açılışı, yarısı hedef1, yarısı hedef2, ortak zarar kes,
en çok 10 gün, olcum/maliyet. Aynı gün stop ve hedef değerse stop sayılır. Kontrol: aynı hisse ve dönemden 10 rastgele gün, aynı ATR
uzaklıkları. Kümeler: 0-3, 4-5, 6-7 yeşil ışık.
GEÇME: 6-7 ışık kümesi, geliştirme (2018-2023) ve doğrulama (2024-2025.12.10) dönemlerinin İKİSİNDE n>=30, ort R>0, kontrolden >=0,10 R iyi.
Son sınav dönemine bakılmaz. Bugünkü BIST 50 listesi kullanıldığı için hayatta kalan hisse yanlılığı vardır.
Çalıştır: python -m olcum.kontrol_listesi_testi
"""
import json
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
import analiz_motoru as M  # noqa: E402
import kontrol_listesi as K  # noqa: E402
import tepki_motoru as T  # noqa: E402
from olcum.evren import DOGRULAMA_SON, OLCUM_BAS, donem  # noqa: E402
from olcum.maliyet import net_getiri  # noqa: E402

SURE, KONTROL_N, MIN_N, FARK = 10, 10, 30, 0.10
_G = None


def _bir(o, h, l, c, i, zk, hd):
    son = min(i + SURE, len(o))
    for j in range(i, son):
        if l[j] <= zk:
            return min(o[j], zk)
        if h[j] >= hd:
            return max(o[j], hd)
    return c[son - 1]


def sim(o, h, l, c, i, zk, h1, h2):
    g = o[i]
    if not zk < g < h1:
        return None
    risk = (g - zk) / g
    return float(np.mean([net_getiri(g, _bir(o, h, l, c, i, zk, z)) for z in (h1, max(h1, h2))])) / risk


def guc_tablosu():
    global _G
    if _G is None:
        r = {}
        for s in M.bist50():
            d = M.onbellek_yukle(s)
            if d is not None and len(d) > 64:
                r[s] = M.naif(d)["Close"].astype(float).pct_change(63, fill_method=None)
        t = pd.DataFrame(r)
        n = t.notna().sum(axis=1)
        _G = ((t.rank(axis=1) - 1).div(n - 1, axis=0)).where(n >= 21)
    return _G


def hisse(s):
    d = M.onbellek_yukle(s)
    if d is None or len(d) < 400:
        return []
    d = M.naif(d)
    d = d[d.index <= DOGRULAMA_SON + pd.Timedelta(days=20)]
    o, h, l, c = (d[k].astype(float).values for k in ("Open", "High", "Low", "Close"))
    idx, atr = d.index, M._atr(d).values
    se = K.seriler(d, M.naif(M.onbellek_yukle("XU100.IS"))["Close"])
    gc = guc_tablosu()[s].reindex(idx)
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    bas, out = max(idx.searchsorted(OLCUM_BAS), 260), []
    gunler = np.arange(bas, len(d) - SURE - 1)
    dn = np.array([donem(g) for g in idx])
    for t in gunler:
        if idx[t] > DOGRULAMA_SON:
            break
        at, ay = c[t] > o[t] and l[t] < c[t - 1] - 0.2 * atr[t - 1], c[t] > c[t - 1]
        if not (at or ay):
            continue
        x, a = d.iloc[max(0, t - 400):t], float(atr[t - 1])
        try:
            kv = T.kisa_vade(x, a, M.seviyeler(x, a), olcum={})
        except Exception:
            continue
        for p in kv["planlar"]:
            b = p["bolge"]
            if not ((p["kod"] == "tepki" and at and l[t] <= b["ust"] < c[t]) or (p["kod"] == "tetik" and ay and c[t] > p["giris"])):
                continue
            r = sim(o, h, l, c, t + 1, p["zarar_kes"], p["hedef1"], p["hedef2"])
            if r is None:
                continue
            g = o[t + 1]
            u = [(z - g) / a for z in (p["zarar_kes"], p["hedef1"], p["hedef2"])]
            ayni = gunler[(dn[gunler] == dn[t]) & (abs(gunler - t) > SURE)]
            kr = [sim(o, h, l, c, k, *(o[k] + z * atr[k - 1] for z in u)) for k in rng.choice(ayni, min(KONTROL_N, len(ayni)), replace=False)]
            kr = [z for z in kr if z is not None]
            v = gc.iloc[t]
            i7 = K.isiklar(se.iloc[t], None if pd.isna(v) else float(v), p["net_ro_kar"])
            out.append(dict(sembol=s, tarih=f"{idx[t]:%Y-%m-%d}", kod=p["kod"], donem=dn[t], R=r, kontrol_R=float(np.mean(kr)) if kr else np.nan,
                            isik=sum(z[1] is True for z in i7), **{f"i{j}": z[1] for j, z in enumerate(i7)}))
    return out


def ozet(z):
    z = z[z["kontrol_R"].notna()]
    if not len(z):
        return {"n": 0}
    return dict(n=len(z), ort_R=round(z["R"].mean(), 3), kontrol_R=round(z["kontrol_R"].mean(), 3), isabet=round((z["R"] > 0).mean(), 3))


def main():
    with ProcessPoolExecutor() as ex:
        df = pd.DataFrame([e for r in ex.map(hisse, M.bist50()) for e in r])
    df["kova"] = df["isik"].map(K.kova)
    dnm = {}
    for d in ("gelistirme", "dogrulama"):
        y = df[df["donem"] == d]
        dnm[d] = {"hepsi": ozet(y), **{k: ozet(y[y["kova"] == k]) for _, _, k in K.KOVA},
                  "tek_isik": {f"i{j}": {"yesil": ozet(y[y[f"i{j}"] == True]), "degil": ozet(y[y[f"i{j}"] != True])} for j in range(7)}}  # noqa: E712
    cok = [dnm[d]["cok"] for d in dnm]
    gecti = all(z["n"] >= MIN_N and z["ort_R"] > 0 and z["ort_R"] - z["kontrol_R"] >= FARK for z in cok)
    out = dict(gecti=bool(gecti), olay=len(df), hisse=int(df["sembol"].nunique()), donemler=dnm,
               not_="Ön kayıtlı. Son sınav dönemine bakılmadı. Hayatta kalan yanlılığı var. Yatırım tavsiyesi değildir.")
    K.OLCUM.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
