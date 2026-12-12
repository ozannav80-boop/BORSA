"""Aşama 7b: trader analizinin görünüm etiketi (Olumlu … Olumsuz) gerçekten bir şey söylüyor mu? → RAPOR_8_GORUNUM.md

Kullanım: python -m olcum.gorunum_testi      (çok çekirdekli; birkaç dakika)

Yöntem (ölçmeden ÖNCE yazıldı, 12.12.2026):
  - 41 hissede, 2018'den bugüne her 5. işlem gününde trader.analiz() o güne kadarki veriyle çalıştırılır
    (istatistik dosyası verilmeden: olay kanıtları aynı veriden seçildiği için etikete karıştırılmaz).
  - Etiket grupları: OLUMLU = "Olumlu" + "Olumluya yakın", NÖTR, OLUMSUZ = "Olumsuz" + "Olumsuza yakın".
  - Ertesi gün açılışta alıp 10 gün tutmanın maliyet sonrası getirisi; kıyas: aynı dönemde örneklenen bütün günler (taban)
    ve aynı penceredeki endeks.
  Geçme şartı: geliştirme (2018–2023) ve doğrulama (2024 – 10.12.2025) dönemlerinin ikisinde de
    OLUMLU günler tabanı ve endeksi geçer, OLUMSUZ günler tabanın altında kalır, ve OLUMLU − OLUMSUZ farkı pozitiftir.
  Geçmezse panelde etiket "grafik görünümü (tarif)" olarak nötr renkte gösterilir; geçerse renkli kalır.
  Son 12 ay ayrıca gösterilir.
"""
import json
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import endeks_donemi_getirisi, ileri_getiri, md_tablo, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import EVREN, donem, endeks_of

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_8_GORUNUM.md"
SONUC = KOK / "sonuclar" / "gorunum.json"
ADIM = 5
UFUK = 10
GRUP = {"Olumlu": "OLUMLU", "Olumluya yakın": "OLUMLU", "Nötr": "NÖTR", "Olumsuza yakın": "OLUMSUZ", "Olumsuz": "OLUMSUZ"}
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}


def sembol_isi(s):
    warnings.filterwarnings("ignore")
    import trader as T
    from gostergeler import gostergeler
    from olcum.veri_indir import yukle
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    sup = supheli_gunler(x, s)
    r = ileri_getiri(x, UFUK, sup)
    ec = yukle(endeks_of(s))["Close"]
    N, idx = len(x), x.index
    satir = []
    bas = max(300, int(np.searchsorted(idx, pd.Timestamp("2018-01-01"))))
    for t in range(bas, N, ADIM):
        if not np.isfinite(r[t]) or t + UFUK >= N:
            continue
        try:
            a = T.analiz(x.iloc[max(0, t - 800):t + 1], None, ist={})
        except Exception:
            continue
        if not a:
            continue
        e = float(endeks_donemi_getirisi(ec, [idx[t]], [idx[t + UFUK]])[0])
        satir.append({"sembol": s, "tarih": idx[t], "etiket": a["gorunum"], "puan": a["puan"],
                      "tercih": (a["senaryo"] or {}).get("tercih"), "r": float(r[t]), "e": e})
    return pd.DataFrame(satir)


def ozet(df):
    out = {}
    for dn in DON:
        g = df[df.donem == dn]
        if g.empty:
            continue
        taban = float(g.r.mean())
        o = {"taban": taban, "n": len(g)}
        for gr in ("OLUMLU", "NÖTR", "OLUMSUZ"):
            h = g[g.grup == gr]
            fz = (h.r - h.e).dropna()
            bs = tarih_bootstrap(fz.values, fz.index) if len(fz) >= 5 else {}
            o[gr] = {"n": len(h), "ort": float(h.r.mean()) if len(h) else None, "fazla": float(fz.mean()) if len(fz) else None,
                     "fazla_alt": bs.get("alt"), "fazla_ust": bs.get("ust"),
                     "isabet": float((h.r > 0).mean()) if len(h) else None}
        o["fark"] = (o["OLUMLU"]["ort"] - o["OLUMSUZ"]["ort"]) if o["OLUMLU"]["ort"] is not None and o["OLUMSUZ"]["ort"] is not None else None
        # puan dilimleri
        o["dilim"] = {}
        for ad, (lo, hi) in {"≤ -5": (-99, -5), "-4…-2": (-4, -2), "-1…+1": (-1, 1), "+2…+4": (2, 4), "≥ +5": (5, 99)}.items():
            h = g[(g.puan >= lo) & (g.puan <= hi)]
            o["dilim"][ad] = {"n": len(h), "ort": float(h.r.mean()) if len(h) else None,
                              "fazla": float((h.r - h.e).mean()) if len(h) else None}
        o["tercih"] = {}
        for tc in ("yukarı", "bekle", "aşağı"):
            h = g[g.tercih == tc]
            o["tercih"][tc] = {"n": len(h), "ort": float(h.r.mean()) if len(h) else None,
                               "fazla": float((h.r - h.e).mean()) if len(h) else None}
        out[dn] = o
    return out


