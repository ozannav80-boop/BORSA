"""Aşama 2: H1–H5 ölçümü (PLAN.md 32) → olcum/RAPOR_30_KURALLAR.md, olcum/sonuclar/h_kurallar.json

Kullanım: python -m olcum.h_testi          (geliştirme + doğrulama; son sınav kilitliyse gösterilmez)
          son sınav yalnızca olcum/son_sinav.py ile, tek kez.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum import deneme_kaydi as DK
from olcum import istatistik as I
from olcum.altyapi import md_tablo, sayi, yuzde
from olcum.dogrulama import DONEM_AD, DONEMLER, donem_dizisi, son_sinav_acik_mi
from olcum.evren import BIST
from olcum.h_kurallar import KURALLAR, islemler
from olcum.tabanlar import Havuz, momentum_portfoy, pencere_getirisi, rastgele_taban, yillik, yuzdelik
from olcum.veri_paneli import evren_maskesi, ilk5_maskesi, momentum_listeleri, panel

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_30_KURALLAR.md"
SONUC = KOK / "sonuclar" / "h_kurallar.json"
ISLEM_DOSYA = KOK / "sonuclar" / "h_islemler.csv"
N_MIN = {"dogrulama": 30, "son_sinav": 10}


def varyantlar():
    v = []
    for k in ("H1", "H2", "H3"):
        v.append((k, k, False))
        v.append((k + "f", k, True))
    v += [(k, k, False) for k in KURALLAR if k.startswith("H5")]
    return v


def hazirla():
    p, xu, tar = panel()
    L = momentum_listeleri(p, tar)
    m5 = ilk5_maskesi(p, L)
    ev = evren_maskesi(p, tar)
    xr = xu["REJIM_USD"].astype(float)
    rej = {s: xr.reindex(x.index, method="ffill").fillna(0).astype(bool) for s, x in p.items()}
    aylik, gunluk = momentum_portfoy(p, L, xu)
    return {"p": p, "xu": xu, "tar": tar, "L": L, "m5": m5, "ev": ev, "rej": rej, "aylik": aylik, "gunluk": gunluk,
            "havuz": Havuz(p)}


def kural_islemleri(D, kod, filtre):
    ad, fn, yon, ilk5 = KURALLAR[kod]
    parca = []
    for s, x in D["p"].items():
        uygun = (D["m5"][s] if ilk5 else D["ev"][s])
        if filtre:
            uygun = uygun & D["rej"][s]
        df = islemler(x, fn(x), yon, uygun, s)
        if len(df):
            parca.append(df)
    if not parca:
        return pd.DataFrame()
    df = pd.concat(parca, ignore_index=True)
    df["donem"] = donem_dizisi(df["sinyal_tarih"])
    df["ilk5_pencere"] = pencere_getirisi(D["gunluk"], df["giris_tarih"], df["cikis_tarih"])
    df["ilk5e_gore"] = df["net"] - df["ilk5_pencere"]
    return df


def uygun_maske(D, kod, filtre):
    ilk5 = KURALLAR[kod][3]
    return {s: ((D["m5"][s] if ilk5 else D["ev"][s]) & (D["rej"][s] if filtre else True)) for s in D["p"]}


def donem_istatistik(D, df, kod, filtre, dn):
    d = df[df.donem == dn] if len(df) else df
    o = I.ozet(d, getiri="net", fazla="fazla", R="R")
    if o["n"] == 0:
        return o
    a, b = DONEMLER[dn]
    konum = D["havuz"].konumlar(D["p"], uygun_maske(D, kod, filtre), a, b)
    rt = rastgele_taban(D["havuz"], konum, d["gun"].to_numpy(int), o["n"])
    o.update({"rastgele_ort": rt["ort"], "rastgele_p95": rt["p95"], "rastgele_yuzdelik": yuzdelik(o["ort_fazla"], rt["dagilim"]),
              "ilk5e_gore": float(d["ilk5e_gore"].mean()), "usd": float(d["usd"].mean()),
              "maks_dusus_fazla": I.maks_dusus(d.sort_values("cikis_tarih")["fazla"]),
              "p": I.bootstrap_p(d["fazla"].to_numpy(float), d["giris_tarih"]),
              "sharpe": I.sharpe(d["fazla"]), "yilda": o["n"] / max((min(b, d["cikis_tarih"].max()) - a).days / 365.25, 0.5)})
    return o


def baz_ozet(D, sabit=None):
    """Momentum ilk-5 ve XU100: dönem yıllık getirisi."""
    if sabit is None:
        aylik = D["aylik"]
    else:
        L = momentum_listeleri({s: D["p"][s] for s in sabit if s in D["p"]}, sabit_evren=[s for s in sabit if s in D["p"]])
        aylik, _ = momentum_portfoy(D["p"], L, D["xu"])
    out = {}
    for dn, (a, b) in DONEMLER.items():
        m = (aylik.index >= a) & (aylik.index <= b)
        out[dn] = {"ilk5_yillik": yillik(aylik.getiri[m]), "xu100_yillik": yillik(aylik.xu100[m]),
                   "ilk5_aylik_fazla": float((aylik.getiri[m] - aylik.xu100[m]).mean()), "ay": int(m.sum())}
    return out


def calistir(son=False):
    D = hazirla()
    donemler = ["gelistirme", "dogrulama"] + (["son_sinav"] if son else [])
    sonuc, tum = {}, []
    for ad, kod, filtre in varyantlar():
        print("  ", ad, flush=True)
        df = kural_islemleri(D, kod, filtre)
        if not son and len(df):
            df = df[df.donem != "son_sinav"]
        ist = {dn: donem_istatistik(D, df, kod, filtre, dn) for dn in donemler}
        sonuc[ad] = {"kod": kod, "filtre": filtre, "ad": KURALLAR[kod][0] + (" + rejim filtresi" if filtre else ""), "donem": ist}
        if len(df):
            tum.append(df.assign(varyant=ad))
    # çoklu test (doğrulama)
    adlar = list(sonuc)
    p = [sonuc[a]["donem"]["dogrulama"].get("p", 1.0) for a in adlar]
    q = I.bh_q(p)
    for a, qq in zip(adlar, q):
        dg = sonuc[a]["donem"]["dogrulama"]
        DK.kaydet(f"asama2:{a}", asama="2", aile="H1-H5", ad=a, aciklama=sonuc[a]["ad"], donem="dogrulama",
                  n=dg.get("n", 0), ort_fazla=dg.get("ort_fazla"), p=dg.get("p"), q=float(qq), sharpe=dg.get("sharpe"))
    N = DK.deneme_sayisi()
    sh = np.array([sonuc[a]["donem"]["dogrulama"].get("sharpe", np.nan) for a in adlar], float)
    V = float(np.nanvar(sh, ddof=1)) if np.isfinite(sh).sum() > 2 else 0.01
    for a, qq in zip(adlar, q):
        dg = sonuc[a]["donem"]["dogrulama"]
        dsr = np.nan
        if dg.get("n", 0) >= 10:
            d = pd.concat(tum)
            r = d[(d.varyant == a) & (d.donem == "dogrulama")]["fazla"].to_numpy(float)
            dsr = I.deflated_sharpe(r, N, V)["dsr"]
        dg["q"], dg["dsr"] = float(qq), dsr
        sonuc[a]["karar"] = karar(sonuc[a], son)
        DK.kaydet(f"asama2:{a}", dsr=dsr, sonuc=sonuc[a]["karar"])
    h4 = h4_karsilastir(sonuc, donemler)
    baz = {"ana": baz_ozet(D), "eski31": baz_ozet(D, BIST)}
    out = {"tarih": datetime.now().strftime("%Y-%m-%d %H:%M"), "son_sinav_acik": son, "deneme_sayisi": N,
           "sharpe_varyans": V, "kurallar": sonuc, "h4": h4, "baz": baz,
           "evren": f"tarihsel likit-30 ({len(D['p'])} hisse verisi)"}
    SONUC.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    if tum:
        pd.concat(tum).to_csv(ISLEM_DOSYA, index=False, encoding="utf-8")
    rapor_yaz(out)
    return out, D


def karar(k, son):
    dg = k["donem"]["dogrulama"]
    if dg.get("n", 0) < N_MIN["dogrulama"]:
        return "KARAR VERİLEMEZ"
    ok = (dg["ort_fazla"] > 0 and dg["ort_fazla"] > dg["rastgele_p95"] and dg["q"] <= 0.10
          and np.isfinite(dg["dsr"]) and dg["dsr"] > 0.95)
    if not ok:
        return "GEÇMEDİ"
    if not son:
        return "DOĞRULAMADA GEÇTİ – SON SINAV BEKLİYOR"
    ss = k["donem"].get("son_sinav", {})
    if ss.get("n", 0) < N_MIN["son_sinav"]:
        return "KARAR VERİLEMEZ (son sınavda az işlem)"
    return "GEÇTİ" if ss["ort_fazla"] > 0 else "GEÇMEDİ (son sınavda işaret döndü)"


def h4_karsilastir(sonuc, donemler):
    out = {}
    for k in ("H1", "H2", "H3"):
        out[k] = {}
        for dn in donemler:
            a, b = sonuc[k]["donem"][dn], sonuc[k + "f"]["donem"][dn]
            if a.get("n", 0) and b.get("n", 0):
                out[k][dn] = {"fark_fazla": b["ort_fazla"] - a["ort_fazla"], "dusus_filtresiz": a["maks_dusus_fazla"],
                              "dusus_filtreli": b["maks_dusus_fazla"], "n_filtresiz": a["n"], "n_filtreli": b["n"]}
    iyi = {dn: sum(1 for k in out if dn in out[k] and out[k][dn]["fark_fazla"] > 0
                   and out[k][dn]["dusus_filtreli"] > out[k][dn]["dusus_filtresiz"]) for dn in donemler}
    out["faydali"] = (iyi.get("dogrulama", 0) >= 2 and iyi.get("son_sinav", 0) >= 2) if "son_sinav" in donemler else None
    out["iyi_sayisi"] = iyi
    return out


def _f(x, f=yuzde, **kw):
    return f(x, **kw) if x is not None and np.isfinite(x) else "—"


def rapor_yaz(o):
    son = o["son_sinav_acik"]
    dns = ["gelistirme", "dogrulama"] + (["son_sinav"] if son else [])
    L = ["# RAPOR 30 — Aşama 2: aday kurallar H1–H5", "",
         f"Tarih: {o['tarih']}. Ön kayıt: PLAN.md madde 32 (commit `e86a3b8`, ölçümden önce). Evren: {o['evren']}. "
         "Maliyet: her yönde %0,15 + girişte ve çıkışta 1 fiyat adımı. Giriş t+1 açılış.",
         f"Deneme sayısı (DSR için, `deneme_kaydi.csv`): {o['deneme_sayisi']}. Son sınav: "
         + ("**açıldı** (tek kez)." if son else "henüz açılmadı (yalnız geliştirme ve doğrulama)."), "",
         "Sütunlar: işlem sayısı, isabet (net getirisi > 0 olan işlem oranı), beklenti R, işlem başı net getiri, XU100'e göre "
         "fazla getiri, rastgele girişin %95 dilimi ve kuralın o dağılımdaki yüzdeliği, ilk-5'i tutmaya göre, USD bazında net, "
         "fazla getiri dizisinin en büyük düşüşü*, en uzun kayıp serisi, q (BH), DSR (yalnız doğrulama).",
         "*En büyük düşüş: işlemlerin XU100'e göre fazla getirileri çıkış sırasıyla TOPLANDIĞINDA (her işleme aynı tutar) "
         "zirveden en büyük geri gidiş, yüzde puan toplamı; bir portföyün düşüşü değildir, kurallar arası kıyas içindir.", ""]
    for dn in dns:
        L += [f"## {DONEM_AD[dn]}", ""]
        rows = []
        for a, k in o["kurallar"].items():
            d = k["donem"].get(dn, {})
            if not d.get("n"):
                rows.append([a, k["ad"], 0] + ["—"] * 12)
                continue
            rows.append([a, k["ad"], d["n"], _f(d["isabet"], nd=0), _f(d.get("beklenti_R"), sayi),
                         _f(d["ort_getiri"], nd=2, isaret=True), _f(d["ort_fazla"], nd=2, isaret=True),
                         _f(d["rastgele_p95"], nd=2, isaret=True), _f(d["rastgele_yuzdelik"], nd=0),
                         _f(d["ilk5e_gore"], nd=2, isaret=True), _f(d["usd"], nd=2, isaret=True),
                         _f(d["maks_dusus_fazla"], nd=0), d["kayip_serisi"],
                         _f(d.get("q"), sayi) if dn == "dogrulama" else "—", _f(d.get("dsr"), sayi) if dn == "dogrulama" else "—"])
        L += [md_tablo(rows, ["Kod", "Kural", "İşlem", "İsabet", "Beklenti R", "Net", "XU100'e göre", "Rastgele %95",
                              "Yüzdelik", "İlk-5'e göre", "USD", "En büyük düşüş*", "Kayıp serisi", "q", "DSR"]), ""]
    L += ["## Karar", "", md_tablo([[a, k["ad"], k["karar"]] for a, k in o["kurallar"].items()], ["Kod", "Kural", "Karar"]), ""]
    h4 = o["h4"]
    L += ["## H4 rejim filtresi (XU100 dolar bazında 200 gün ortalaması üstü)", ""]
    rows = []
    for k in ("H1", "H2", "H3"):
        for dn in dns:
            r = h4[k].get(dn)
            if r:
                rows.append([k, DONEM_AD[dn], f"{r['n_filtresiz']} → {r['n_filtreli']}", _f(r["fark_fazla"], nd=2, isaret=True),
                             f"{_f(r['dusus_filtresiz'], nd=0)} → {_f(r['dusus_filtreli'], nd=0)}"])
    L += [md_tablo(rows, ["Kural", "Dönem", "İşlem (filtresiz → filtreli)", "Fazla getiri farkı (filtreli − filtresiz)",
                          "En büyük düşüş"]), "",
          "H4 faydalı mı (doğrulama ve son sınavda üç kuralın en az ikisinde hem getiri hem düşüş daha iyi): "
          + ({True: "**EVET**", False: "**HAYIR**", None: "son sınav bekliyor"}[h4["faydali"]]
             + f" (doğrulamada {h4['iyi_sayisi'].get('dogrulama', 0)}/3)"), ""]
    L += ["## Kıyas: momentum ilk-5'i tutmak ve XU100", ""]
    rows = []
    for ev, b in o["baz"].items():
        for dn in dns:
            r = b[dn]
            rows.append(["tarihsel likit-30" if ev == "ana" else "bugünkü 31 (eski, iyimser)", DONEM_AD[dn],
                         _f(r["ilk5_yillik"], nd=1, isaret=True), _f(r["xu100_yillik"], nd=1, isaret=True),
                         _f(r["ilk5_aylik_fazla"], nd=2, isaret=True)])
    L += [md_tablo(rows, ["Evren", "Dönem", "İlk-5 yıllık (maliyet sonrası)", "XU100 yıllık", "Aylık fark"]), "",
          "Not: hayatta kalma yanlılığı tarihsel evrenle azaldı ama sıfırlanmadı (borsadan çıkmış hisseler veride yok): "
          "sonuçlar iyimser olabilir. Ters çıkan bulgular kurala çevrilmez."]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    if "--rapor" in sys.argv:          # yalnız raporu kayıtlı sonuçtan yeniden yaz (ölçüm tekrarlanmaz)
        rapor_yaz(json.loads(SONUC.read_text(encoding="utf-8")))
    else:
        calistir(son=son_sinav_acik_mi() and "--son" in sys.argv)
