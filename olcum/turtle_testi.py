"""Turtle tipi trend sistemi, kendi çıkış kuralıyla → RAPOR_18_TURTLE.md ve sonuclar/turtle.json

Kullanım: python -m olcum.turtle_testi            (bütün evren)
          python -m olcum.turtle_testi --hizli    (5 hisse, dosya yazmaz)

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 18, 12.12.2026; ayrı commit de7f5d5):
  Giriş: t kapanışı önceki 55 günün en yüksek High'ının üstünde → t+1 açılış. İlk stop giriş − 2N (N = t'ye kadar 20 günlük
  ortalama gerçek aralık). Gün içi Low stop'a değerse stop'tan (açılış altındaysa açılıştan) çık. Çıkış: kapanış önceki 20
  günün en düşük Low'unun altında → ertesi açılış. Maliyet %0,30; şüpheli günlü işlem atılır; açık kalan son kapanıştan.
  Kontrol: aynı stop/çıkış, kırılım şartı yok (pozisyon yokken ertesi gün yeniden giriş).
  Geçer ancak üç dönemde de n ≥ 30/10/10, işlem başı endekse göre fazla > 0 ve kontrolden yüksek.
"""
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.altyapi import endeks_donemi_getirisi, md_tablo, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, EVREN, GIDIS_DONUS, donem, endeks_of
from olcum.veri_indir import ONBELLEK, yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_18_TURTLE.md"
JSON = KOK / "sonuclar" / "turtle.json"
GIRIS_N, CIKIS_N, ATR_N, STOP_N = 55, 20, 20, 2.0
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
MIN_N = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}


def seviyeler(x):
    """t gününde bilinen seviyeler: 55 gün kırılım eşiği, 20 gün çıkış eşiği, N (yalnızca t'ye kadarki veri)."""
    h, l, c = x["High"], x["Low"], x["Close"]
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    return pd.DataFrame({"ust55": h.shift(1).rolling(GIRIS_N).max(), "alt20": l.shift(1).rolling(CIKIS_N).min(),
                         "N": tr.rolling(ATR_N).mean()}, index=x.index)


def islemler(x, kirilim=True):
    """İşlem listesi: (sinyal i, giriş i, çıkış kararı i, çıkış fiyatı, giriş fiyatı, açık mı, neden)."""
    sv = seviyeler(x)
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    ust, alt, n = (sv[k].to_numpy(float) for k in ("ust55", "alt20", "N"))
    T = len(c)
    out, t = [], 0
    while t < T - 1:
        hazir = np.isfinite(ust[t]) and np.isfinite(alt[t]) and np.isfinite(n[t])
        if not hazir or (kirilim and not c[t] > ust[t]):
            t += 1
            continue
        g = t + 1
        giris = o[g]
        stop = giris - STOP_N * n[t]
        cik_i, fiyat, acik, neden = None, None, False, ""
        j = g
        while j < T:
            if j > g and o[j] <= stop:
                cik_i, fiyat, neden = j, o[j], "stop"
                break
            if l[j] <= stop:
                cik_i, fiyat, neden = j, stop, "stop"
                break
            if np.isfinite(alt[j]) and c[j] < alt[j]:
                if j + 1 < T:
                    cik_i, fiyat, neden = j, o[j + 1], "20 gün dibi"
                else:
                    cik_i, fiyat, acik, neden = j, c[j], True, "veri sonu"
                break
            j += 1
        if cik_i is None:
            cik_i, fiyat, acik, neden = T - 1, c[T - 1], True, "veri sonu"
        out.append((t, g, cik_i, fiyat, giris, acik, neden))
        t = cik_i + (1 if neden == "20 gün dibi" and cik_i + 1 < T else 0)
        t = max(t, g)
    return out


def sembol_tablosu(s, kirilim=True):
    x = yukle(s)
    if x is None or len(x) < 300:
        return None
    x = x[x["Close"].notna()]
    sup = supheli_gunler(x, s)
    ec = yukle(endeks_of(s))["Close"]
    idx = x.index
    sat = []
    for t, g, ci, fiyat, giris, acik, neden in islemler(x, kirilim):
        if sup[t:ci + 2].any():
            continue
        dn = donem(idx[g])
        if dn not in DON:
            continue
        sat.append({"sembol": s, "sinyal": idx[t], "giris": idx[g], "cikis": idx[ci], "donem": dn,
                    "r": fiyat / giris - 1 - GIDIS_DONUS, "gun": int(ci - g + 1), "acik": acik, "neden": neden})
    if not sat:
        return None
    df = pd.DataFrame(sat)
    df["e"] = endeks_donemi_getirisi(ec, df["sinyal"], df["cikis"])
    df["fazla"] = df["r"] - df["e"]
    return df


