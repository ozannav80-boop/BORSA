"""14.12.2026 denetimi (PLAN 34): aylık ilk-5 kuralının veri düzeltmeleriyle yeniden ölçümü → olcum/RAPOR_DENETIM.md
(rapor, olcum/denetim.py'nin RAPOR_29 bulgularını da özetler), olcum/sonuclar/denetim_ilk5.json.

Kural değişmez: her ay sonu `siralama.puan_tablosu` ile en güçlü 5, ertesi gün açılış al, sonraki ay sonunun ertesi günü
açılış değiştir; maliyet yalnız değişen hisselere. Sekiz yapılandırma: evren × veri × kayma (bkz. PLAN 34).

Kullanım: python -m olcum.denetim_ilk5
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum import dogrulama as DG
from olcum import evren as EV
from olcum.altyapi import supheli_gunler
from olcum.maliyet import KOMISYON, alis_fiyati, fiyat_adimi, satis_fiyati
from olcum.veri_duzelt import bolunmeler, duzelt, gercek_carpan, ham_oku
from olcum.veri_paneli import KOK_BAS, evren_listesi, hisse_hazirla, momentum_listeleri, piyasa, tarihce

KOK = Path(__file__).resolve().parent
SONUC = KOK / "sonuclar" / "denetim_ilk5.json"
TEKRAR = 1000
ESKI_DONEM = {"gelistirme": "Geliştirme 2018–2023", "dogrulama": "Doğrulama 2024 – 10.12.2025",
              "son_sinav": "Son 12 ay (11.12.2025 sonrası)"}
YENI_DONEM = {"gelistirme": "Geliştirme 2018–2022", "dogrulama": "Doğrulama 2023–2024", "son_sinav": "Son sınav 2025–2026"}
EVREN_AD = {"eski31": "bugünkü 31 hisse", "tarihsel": "tarihsel likit-30"}
VERI_AD = {"ham": "ham veri", "duz": "düzeltilmiş veri"}
KAYMA_AD = {"eski": "eski maliyet (%0,15 oransal)", "adim": "%0,15 + 1 fiyat adımı"}


def panel_kur(semboller, xu, duzeltilmis):
    sp = bolunmeler(semboller)
    out = {}
    for s in semboller:
        d = ham_oku(s)
        if d is None or len(d) < 300:
            continue
        if duzeltilmis:
            x, duz = duzelt(d)
        else:
            x, duz = d[["Open", "High", "Low", "Close", "Volume"]].astype(float), []
        car = gercek_carpan(x.index, sp.get(s), duz)
        x = x[x.index >= KOK_BAS]
        if len(x) < 300:
            continue
        X = hisse_hazirla(x, xu)
        X["CARPAN"] = car.reindex(X.index).to_numpy()
        X["SUPHELI"] = supheli_gunler(X, s)
        out[s] = X
    return out


def _acilis_sonraki(x, t):
    i = x.index.searchsorted(t, side="right")
    return i if i < len(x) and (x.index[i] - t).days <= 7 else None


def portfoy(p, listeler, evrenler, xu, adim):
    """Aylık satırlar: ay, getiri (maliyet sonrası), brut, esit (evren eşit ağırlık, maliyetsiz), xu100, usd_carpan,
    hisse getirileri (rastgele taban için)."""
    aylar = pd.DatetimeIndex(sorted(listeler))
    satir, onceki = [], set()
    for i in range(len(aylar) - 1):
        a, b = aylar[i], aylar[i + 1]
        sonraki = set(listeler[b])
        hisse = {}
        for s in evrenler[a]:
            x = p.get(s)
            if x is None:
                continue
            gi, ci = _acilis_sonraki(x, a), _acilis_sonraki(x, b)
            if gi is None or ci is None or x["SUPHELI"].iloc[gi:ci + 1].any():
                continue
            hisse[s] = (float(x["Open"].iloc[gi]), float(x["Open"].iloc[ci]), float(x["CARPAN"].iloc[gi]),
                        float(x["CARPAN"].iloc[ci]))
        r, rb = [], []
        sec = [s for s in listeler[a] if s in hisse]
        for s in sec:
            o0, o1, k0, k1 = hisse[s]
            al = (alis_fiyati(o0, k0) if adim else o0) * (1 + KOMISYON) if s not in onceki else o0
            sat = (satis_fiyati(o1, k1) if adim else o1) * (1 - KOMISYON) if s not in sonraki else o1
            r.append(sat / al - 1)
            rb.append(o1 / o0 - 1)
        xg, xc = _acilis_sonraki(xu, a), _acilis_sonraki(xu, b)
        if xg is None or xc is None:
            continue
        xr = float(xu["Open"].iloc[xc] / xu["Open"].iloc[xg] - 1)
        u0, u1 = float(xu["USD"].iloc[xg - 1]), float(xu["USD"].iloc[xc - 1])     # açılış anında bilinen kur
        tum = np.array([v[1] / v[0] - 1 for v in hisse.values()])
        satir.append({"ay": a, "getiri": float(np.mean(r)) if r else np.nan, "brut": float(np.mean(rb)) if rb else np.nan,
                      "esit": float(tum.mean()) if len(tum) else np.nan, "xu100": xr, "usd": u0 / u1, "tum": tum})
        onceki = set(sec)
    return pd.DataFrame(satir).set_index("ay")


def _yillik(r):
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    return float(np.prod(1 + r) ** (12 / len(r)) - 1) if len(r) else np.nan


def rastgele_yuzdelik(df, tekrar=TEKRAR, tohum=0):
    """Her ay evrenden rastgele 5 hisse (maliyetsiz) → aylık ortalama; ilk-5'in maliyetsiz aylık ortalamasının yüzdeliği."""
    rng = np.random.default_rng(tohum)
    ort = np.zeros(tekrar)
    n = 0
    for tum in df["tum"]:
        if len(tum) < 5:
            continue
        sec = np.argsort(rng.random((tekrar, len(tum))), axis=1)[:, :5]
        ort += tum[sec].mean(axis=1)
        n += 1
    ort /= max(n, 1)
    v = float(df["brut"].mean())
    return float((ort < v).mean()), float(np.quantile(ort, 0.95))


