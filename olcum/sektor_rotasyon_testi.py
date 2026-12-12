"""PLAN.md Aşama 7 madde 23: ABD sektör ETF rotasyonu → RAPOR_23_SEKTOR_ROTASYON.md

Kullanım: python -m olcum.sektor_rotasyon_testi            (eksik veriyi indirir, ölçer, sektor_rotasyon.json yazar)
          python -m olcum.sektor_rotasyon_testi --son      (yalnızca bugünkü listeyi günceller)

Şartlar ölçümden ÖNCE yazıldı (PLAN.md madde 23, commit a9e2f05): 9 SPDR sektör ETF'i (+ XLRE, XLC en az 1 yıllık
verileri olunca), sıralamadaki beş işaret değişmeden, her ay en güçlü 3, eşit ağırlık, maliyet gidiş-dönüş %0,30.
Geçer ancak üç dönemde de aylık fazla getiri ^GSPC'ye ve ETF eşit ağırlığına göre > 0, doğrulamada yıllık > ^GSPC.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum import abd_siralama_testi as A
from olcum.altyapi import md_tablo, portfoy_ozet, tarih_bootstrap
from olcum.evren import ENDEKS, OLCUM_BAS, donem
from olcum.siralama_testi import endeks_aylik
from olcum.usta_portfoy_testi import DON, DON_AD, Fiyat, aylik_portfoy, pozisyon_getirisi
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_23_SEKTOR_ROTASYON.md"
SONUC = KOK / "sonuclar" / "sektor_rotasyon.json"
ETF = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE", "XLC"]
ETF_AD = {"XLB": "Temel malzeme", "XLE": "Enerji", "XLF": "Finans", "XLI": "Sanayi", "XLK": "Teknoloji",
          "XLP": "Temel tüketim", "XLU": "Kamu hizmetleri", "XLV": "Sağlık", "XLY": "İhtiyari tüketim",
          "XLRE": "Gayrimenkul", "XLC": "İletişim"}
ILK = 3


def main():
    endeks = yukle(ENDEKS["ABD"])
    A.SP100, eski_liste = ETF, A.SP100        # indirme ve özellik okuma ABD testindeki gibi, evren ETF'ler
    try:
        if "--son" not in sys.argv:
            A.indir_hepsi()
        oz = A.ozellikler(endeks)
    finally:
        A.SP100 = eski_liste
    son = A.son_liste(oz)
    if "--son" in sys.argv:
        k = json.loads(SONUC.read_text(encoding="utf-8")) if SONUC.exists() else {}
        k["son"] = son
        SONUC.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    takvim = pd.DatetimeIndex(endeks.index.normalize())
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    listeler = [list(S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"]).index) for a in ay]
    F = Fiyat()
    top = aylik_portfoy(ay, [x[:ILK] for x in listeler], F, n=ILK)
    r = pd.Series(pozisyon_getirisi(ay, listeler, F))
    ew = r.groupby(level=0).mean().sort_index()
    e = endeks.copy()
    e.index = e.index.normalize()
    idx = endeks_aylik(ay, e["Open"]).dropna()
    o = {}
    for dn in DON:
        m = [a for a in top.index if donem(a) == dn and a in idx.index and a in ew.index]
        if len(m) < 3:
            continue
        t, x, w = top[m], idx[m], ew[m]
        fx, fe = t - x, t - w
        o[dn] = {"ay": len(m), "top": portfoy_ozet(t), "idx": portfoy_ozet(x), "ew": portfoy_ozet(w),
                 "fazla_idx": float(fx.mean()), "fazla_ew": float(fe.mean()),
                 "bs_idx": tarih_bootstrap(fx.values, fx.index, kume="M"), "bs_ew": tarih_bootstrap(fe.values, fe.index, kume="M")}
    gecti = A.gecer_mi(o)
    kayit = {"uretim": f"{datetime.now():%Y-%m-%d %H:%M}", "gecti": gecti, "ilk_n": ILK, "etf_ad": ETF_AD,
             "dogrulama": {"fazla_xu": o["dogrulama"]["fazla_idx"], "fazla_ew": o["dogrulama"]["fazla_ew"]} if "dogrulama" in o else None,
             "donem": o, "son": son}
    SONUC.write_text(json.dumps(kayit, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    y = A._y
    satir = [[DON_AD[dn], z["ay"], y(z["top"]["yillik"], 1), y(z["idx"]["yillik"], 1), y(z["ew"]["yillik"], 1),
              f"{y(z['fazla_idx'])} ({y(z['bs_idx']['alt'])} … {y(z['bs_idx']['ust'])})",
              f"{y(z['fazla_ew'])} ({y(z['bs_ew']['alt'])} … {y(z['bs_ew']['ust'])})",
              y(z["top"]["en_buyuk_dusus"], 1), y(z["idx"]["en_buyuk_dusus"], 1)] for dn, z in o.items()]
    L = ["# RAPOR_23: ABD sektör ETF rotasyonu", "",
         f"Üretim: {datetime.now():%d.%m.%Y %H:%M}. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 23, commit a9e2f05).", "",
         f"Evren: {len(oz)} SPDR sektör ETF'i ({', '.join(sorted(oz))}). Kural: sıralamadaki beş işaret, her ay en güçlü {ILK}, eşit "
         "ağırlık, bir ay; maliyet gidiş-dönüş %0,30. Sektör ETF'leri baştan belli olduğu için hayatta kalma yanlılığı yoktur.", "",
         "**Geçme şartı:** üç dönemde de aylık fazla getiri hem ^GSPC'ye hem ETF eşit ağırlığına göre > 0, doğrulamada yıllık "
         "getiri ^GSPC'den yüksek.", "", f"## Sonuç: {'GEÇTİ' if gecti else 'GEÇMEDİ'}", "",
         md_tablo(satir, ["Dönem", "Ay", f"İlk {ILK} yıllık", "^GSPC yıllık", "ETF eşit ağırlık yıllık", "Aylık fazla, ^GSPC'ye (%90)",
                          "Aylık fazla, eşit ağırlığa (%90)", f"İlk {ILK} en büyük düşüş", "^GSPC en büyük düşüş"]), "",
         f"Bugünkü ilk {ILK} ({son['tarih']}): " + ", ".join(f"{x['sembol']} ({ETF_AD.get(x['sembol'], '')})" for x in son["liste"][:ILK]), "",
         "Yatırım tavsiyesi değildir.", ""]
    RAPOR.write_text("\n".join(L), encoding="utf-8")
    for dn, z in o.items():
        print(dn, z["ay"], "fazla idx", round(z["fazla_idx"] * 100, 2), "ew", round(z["fazla_ew"] * 100, 2),
              "yıllık", round(z["top"]["yillik"] * 100, 1), "vs", round(z["idx"]["yillik"] * 100, 1))
    print("Geçti:", gecti, [x["sembol"] for x in son["liste"][:ILK]])


if __name__ == "__main__":
    main()
