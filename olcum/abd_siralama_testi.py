"""PLAN.md Aşama 7 madde 21: aynı sıralama kuralı ABD'de tutuyor mu? → RAPOR_21_ABD_SIRALAMA.md

Kullanım: python -m olcum.abd_siralama_testi            (eksik veriyi indirir, ölçer, siralama_abd.json yazar)
          python -m olcum.abd_siralama_testi --yenile   (veriyi yeniden indirir)
          python -m olcum.abd_siralama_testi --son      (yalnızca bugünkü listeyi günceller; akşam defteri için)

Şartlar ölçümden ÖNCE yazıldı (PLAN.md madde 21, commit 7edf7ad):
  Evren S&P 100'ün bugünkü üyeleri (aşağıdaki sabit liste; hayatta kalma yanlılığı büyüktür). Kural değişmez: beş işaret,
  eşit ağırlık, ilk 5, bir ay; RS126 ^GSPC'ye göre. Maliyet gidiş-dönüş %0,30 (RAPOR_17 aylık portföyüyle aynı).
  Geçer ancak üç dönemde de aylık ortalama fazla getiri hem ^GSPC'ye hem eşit ağırlıklı evrene göre > 0 ve doğrulamada
  yıllık getiri ^GSPC'den yüksek.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import siralama as S
from olcum.altyapi import md_tablo, portfoy_ozet, tarih_bootstrap, yuzde
from olcum.evren import BASLANGIC, ENDEKS, OLCUM_BAS, donem
from olcum.genis_evren import ozellik_hafif
from olcum.siralama_testi import endeks_aylik
from olcum.usta_portfoy_testi import DON, DON_AD, Fiyat, aylik_portfoy, pozisyon_getirisi
from olcum.veri_indir import ONBELLEK, _dosya, _temizle, yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_21_ABD_SIRALAMA.md"
SONUC = KOK / "sonuclar" / "siralama_abd.json"

# S&P 100'ün bugünkü (2026) üyeleri; GOOG/GOOGL'den yalnızca GOOGL.
SP100 = """AAPL ABBV ABT ACN ADBE AIG AMD AMGN AMT AMZN AVGO AXP BA BAC BK BKNG BLK BMY BRK-B C CAT CHTR CL CMCSA COF COP
COST CRM CSCO CVS CVX DE DHR DIS DUK EMR F FDX GD GE GILD GM GOOGL GS HD HON IBM INTC INTU ISRG JNJ JPM KO LIN LLY LMT
LOW MA MCD MDLZ MDT MET META MMM MO MRK MS MSFT NEE NFLX NKE NOW NVDA ORCL PEP PFE PG PLTR PM PYPL QCOM RTX SBUX SCHW SO
SPG T TGT TMO TMUS TSLA TXN UBER UNH UNP UPS USB V VZ WFC WMT XOM""".split()
MIN_GUN = 260


def indir_hepsi(yenile=False):
    import yfinance as yf
    eksik = [s for s in SP100 if yenile or not _dosya(s, "1d").exists()]
    for i in range(0, len(eksik), 50):
        parca = eksik[i:i + 50]
        print(f"İndiriliyor {i + 1}–{i + len(parca)} / {len(eksik)}", flush=True)
        ham = yf.download(parca, start=BASLANGIC, auto_adjust=True, group_by="ticker", threads=True, progress=False)
        for s in parca:
            try:
                df = _temizle(ham[s].copy()) if s in ham.columns.get_level_values(0) else None
            except Exception:
                df = None
            if df is not None and len(df) > 50:
                ONBELLEK.mkdir(parents=True, exist_ok=True)
                df.to_parquet(_dosya(s, "1d"))


def ozellikler(endeks):
    oz = {}
    for s in SP100:
        f = _dosya(s, "1d")
        if not f.exists():
            continue
        d = pd.read_parquet(f)
        d.index = pd.to_datetime(d.index).normalize()
        if len(d) >= MIN_GUN:
            oz[s] = ozellik_hafif(d, endeks)
    return oz


def son_liste(oz):
    son_gun = max(x.index[-1] for x in oz.values())
    p = S.puan_tablosu(S.gun_tablosu(oz, son_gun)).dropna(subset=["puan"])
    return {"tarih": f"{son_gun:%Y-%m-%d}", "liste": [{"sembol": s, "puan": round(float(r.puan), 1)} for s, r in p.iterrows()]}


def olc(oz, endeks):
    takvim = pd.DatetimeIndex(endeks.index.normalize())
    ay = S.ay_sonlari(takvim[takvim >= OLCUM_BAS])
    listeler = [list(S.puan_tablosu(S.gun_tablosu(oz, a)).dropna(subset=["puan"]).index) for a in ay]
    F = Fiyat()
    top = aylik_portfoy(ay, [x[:S.ILK_N] for x in listeler], F)
    r_hepsi = pozisyon_getirisi(ay, listeler, F)            # eşit ağırlıklı evren: o ay sıralanan bütün hisseler, maliyetsiz
    ew = pd.Series({a: np.mean(v) for a, v in pd.Series(r_hepsi).groupby(level=0).apply(list).items()}).sort_index()
    e = endeks.copy()
    e.index = e.index.normalize()
    idx = endeks_aylik(ay, e["Open"]).dropna()
    out = {}
    for dn in DON:
        m = [a for a in top.index if donem(a) == dn and a in idx.index and a in ew.index]
        if len(m) < 3:
            continue
        t, x, w = top[m], idx[m], ew[m]
        fx, fe = t - x, t - w
        out[dn] = {"ay": len(m), "top": portfoy_ozet(t), "idx": portfoy_ozet(x), "ew": portfoy_ozet(w),
                   "fazla_idx": float(fx.mean()), "fazla_ew": float(fe.mean()),
                   "bs_idx": tarih_bootstrap(fx.values, fx.index, kume="M"), "bs_ew": tarih_bootstrap(fe.values, fe.index, kume="M")}
    return out, listeler[-1][:10], len(oz)


def gecer_mi(o):
    if not all(dn in o for dn in DON):
        return False
    return bool(all(o[dn]["fazla_idx"] > 0 and o[dn]["fazla_ew"] > 0 for dn in DON)
                and o["dogrulama"]["top"]["yillik"] > o["dogrulama"]["idx"]["yillik"])


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(o, gecti, n):
    L = ["# RAPOR_21: Sıralama kuralı ABD'de (S&P 100)", "",
         f"Üretim: {datetime.now():%d.%m.%Y %H:%M}. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 21, commit 7edf7ad).", "",
         f"Evren: S&P 100'ün bugünkü üyelerinden verisi olan {n} hisse. Kural BIST'tekiyle aynı (beş işaret, ilk 5, aylık), "
         "endeks ^GSPC. Maliyet gidiş-dönüş %0,30, yalnızca değişen hisseye.", "",
         "**Geçme şartı:** üç dönemde de aylık fazla getiri hem ^GSPC'ye hem eşit ağırlıklı evrene göre > 0, doğrulamada yıllık "
         "getiri ^GSPC'den yüksek.", "", f"## Sonuç: {'GEÇTİ' if gecti else 'GEÇMEDİ'}", ""]
    satir = []
    for dn in DON:
        if dn not in o:
            continue
        z = o[dn]
        satir.append([DON_AD[dn], z["ay"], _y(z["top"]["yillik"], 1), _y(z["idx"]["yillik"], 1), _y(z["ew"]["yillik"], 1),
                      f"{_y(z['fazla_idx'])} ({_y(z['bs_idx']['alt'])} … {_y(z['bs_idx']['ust'])})",
                      f"{_y(z['fazla_ew'])} ({_y(z['bs_ew']['alt'])} … {_y(z['bs_ew']['ust'])})",
                      _y(z["top"]["en_buyuk_dusus"], 1), _y(z["idx"]["en_buyuk_dusus"], 1)])
    L += [md_tablo(satir, ["Dönem", "Ay", "İlk 5 yıllık", "^GSPC yıllık", "Eşit ağırlık yıllık", "Aylık fazla, ^GSPC'ye (%90)",
                           "Aylık fazla, eşit ağırlığa (%90)", "İlk 5 en büyük düşüş", "^GSPC en büyük düşüş"]), "",
          "## Okuma", "",
          "- Evren bugünün S&P 100'ü: geçmişte büyüyüp endekse girenler var, düşüp çıkanlar yok. Bu en çok momentum kuralını "
          "iyi gösterir; eşit ağırlık kıyası aynı yanlılığı taşıdığı için asıl ölçü o sütundur.",
          "- Yatırım tavsiyesi değildir.", ""]
    RAPOR.write_text("\n".join(L), encoding="utf-8")


def main():
    endeks = yukle(ENDEKS["ABD"])
    if "--son" not in sys.argv:
        indir_hepsi("--yenile" in sys.argv)
    oz = ozellikler(endeks)
    eski = {}
    if SONUC.exists():
        eski = json.loads(SONUC.read_text(encoding="utf-8"))
    if "--son" in sys.argv:
        eski["son"] = son_liste(oz)
        SONUC.write_text(json.dumps(eski, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    o, son10, n = olc(oz, endeks)
    gecti = gecer_mi(o)
    kayit = {"uretim": f"{datetime.now():%Y-%m-%d %H:%M}", "gecti": gecti, "ilk_n": S.ILK_N, "hisse_sayisi": n,
             "dogrulama": {"fazla_xu": o["dogrulama"]["fazla_idx"], "fazla_ew": o["dogrulama"]["fazla_ew"]} if "dogrulama" in o else None,
             "donem": o, "son": son_liste(oz)}
    SONUC.write_text(json.dumps(kayit, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(o, gecti, n)
    for dn, z in o.items():
        print(dn, z["ay"], "fazla idx", round(z["fazla_idx"] * 100, 2), "fazla ew", round(z["fazla_ew"] * 100, 2),
              "yıllık", round(z["top"]["yillik"] * 100, 1), "vs", round(z["idx"]["yillik"] * 100, 1))
    print("RAPOR_21 yazıldı. Geçti:", gecti, "· bugünkü ilk 5:", [x["sembol"] for x in kayit["son"]["liste"][:5]])


if __name__ == "__main__":
    main()
