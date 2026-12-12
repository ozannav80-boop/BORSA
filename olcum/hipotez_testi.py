"""Kurumsal rapordaki iki hipotezin ölçümü → RAPOR_11_HIPOTEZ.md ve sonuclar/hipotez_istatistik.json

Kullanım: python -m olcum.hipotez_testi

Geçme şartları ölçümden ÖNCE yazıldı (PLAN.md Aşama 7 madde 11, 12.12.2026):

H1 · sıkışma sonrası güçlü kırılım (ana vade 10 gün)
  Olay: 5 gün önce Bollinger genişliğinin 120 günlük yüzdeliği ≤ 0,15; kapanış önceki 20 günün en yükseğinin üstünde;
  kapanış ≥ gün yükseği × 0,995; hacim ≥ 1,5 × önceki 20 gün ortalaması.
  Kontrol: aynı kırılım + hacim şartı, sıkışma ve gün yükseğinde kapanış şartı olmadan.
  Geçer: (a) geliştirme, doğrulama, son 12 ayın üçünde de olay sonrası getiri tabanı geçer ve endekse göre fazla > 0
  (n ≥ 30 / 10 / 10); (b) geliştirme ve doğrulamada ilk 5 günde kırılım seviyesinin altında kapanış oranı kontrolden düşük.

H2 · düşen endekste göreli güç (ana vade 20 gün)
  Olay: hisse 63g getirisi − endeks 63g getirisi ≥ 0,25 ve endeks kapanışı 200 günlük ortalamasının altında; durum bir
  önceki gün sağlanmıyordu (duruma giriş günü).
  Kıyas: endeks 200 günlük ortalamanın altındayken bütün hisse-günlerin endekse göre 20 günlük fazla getirisi.
  Geçer: üç dönemde de (n ≥ 30 / 10 / 10) olayın endekse göre fazla getirisi > 0 ve kıyastan büyük.
  Aynı giriş, endeks 200 günlük ortalamanın üstündeyken de raporlanır (yorum için, şart değil).

Olay t kapanışında bilinir, t+1 açılışta alınır, maliyet sonrası (gidiş-dönüş %0,30). motor.karar()'ı değiştirmez.
"""
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from gostergeler import gostergeler
from olcum.altyapi import endeks_donemi_getirisi, ileri_getiri, md_tablo, supheli_gunler, tarih_bootstrap, yuzde
from olcum.evren import BIST, EVREN, donem, endeks_of
from olcum.veri_indir import yukle

warnings.filterwarnings("ignore")
KOK = Path(__file__).resolve().parent
RAPOR = KOK / "RAPOR_11_HIPOTEZ.md"
IST = KOK / "sonuclar" / "hipotez_istatistik.json"
DON = ("gelistirme", "dogrulama", "son_sinav")
DON_AD = {"gelistirme": "Geliştirme (2018–2023)", "dogrulama": "Doğrulama (2024 – 10.12.2025)", "son_sinav": "Son 12 ay"}
N_MIN = {"gelistirme": 30, "dogrulama": 10, "son_sinav": 10}


def olay_serileri(x, ec):
    """x: gostergeler() çıktısı; ec: endeks kapanışı (kendi tarihleriyle). Hepsi t kapanışında bilinir."""
    c, h, v = x["Close"], x["High"], x["Volume"]
    bw = (x["BBu"] - x["BBl"]) / x["SMA20"]
    yz = bw.rolling(120).rank(pct=True)
    tepe20 = h.shift(1).rolling(20).max()
    hac = v >= 1.5 * v.shift(1).rolling(20).mean()
    kirilim = (c > tepe20) & hac
    h1 = kirilim & (yz.shift(5) <= 0.15) & (c >= h * 0.995)
    e = ec.dropna().sort_index()
    e_alt = (e < e.rolling(200).mean()).reindex(x.index, method="ffill").fillna(False).astype(bool)
    e63 = (e / e.shift(63) - 1).reindex(x.index, method="ffill")
    rs = (c / c.shift(63) - 1) - e63
    guc = (rs >= 0.25).fillna(False)
    giris = guc & ~guc.shift(1, fill_value=False)
    return pd.DataFrame({"h1": h1.fillna(False), "h1_kontrol": kirilim.fillna(False),
                         "h2": giris & e_alt, "h2_yukselen": giris & ~e_alt, "endeks_alt": e_alt,
                         "tepe20": tepe20}, index=x.index)