def ozet(df):
    out = {}
    for dn in DON:
        g = df[df.donem == dn]
        if g.empty:
            out[dn] = {"n": 0}
            continue
        bs = tarih_bootstrap(g["fazla"].values, pd.DatetimeIndex(g["giris"])) if len(g) >= 5 else {}
        kaz, kay = g.r[g.r > 0], g.r[g.r <= 0]
        out[dn] = {"n": int(len(g)), "ort": float(g.r.mean()), "fazla": float(g.fazla.mean()),
                   "fazla_alt": bs.get("alt"), "fazla_ust": bs.get("ust"), "isabet": float((g.r > 0).mean()),
                   "ort_kazanc": float(kaz.mean()) if len(kaz) else None, "ort_kayip": float(kay.mean()) if len(kay) else None,
                   "gun": float(g.gun.mean()), "acik": int(g.acik.sum()), "stop_orani": float((g.neden == "stop").mean()),
                   "en_iyi": float(g.r.max()), "en_kotu": float(g.r.min())}
    return out


def gecer_mi(sis, kon):
    return bool(all(sis[dn]["n"] >= MIN_N[dn] and sis[dn]["fazla"] > 0 and kon[dn].get("fazla") is not None
                    and sis[dn]["fazla"] > kon[dn]["fazla"] for dn in DON))


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def rapor_yaz(ist):
    L = ["# RAPOR_18: Turtle tipi trend sistemi (55 gün kırılım, 2N stop, 20 gün dibinde çıkış)", "",
         f"Üretim: {ist['_tarih']} · {ist['_evren']}. Şartlar ölçümden önce yazıldı (PLAN.md Aşama 7 madde 18, commit "
         "de7f5d5). Kaynak: ARASTIRMA_USTALAR.md. Maliyet gidiş-dönüş %0,30; 'fazla' = işlem getirisi − aynı sürede endeks.", ""]
    for ad, k in (("Sistem (55 gün kırılımıyla giriş)", "sistem"), ("Kontrol (kırılım şartı yok, aynı stop ve çıkış)", "kontrol")):
        o = ist[k]
        L += [f"## {ad}", ""]
        L.append(md_tablo([[DON_AD[dn], o[dn]["n"], _y(o[dn].get("ort")), _y(o[dn].get("fazla")),
                            f"{_y(o[dn].get('fazla_alt'))} … {_y(o[dn].get('fazla_ust'))}",
                            f"%{o[dn].get('isabet', 0) * 100:.0f}", _y(o[dn].get("ort_kazanc"), 1), _y(o[dn].get("ort_kayip"), 1),
                            f"{o[dn].get('gun', 0):.0f}", f"%{o[dn].get('stop_orani', 0) * 100:.0f}", o[dn].get("acik", 0)]
                           for dn in DON if o[dn]["n"]],
                          ["Dönem", "İşlem", "İşlem başı", "Endekse göre", "%90 aralık", "Kârlı", "Ort. kazanç", "Ort. kayıp",
                           "Ort. gün", "Stopla çıkan", "Açık"]))
        L.append("")
    L += ["## Sonuç", "", f"**{'GEÇTİ' if ist['gecti'] else 'GEÇMEDİ'}** (üç dönemde de endekse göre > 0 ve kontrolden "
          "yüksek olmalıydı).", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı; trend sistemleri bundan en çok "
          "yararlanan yöntemlerdir). Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    hizli = "--hizli" in sys.argv
    semboller = list(EVREN)[:3] + list(EVREN)[-2:] if hizli else list(EVREN)
    sis, kon = [], []
    for i, s in enumerate(semboller, 1):
        print(f"{i}/{len(semboller)} {s}", flush=True)
        for liste, k in ((sis, True), (kon, False)):
            d = sembol_tablosu(s, k)
            if d is not None:
                liste.append(d)
    S, K = pd.concat(sis), pd.concat(kon)
    ist = {"_tarih": datetime.now().strftime("%d.%m.%Y"), "_evren": f"{len(BIST)} BIST ve {len(EVREN) - len(BIST)} ABD hissesi",
           "sistem": ozet(S), "kontrol": ozet(K)}
    ist["gecti"] = gecer_mi(ist["sistem"], ist["kontrol"])
    for k in ("sistem", "kontrol"):
        print(k, {dn: (ist[k][dn]["n"], round(ist[k][dn]["fazla"] * 100, 2), round(ist[k][dn]["isabet"] * 100))
                  for dn in DON if ist[k][dn]["n"]})
    print("GEÇTİ" if ist["gecti"] else "GEÇMEDİ")
    if hizli:
        print("--hizli: dosya yazılmadı.")
        return
    JSON.parent.mkdir(parents=True, exist_ok=True)
    JSON.write_text(json.dumps(ist, ensure_ascii=False, indent=1), encoding="utf-8")
    S.to_parquet(ONBELLEK / "turtle_islemler.parquet")
    rapor_yaz(ist)
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