def tercih_gecti_mi(oz):
    """Senaryo 'tercih' satırı için aynı mantık: yukarı günleri tabanı ve endeksi geçer, aşağı günlerinden iyi."""
    def ok(dn):
        o = oz.get(dn)
        if not o:
            return False
        y, a = o["tercih"]["yukarı"], o["tercih"]["aşağı"]
        return bool(None not in (y["ort"], a["ort"], y["fazla"]) and y["ort"] > o["taban"] and y["fazla"] > 0 and y["ort"] > a["ort"])
    return ok("gelistirme") and ok("dogrulama")


def gecti_mi(oz):
    def ok(dn):
        o = oz.get(dn)
        if not o:
            return False
        p, n = o["OLUMLU"], o["OLUMSUZ"]
        return bool(None not in (p["ort"], n["ort"], p["fazla"]) and p["ort"] > o["taban"] and p["fazla"] > 0
                    and n["ort"] < o["taban"] and o["fark"] > 0)
    return ok("gelistirme") and ok("dogrulama")


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(oz, gecti, n, tgecti=False):
    L = ["# Rapor 8: Trader analizinin görünüm etiketi ölçüldü", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M} · `python -m olcum.gorunum_testi` · {n} örnek gün (41 hisse, her {ADIM}. işlem günü).", "",
         f"Kural: etiket t günü kapanışında o güne kadarki veriyle üretilir; t+1 açılışında alınıp {UFUK} gün tutulur, maliyet "
         "sonrası. Taban: aynı dönemde örneklenen bütün günler. Endekse göre: aynı penceredeki XU100 / S&P 500 düşülmüş.", "",
         "Geçme şartı (önceden yazıldı): geliştirme ve doğrulamada OLUMLU günler tabanı ve endeksi geçer, OLUMSUZ günler tabanın "
         "altında kalır, OLUMLU − OLUMSUZ farkı pozitiftir.", "",
         f"## Sonuç: **{'GEÇTİ' if gecti else 'GEÇMEDİ'}**", ""]
    sat = []
    for dn, o in oz.items():
        for gr in ("OLUMLU", "NÖTR", "OLUMSUZ"):
            z = o[gr]
            sat.append([DON_AD[dn], gr, z["n"], _y(z["ort"]), _y(o["taban"]), f"{_y(z['fazla'])} ({_y(z['fazla_alt'])} … {_y(z['fazla_ust'])})",
                        _y(z["isabet"], 0).replace("+", "")])
    L.append(md_tablo(sat, ["Dönem", "Etiket", "n", f"{UFUK} gün sonra", "Taban", "Endekse göre (%90 aralık)", "Kazandıran"]))
    L += ["", "## Puan dilimlerine göre (endekse göre fazla getiri)", ""]
    dil = list(next(iter(oz.values()))["dilim"])
    L.append(md_tablo([[DON_AD[dn]] + [f"{_y(o['dilim'][k]['fazla'])} (n={o['dilim'][k]['n']})" for k in dil] for dn, o in oz.items()],
                      ["Dönem"] + [f"Puan {k}" for k in dil]))
    L += ["", f"## Senaryo 'tercih' satırı: **{'GEÇTİ' if tgecti else 'GEÇMEDİ'}**", "",
          "Aynı şart: 'yukarı' tercihli günler tabanı ve endeksi geçmeli ve 'aşağı' tercihli günlerden iyi olmalı (geliştirme ve doğrulama).", ""]
    L.append(md_tablo([[DON_AD[dn]] + [f"{_y(o['tercih'][t]['ort'])} / {_y(o['tercih'][t]['fazla'])} (n={o['tercih'][t]['n']})"
                                       for t in ("yukarı", "bekle", "aşağı")] for dn, o in oz.items()],
                      ["Dönem", "Tercih yukarı (10 gün / endekse göre)", "Bekle", "Tercih aşağı"]))
    L += ["", ("Etiket test görmemiş dönemde de beklenen yönde ayrıştırdı; panelde renkli gösterilir." if gecti else
               "Etiket şartı sağlamadı: panelde 'Grafik görünümü (tarif)' olarak nötr renkte gösterilir; al/sat yönü ima etmez."),
          "", "Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 2)) as ex:
        parca = [p for p in ex.map(sembol_isi, EVREN) if p is not None and len(p)]
    df = pd.concat(parca, ignore_index=True)
    df["donem"] = [donem(t) for t in df.tarih]
    df["grup"] = df.etiket.map(GRUP)
    df = df[df.donem.isin(DON)].set_index("tarih", drop=False)
    oz = ozet(df)
    gecti, tgecti = gecti_mi(oz), tercih_gecti_mi(oz)
    SONUC.parent.mkdir(parents=True, exist_ok=True)
    SONUC.write_text(json.dumps({"tarih": datetime.now().strftime("%d.%m.%Y"), "gecti": gecti, "tercih_gecti": tgecti, "ozet": oz},
                                ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(oz, gecti, len(df), tgecti)
    print("Tercih:", "GEÇTİ" if tgecti else "GEÇMEDİ", {dn: {t: _y(o["tercih"][t]["fazla"]) for t in o["tercih"]} for dn, o in oz.items()})
    for dn, o in oz.items():
        print(dn, "taban", _y(o["taban"]), {gr: (o[gr]["n"], _y(o[gr]["ort"]), _y(o[gr]["fazla"])) for gr in ("OLUMLU", "NÖTR", "OLUMSUZ")})
    print("GEÇTİ" if gecti else "GEÇMEDİ", "· Rapor:", RAPOR)


if __name__ == "__main__":
    main()