def donem_ozet(df):
    d = df.dropna(subset=["getiri"])
    if d.empty:
        return {"ay": 0}
    yuz, p95 = rastgele_yuzdelik(d)
    usd_p = (1 + d["getiri"]) * d["usd"] - 1
    usd_x = (1 + d["xu100"]) * d["usd"] - 1
    return {"ay": int(len(d)), "yillik": _yillik(d["getiri"]), "xu100_yillik": _yillik(d["xu100"]),
            "esit_yillik": _yillik(d["esit"]), "fark_xu": float((d["getiri"] - d["xu100"]).mean()),
            "fark_esit": float((d["getiri"] - d["esit"]).mean()), "gecti_oran": float((d["getiri"] > d["xu100"]).mean()),
            "usd_yillik": _yillik(usd_p), "xu100_usd_yillik": _yillik(usd_x), "rastgele_yuzdelik": yuz,
            "rastgele_p95_brut": p95, "brut_aylik": float(d["brut"].mean())}


def eski_sart(o):
    g, d = o["gelistirme"], o["dogrulama"]
    if not g.get("ay") or not d.get("ay"):
        return False
    return bool(g["fark_xu"] > 0 and g["fark_esit"] > 0 and d["fark_xu"] > 0 and d["fark_esit"] > 0
                and d["yillik"] > d["xu100_yillik"])


def adim_maliyet_tablosu(p):
    """Eski 31 hisse: yıllara göre ortalama gidiş-dönüş fiyat adımı maliyeti (2 adım / gerçek açılış fiyatı)."""
    satir = {}
    for s, x in p.items():
        g = (x["Open"] * x["CARPAN"]).dropna()
        g = g[g > 0]
        k = 2 * fiyat_adimi(g.to_numpy()) / g.to_numpy()
        for y, v in pd.Series(k, index=g.index).groupby(g.index.year):
            satir.setdefault(y, []).append(float(v.mean()))
    return {int(y): float(np.mean(v)) for y, v in sorted(satir.items()) if y >= 2018}