def sembol_tablosu(s):
    ham = yukle(s)
    if ham is None or len(ham) < 400:
        return None
    x = gostergeler(ham)
    ec = yukle(endeks_of(s))["Close"]
    ol = olay_serileri(x, ec)
    sup = supheli_gunler(x, s)
    idx, N = x.index, len(x)
    df = pd.DataFrame(index=idx)
    df["sembol"] = s
    df["donem"] = [donem(t) for t in idx]
    for u in (5, 10, 20):
        r = ileri_getiri(x, u, sup)
        e = np.full(N, np.nan)
        ok = np.arange(N) + u < N
        e[ok] = endeks_donemi_getirisi(ec, idx[ok], idx[np.arange(N)[ok] + u])
        df[f"r{u}"], df[f"e{u}"] = r, e
    for k in ("h1", "h1_kontrol", "h2", "h2_yukselen", "endeks_alt"):
        df[k] = ol[k].to_numpy(bool)
    # ilk 5 günde kırılım seviyesinin (önceki 20 günün tepesi) altında kapanış
    c, t20 = x["Close"].to_numpy(float), ol["tepe20"].to_numpy(float)
    geri = np.full(N, np.nan)
    for t in np.flatnonzero(df["h1_kontrol"].to_numpy()):
        if t + 5 < N:
            geri[t] = float((c[t + 1:t + 6] < t20[t]).any())
    df["geri"] = geri
    return df[df.donem.isin(DON)]


def _ozet(o, g, u):
    """o: olay satırları, g: dönemin bütün satırları, u: vade."""
    r, e = o[f"r{u}"], o[f"e{u}"]
    m = r.notna() & e.notna()
    fz = (r - e)[m]
    bs = tarih_bootstrap(fz.values, fz.index) if len(fz) >= 5 else {"alt": np.nan, "ust": np.nan}
    gm = g[f"r{u}"].notna() & g[f"e{u}"].notna()
    return {"n": int(m.sum()), "ort": float(r[m].mean()) if m.any() else None,
            "taban": float(g[f"r{u}"][gm].mean()), "fazla": float(fz.mean()) if m.any() else None,
            "fazla_taban": float((g[f"r{u}"] - g[f"e{u}"])[gm].mean()),
            "fazla_alt": bs["alt"], "fazla_ust": bs["ust"],
            "isabet": float((r[m] > 0).mean()) if m.any() else None,
            "sembol_sayisi": int(o[m]["sembol"].nunique())}


def olc(tum):
    ist = {"_evren": f"{len(BIST)} BIST ve {len(EVREN) - len(BIST)} ABD hissesi", "_tarih": datetime.now().strftime("%d.%m.%Y")}
    # H1
    h1 = {}
    for dn in DON:
        g = tum[tum.donem == dn]
        h1[dn] = {f"{u}": _ozet(g[g.h1], g, u) for u in (5, 10, 20)}
        h1[dn]["kontrol"] = {f"{u}": _ozet(g[g.h1_kontrol], g, u) for u in (5, 10, 20)}
        h1[dn]["geri"] = float(g[g.h1]["geri"].mean()) if g.h1.any() else None
        h1[dn]["geri_kontrol"] = float(g[g.h1_kontrol]["geri"].mean()) if g.h1_kontrol.any() else None
    a = all(h1[dn]["10"]["n"] >= N_MIN[dn] and h1[dn]["10"]["ort"] is not None
            and h1[dn]["10"]["ort"] > h1[dn]["10"]["taban"] and h1[dn]["10"]["fazla"] > 0 for dn in DON)
    b = all(h1[dn]["geri"] is not None and h1[dn]["geri"] < h1[dn]["geri_kontrol"] for dn in ("gelistirme", "dogrulama"))
    h1["sart_a"], h1["sart_b"], h1["gecti"] = bool(a), bool(b), bool(a and b)
    ist["h1"] = h1
    # H2
    h2 = {}
    for dn in DON:
        g = tum[tum.donem == dn]
        ga = g[g.endeks_alt]
        h2[dn] = {f"{u}": _ozet(g[g.h2], ga, u) for u in (10, 20)}
        h2[dn]["yukselen"] = {f"{u}": _ozet(g[g.h2_yukselen], g[~g.endeks_alt], u) for u in (10, 20)}
    h2["gecti"] = bool(all(h2[dn]["20"]["n"] >= N_MIN[dn] and h2[dn]["20"]["fazla"] is not None
                           and h2[dn]["20"]["fazla"] > 0 and h2[dn]["20"]["fazla"] > h2[dn]["20"]["fazla_taban"]
                           for dn in DON))
    ist["h2"] = h2
    return ist


def _y(x, nd=2):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, nd, isaret=True)


def _o(x):
    return "—" if x is None or not np.isfinite(x) else yuzde(x, 0)


