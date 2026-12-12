"""Aşama 7d: haftalık yapıya göre zarar kes, mevcut zarar kese karşı → RAPOR_10_STOP.md ve sonuclar/stop.json

Kullanım: python -m olcum.stop_testi

Neden: PLAN.md Aşama 3 "stop haftalık yapıya göre belirlenir" diyordu; uygulanmadı. Paneldeki işlem planı (plan.py)
zarar kesi destek − 1 günlük ATR koyuyor; günlük gürültüde erken stop olup sonra yükselme şikâyeti yaygındır.

Yöntem (ölçmeden ÖNCE yazıldı, 12.12.2026):
  Aynı plan.py sinyalleri ve aynı girişler (alım bölgesi limit emri, 10 gün geçerli), aynı hedef (hedef 1), en çok 40 gün;
  yalnızca zarar kes değişir:
    A (mevcut)  : S1 − 1 ATR
    B (haftalık): girişin altındaki en yakın TEYİTLİ haftalık dip − 0,5 ATR. Haftalık dip: haftalık düşük, iki önceki
                  ve iki sonraki haftanın düşüğünden küçük; ancak iki hafta sonra (o hafta kapanınca) bilinir. Sinyal
                  gününün haftası kullanılmaz (tamamlanmamış). Son 52 haftada uygun dip yoksa A kullanılır (sayısı yazılır).
    C (bilgi)   : bir önceki tamamlanmış haftanın düşüğü − 0,25 ATR (girişin altındaysa; değilse A).
  Ölçüler: işlem başı maliyet sonrası getiri; R = getiri / başlangıç riski (giriş − stop)/giriş, yani sabit risk ile
  pozisyon alan birinin kazancı (paneldeki pozisyon hesabı riske göre adet verir); stop oranı; endekse göre fazla getiri.
  Eşleştirilmiş fark (aynı sinyalde B − A), haftaya göre kümelenmiş bootstrap %90 aralık.
  Benimseme şartı: geliştirme (2018–2023) ve doğrulama (2024 – 10.12.2025) dönemlerinin ikisinde de B'nin ortalama R'si
  VE ortalama getirisi A'dan yüksek (eşleştirilmiş fark > 0). Geçerse plan.py zarar kesi B'ye geçer; geçmezse A kalır ve
  panelde haftalık dip yalnızca bilgi olarak yazılır. C yalnızca bilgi; seçilmez.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import plan as P
from olcum.altyapi import endeks_donemi_getirisi, md_tablo, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import EVREN, donem, endeks_of
from olcum.siralama_testi import ozellik_oku
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_10_STOP.md"
SONUC = KOK / "sonuclar" / "stop.json"
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
HAFTA_N = 2
HAFTA_BAKIS = 52
B_ATR = 0.5
C_ATR = 0.25


def haftalik_dip_serisi(x):
    """Her gün için: o günün haftasından önce TEYİT edilmiş haftalık diplerin listesi yerine, hızlı erişim için
    (teyit_haftasi_sonu, dip_fiyati, dip_haftasi) tablosu ve önceki tamamlanmış haftanın düşüğü."""
    idx = pd.DatetimeIndex(x.index)
    hafta = idx.to_period("W-FRI")
    g = pd.DataFrame({"L": x["Low"].to_numpy(float)}, index=hafta).groupby(level=0)["L"].min()
    L = g.to_numpy()
    dipler = []
    for w in range(HAFTA_N, len(L) - HAFTA_N):
        if L[w] < L[w - HAFTA_N:w].min() and L[w] < L[w + 1:w + 1 + HAFTA_N].min():
            dipler.append((g.index[w + HAFTA_N], L[w], g.index[w]))   # w+2. hafta kapanınca bilinir
    onceki_dusuk = pd.Series(g.shift(1).reindex(hafta).to_numpy(), index=x.index)
    return dipler, hafta, onceki_dusuk


def haftalik_stop(dipler, hafta_t, giris, atr):
    """hafta_t (sinyal gününün haftası) öncesinde teyit edilmiş, girişin altındaki en yakın (en yüksek) dip."""
    aday = [p for teyit, p, w in dipler if teyit < hafta_t and (hafta_t - w).n <= HAFTA_BAKIS and p < giris - 0.1 * atr]
    return (max(aday) - B_ATR * atr) if aday else None


def sembol_islemleri(s):
    x = ozellik_oku(s)
    A = x["ATR"].to_numpy(float)
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    S1, R1 = x["S1"].to_numpy(float), x["R1"].to_numpy(float)
    dipler, hafta, onc_dusuk = haftalik_dip_serisi(x)
    od = onc_dusuk.to_numpy(float)
    sup = supheli_gunler(x, s)
    ec = yukle(endeks_of(s))["Close"]
    n, t, out = len(x), 250, []
    while t < n - 1:
        k = P._kural(c[t], A[t], S1[t], R1[t])
        if not k or k[1] <= 0:
            t += 1
            continue
        giris, stopA, hedef = k
        girdi = None
        for j in range(t + 1, min(n, t + 1 + P.GECERLILIK)):
            if l[j] <= giris:
                girdi = (j, min(o[j], giris))
                break
        if girdi is None:
            t += P.GECERLILIK
            continue
        j, gf = girdi
        sB = haftalik_stop(dipler, hafta[t], giris, A[t])
        yedekB = sB is None or sB <= 0
        stopB = stopA if yedekB else sB
        stopC = od[t] - C_ATR * A[t] if np.isfinite(od[t]) and od[t] - C_ATR * A[t] < giris - 0.1 * A[t] else stopA
        satir = {"sembol": s, "sinyal": x.index[t], "giris_t": x.index[j], "yedekB": yedekB}
        bitmedi = False
        cikisA = None
        for ad, st in (("A", stopA), ("B", stopB), ("C", stopC)):
            cj, cf, sonuc = P._simule(o, h, l, c, j, gf, st, hedef)
            if sonuc == "sure" and cj >= n - 1 and cj - j < P.MAKS_TUTMA:
                bitmedi = True
                break
            net = (cf * (1 - P.MALIYET)) / (gf * (1 + P.MALIYET)) - 1
            risk = (giris - st) / giris          # planlanan risk: pozisyon adedi buna göre hesaplanır (giriş boşlukla
            #                                      stopun altında açılırsa gerçek kayıp 1 R'yi aşar; bu doğru sayılır)
            e = float(endeks_donemi_getirisi(ec, [x.index[j]], [x.index[cj]])[0])
            satir.update({f"r_{ad}": net, f"R_{ad}": net / risk, f"risk_{ad}": risk, f"sonuc_{ad}": sonuc,
                          f"sure_{ad}": cj - j + 1, f"fazla_{ad}": net - e})
            if sup[j:cj + 1].any():
                satir[f"r_{ad}"] = np.nan
            if ad == "A":
                cikisA = cj
        if bitmedi:
            break
        out.append(satir)
        t = cikisA + 1           # sinyal takvimi mevcut kurala göre (A) ilerler: eşleştirme için aynı sinyaller
    return pd.DataFrame(out)


def ozet(df):
    o = {}
    for dn in DON:
        g = df[df.donem == dn].dropna(subset=["r_A", "r_B", "r_C"])
        if g.empty:
            continue
        z = {"n": len(g), "yedekB": float(g.yedekB.mean())}
        for ad in "ABC":
            z[ad] = {"ort": float(g[f"r_{ad}"].mean()), "R": float(g[f"R_{ad}"].mean()), "risk": float(g[f"risk_{ad}"].mean()),
                     "stop": float((g[f"sonuc_{ad}"] == "stop").mean()), "hedef": float((g[f"sonuc_{ad}"] == "hedef").mean()),
                     "sure": float(g[f"sure_{ad}"].mean()), "fazla": float(g[f"fazla_{ad}"].mean()),
                     "isabet": float((g[f"r_{ad}"] > 0).mean()), "kotu5": float(g[f"r_{ad}"].quantile(0.05))}
        for ad in "BC":
            for m in ("r", "R"):
                fark = (g[f"{m}_{ad}"] - g[f"{m}_A"]).to_numpy()
                bs = tarih_bootstrap(fark, pd.DatetimeIndex(g.sinyal))
                z[f"fark_{m}_{ad}"] = {"ort": float(fark.mean()), "alt": bs["alt"], "ust": bs["ust"]}
        o[dn] = z
    return o


def gecti_mi(o):
    return bool(all(dn in o and o[dn]["fark_R_B"]["ort"] > 0 and o[dn]["fark_r_B"]["ort"] > 0 for dn in ("gelistirme", "dogrulama")))


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _s(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else f"{x:+.{nd}f}".replace(".", ",")


def rapor_yaz(o, gecti):
    L = ["# Rapor 10: Haftalık yapıya göre zarar kes", "",
         f"Üretim: {datetime.now():%Y-%m-%d %H:%M} · `python -m olcum.stop_testi` · 41 hisse, plan.py sinyalleri.", "",
         "Aynı sinyal, aynı giriş, aynı hedef; yalnızca zarar kes değişir. A: destek − 1 ATR (mevcut). B: girişin altındaki en "
         "yakın teyitli haftalık dip − 0,5 ATR. C (bilgi): önceki haftanın düşüğü − 0,25 ATR. R = getiri / başlangıç riski "
         "(sabit riskle pozisyon alan birinin kazancı).", "",
         "**Benimseme şartı (önceden yazıldı):** geliştirme ve doğrulamada B'nin ortalama R'si ve ortalama getirisi A'dan yüksek.", "",
         f"## Sonuç: **{'GEÇTİ: plan zarar kesi haftalık dibe geçer' if gecti else 'GEÇMEDİ: mevcut zarar kes kalır'}**", ""]
    sat = []
    for dn, z in o.items():
        for ad, ac in (("A", "A · destek − 1 ATR"), ("B", "B · haftalık dip"), ("C", "C · önceki hafta düşüğü")):
            q = z[ad]
            sat.append([DON_AD[dn], ac, z["n"], _y(q["ort"]), _s(q["R"]), _y(q["risk"], 1).replace("+", ""), f"%{q['stop'] * 100:.0f}",
                        f"%{q['hedef'] * 100:.0f}", f"{q['sure']:.0f}", _y(q["fazla"]), _y(q["kotu5"], 1)])
    L.append(md_tablo(sat, ["Dönem", "Zarar kes", "İşlem", "Ort. getiri", "Ort. R", "Ort. risk", "Stop olan", "Hedefe ulaşan",
                            "Gün", "Endekse göre", "En kötü %5"]))
    L += ["", "## Eşleştirilmiş fark (aynı sinyalde, %90 aralık)", ""]
    L.append(md_tablo([[DON_AD[dn], f"{_y(z['fark_r_B']['ort'])} ({_y(z['fark_r_B']['alt'])} … {_y(z['fark_r_B']['ust'])})",
                        f"{_s(z['fark_R_B']['ort'])} ({_s(z['fark_R_B']['alt'])} … {_s(z['fark_R_B']['ust'])})",
                        f"{_y(z['fark_r_C']['ort'])}", f"{_s(z['fark_R_C']['ort'])}", f"%{z['yedekB'] * 100:.0f}"] for dn, z in o.items()],
                      ["Dönem", "B − A getiri", "B − A R", "C − A getiri", "C − A R", "B için haftalık dip bulunamayan (A kullanıldı)"]))
    L += ["", "Not: daha geniş zarar kes, aynı sermaye riskiyle daha az adet demektir; bu yüzden asıl ölçü R'dir.", "",
          "Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    parca = []
    for s in EVREN:
        d = sembol_islemleri(s)
        if len(d):
            parca.append(d)
    df = pd.concat(parca, ignore_index=True)
    df["donem"] = [donem(t) for t in df.sinyal]
    o = ozet(df)
    gecti = gecti_mi(o)
    SONUC.parent.mkdir(parents=True, exist_ok=True)
    SONUC.write_text(json.dumps({"tarih": datetime.now().strftime("%d.%m.%Y"), "gecti": gecti, "ozet": o},
                                ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    rapor_yaz(o, gecti)
    for dn, z in o.items():
        print(dn, "n", z["n"], {ad: (_y(z[ad]["ort"]), _s(z[ad]["R"]), f"stop%{z[ad]['stop'] * 100:.0f}") for ad in "ABC"},
              "B−A R", _s(z["fark_R_B"]["ort"]), "B−A r", _y(z["fark_r_B"]["ort"]))
    print("GEÇTİ" if gecti else "GEÇMEDİ", "· Rapor:", RAPOR)


if __name__ == "__main__":
    main()