def duzeltilen_siralari(paneller, evren, ay=6):
    """Bugünkü 31'de düzeltilen hisselerin, sıçramadan sonraki ay sonlarında ham ve düzeltilmiş veriyle sırası."""
    import siralama as S
    from olcum.veri_duzelt import buyuk_sicramalar
    out = []
    for s in evren:
        d = ham_oku(s)
        if d is None:
            continue
        for t in [r[0] for r in buyuk_sicramalar(d) if r[2]]:
            t = pd.Timestamp(t)
            if t < pd.Timestamp("2018-01-01"):
                continue
            takvim = paneller["duz"][s].index
            for a in [a for a in S.ay_sonlari(takvim) if a >= t][:ay]:
                sira = []
                for v in ("ham", "duz"):
                    pt = S.puan_tablosu(S.gun_tablosu({k: paneller[v][k] for k in evren if k in paneller[v]}, a))
                    pt = pt.dropna(subset=["puan"])
                    sira.append(list(pt.index).index(s) + 1 if s in pt.index else None)
                out.append({"sembol": s, "sicrama": str(t.date()), "ay": str(a.date()), "ham": sira[0], "duz": sira[1],
                            "evren": len(pt)})
    return out


def calistir():
    tar = tarihce()
    xu = piyasa()
    semboller = sorted(set(tar[tar.sira <= 30].sembol) | set(EV.BIST))
    paneller = {v: panel_kur(semboller, xu, v == "duz") for v in ("ham", "duz")}
    print("paneller hazır", {k: len(v) for k, v in paneller.items()}, flush=True)
    sonuc, listeler_hepsi = {}, {}
    for ev in ("eski31", "tarihsel"):
        for vr in ("ham", "duz"):
            p = paneller[vr]
            listeler = momentum_listeleri(p, tar, sabit_evren=EV.BIST if ev == "eski31" else None)
            evrenler = {a: (EV.BIST if ev == "eski31" else evren_listesi(tar, a)) for a in listeler}
            listeler_hepsi[(ev, vr)] = listeler
            for ky in ("eski", "adim"):
                df = portfoy(p, listeler, evrenler, xu, ky == "adim")
                ad = f"{ev}|{vr}|{ky}"
                eski = {k: donem_ozet(df[[EV.donem(a) == k for a in df.index]]) for k in ESKI_DONEM}
                yeni = {k: donem_ozet(df[[DG.donem(a) == k for a in df.index]]) for k in YENI_DONEM}
                yillar = {int(yl): donem_ozet(g) for yl, g in df.groupby(df.index.year) if yl >= 2018}
                sonuc[ad] = {"eski_donem": eski, "yeni_donem": yeni, "eski_sart": eski_sart(eski), "yeni_sart": eski_sart(yeni),
                             "yillar": yillar}
                print(ad, "eski şart:", sonuc[ad]["eski_sart"], flush=True)
    liste_farki = {ev: sum(set(listeler_hepsi[(ev, "ham")][k]) != set(listeler_hepsi[(ev, "duz")].get(k, []))
                           for k in listeler_hepsi[(ev, "ham")]) for ev in ("eski31", "tarihsel")}
    ay_sayisi = len(listeler_hepsi[("eski31", "ham")])
    siralar = duzeltilen_siralari(paneller, EV.BIST)
    ana = sonuc["tarihsel|duz|adim"]
    out = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "yapilandirma": sonuc,
           "karar": "GEÇİYOR" if ana["eski_sart"] else "GEÇMİYOR", "liste_farki": liste_farki, "ay_sayisi": ay_sayisi, "duzeltilen_siralari": siralar, "adim_maliyeti": adim_maliyet_tablosu(
               {s: x for s, x in paneller["duz"].items() if s in EV.BIST})}
    SONUC.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    from olcum.denetim_rapor import yaz
    yaz(out)
    return out


if __name__ == "__main__":
    calistir()