def rapor_yaz(ist):
    h1, h2 = ist["h1"], ist["h2"]
    L = ["# Rapor 11: Kurumsal rapordaki iki hipotezin ölçümü", "",
         f"Üretim: {ist['_tarih']} · `python -m olcum.hipotez_testi` · evren: {ist['_evren']}, 2018 – bugün.", "",
         "Kural: olay t günü kapanışında bilinir, t+1 açılışında alınır, vade sonunda kapanıştan satılır; maliyet sonrası "
         "(gidiş-dönüş %0,30). **Taban**: aynı dönemde herhangi bir günde aynı şekilde alıp tutmak. **Endekse göre**: "
         "aynı penceredeki XU100 / S&P 500 getirisi düşülmüş hâli. Geçme şartları ölçümden önce PLAN.md Aşama 7 madde "
         "11'e yazıldı. Fikirler Aralık 2026 THYAO verisinden doğduğu için son 12 ay da şarttır.", ""]
    L += ["## H1 · Sıkışma sonrası güçlü kırılım (10 gün)", "",
          "Olay: 5 gün önce Bollinger genişliği 120 günün en dar %15'inde; bugün kapanış önceki 20 günün tepesinin üstünde, "
          "gün yükseğine yakın (≥ %99,5) ve hacim 20 günlük ortalamanın ≥ 1,5 katı. Kontrol: aynı hacimli 20 gün tepesi "
          "kırılımı, sıkışma ve gün yükseğinde kapanış şartı olmadan.", ""]
    sat = []
    for dn in DON:
        z, k = h1[dn]["10"], h1[dn]["kontrol"]["10"]
        sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']} hisse)", _y(z["ort"]), _y(z["taban"]), _y(z["fazla"]),
                    f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _o(z["isabet"]),
                    f"{k['n']} · {_y(k['ort'])} · {_y(k['fazla'])}", f"{_o(h1[dn]['geri'])} / {_o(h1[dn]['geri_kontrol'])}"])
    L.append(md_tablo(sat, ["Dönem", "n", "Olay sonrası", "Taban", "Endekse göre", "Endekse göre %90 aralık", "Kârda biten",
                            "Kontrol: n · getiri · endekse göre", "5 günde seviye altına dönüş (olay / kontrol)"]))
    L += ["", "Vadeye göre (olay sonrası getiri / endekse göre):", ""]
    L.append(md_tablo([[DON_AD[dn]] + [f"{_y(h1[dn][u]['ort'])} / {_y(h1[dn][u]['fazla'])}" for u in ("5", "10", "20")]
                       for dn in DON], ["Dönem", "5 gün", "10 gün", "20 gün"]))
    L += ["", f"Şart (a) getiri: **{'tuttu' if h1['sart_a'] else 'tutmadı'}** · şart (b) daha az geri dönüş: "
              f"**{'tuttu' if h1['sart_b'] else 'tutmadı'}** → H1 **{'GEÇTİ' if h1['gecti'] else 'GEÇMEDİ'}**.", ""]
    L += ["## H2 · Düşen endekste göreli güç (20 gün)", "",
          "Olay: hissenin 63 günlük getirisi endeksinkinden en az 25 puan fazla ve endeks 200 günlük ortalamasının altında; "
          "durumun ilk günü. Kıyas: endeks 200 günlük ortalamanın altındayken bütün hisse-günlerin endekse göre getirisi.", ""]
    sat = []
    for dn in DON:
        z, y = h2[dn]["20"], h2[dn]["yukselen"]["20"]
        sat.append([DON_AD[dn], f"{z['n']} ({z['sembol_sayisi']} hisse)", _y(z["ort"]), _y(z["fazla"]), _y(z["fazla_taban"]),
                    f"{_y(z['fazla_alt'])} … {_y(z['fazla_ust'])}", _o(z["isabet"]),
                    f"{y['n']} · {_y(y['fazla'])} (kıyas {_y(y['fazla_taban'])})"])
    L.append(md_tablo(sat, ["Dönem", "n", "Olay sonrası", "Endekse göre", "Kıyas (endeks düşükken)", "Endekse göre %90 aralık",
                            "Kârda biten", "Yükselen endekste aynı giriş: n · endekse göre"]))
    L += ["", f"H2 **{'GEÇTİ' if h2['gecti'] else 'GEÇMEDİ'}**.", "",
          "## Sonuç", "",
          "Geçen hipotez kurumsal raporda 'testte tuttu' etiketiyle gösterilir; geçmeyen 'ölçüldü, tutmadı' diye yazılır. "
          "Hiçbiri motor.karar()'ı değiştirmez.", "",
          "Not: evren bugün BIST30'da olan hisselerden oluşur (hayatta kalma yanlılığı). Aynı haftadaki olaylar birbirine "
          "bağlı olduğu için aralıklar haftaya göre kümelenmiş bootstrap ile hesaplandı. Yatırım tavsiyesi değildir."]
    RAPOR.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    parca = []
    for i, s in enumerate(EVREN, 1):
        df = sembol_tablosu(s)
        if df is not None:
            parca.append(df)
        print(f"{i}/{len(EVREN)} {s}", flush=True)
    ist = olc(pd.concat(parca))
    IST.parent.mkdir(parents=True, exist_ok=True)
    IST.write_text(json.dumps(ist, ensure_ascii=False, indent=1), encoding="utf-8")
    rapor_yaz(ist)
    print("H1 geçti:", ist["h1"]["gecti"], "· H2 geçti:", ist["h2"]["gecti"])
    print("Rapor:", RAPOR)


if __name__ == "__main__":
    main()
