"""Uzun vade (haftalar-aylar) analizi: Weinstein evresi, Minervini trend şablonu, 52 haftalık konum, göreli güç, haftalık seviyeler.

Kaynak: ARASTIRMA_USTALAR.md. Projede testi geçen tek şey göreli güç / momentum sıralamasıdır (RAPOR_22); trend şablonu ve evre
analizi ÖLÇÜLMEDİ, burada yalnız tanım (hissenin hangi evrede olduğu) olarak verilir, AL sinyali üretmez.
Yalnız x'in son gününe kadarki veriyle; tamamlanmamış hafta kullanılmaz. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from tepki_motoru import _f, _yuvarla

EVRE_AD = {1: "1. evre: taban (yatay, yön arıyor)", 2: "2. evre: yükseliş (en iyi evre, kurumlar alıcı)",
           3: "3. evre: tepe (yükseliş yoruldu, dağıtım)", 4: "4. evre: düşüş (uzak durulan evre)"}


def _aralik(b):
    return _f(b["ana"]) if b["alt"] == b["ust"] else f"{_f(b['alt'])}–{_f(b['ust'])}"


def haftalik(x):
    w = x.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    son = x.index[-1]
    if son.weekday() != 4 and len(w) and w.index[-1] > son:      # bu hafta bitmedi: tamamlanmış haftalarla çalış
        w = w.iloc[:-1]
    return w


def evre(w):
    """Weinstein: haftalık kapanış ile 30 haftalık ortalama ve eğimi."""
    c = w["Close"]
    s30 = c.rolling(30).mean()
    if len(w) < 40 or pd.isna(s30.iloc[-1]):
        return None, s30
    egim = (s30.iloc[-1] / s30.iloc[-5] - 1) * 100
    once = (s30.iloc[-1] / s30.iloc[-27] - 1) * 100 if len(s30.dropna()) >= 27 else 0.0   # son 6 ayın eğimi: nereden geldi
    ustte = c.iloc[-1] > s30.iloc[-1]
    if egim > 0.5:
        e = 2 if ustte else 3             # yükselen ortalama: üstündeyse yükseliş, altına indiyse yorgunluk
    elif egim < -0.5:
        e = 4 if not ustte else 1         # düşen ortalama: altındaysa düşüş, üstüne çıktıysa dip arayışı
    else:
        e = 3 if once > 5 else 1          # yatay ortalama: yükselişten geldiyse tepe, düşüşten geldiyse taban
    return {"evre": e, "ad": EVRE_AD[e], "s30": float(s30.iloc[-1]), "egim": float(egim)}, s30


def sablon(x):
    """Minervini trend şablonu, 8 madde."""
    c = x["Close"].astype(float)
    s50, s150, s200 = (c.rolling(n).mean() for n in (50, 150, 200))
    p = float(c.iloc[-1])
    hi, lo = float(x["High"].iloc[-252:].max()), float(x["Low"].iloc[-252:].min())
    m = [("Fiyat 150 ve 200 günlük ortalamanın üstünde", p > s150.iloc[-1] and p > s200.iloc[-1]),
         ("150 günlük ortalama 200 günlüğün üstünde", s150.iloc[-1] > s200.iloc[-1]),
         ("200 günlük ortalama en az 1 aydır yükseliyor", s200.iloc[-1] > s200.iloc[-22]),
         ("50 günlük ortalama 150 ve 200 günlüğün üstünde", s50.iloc[-1] > s150.iloc[-1] and s50.iloc[-1] > s200.iloc[-1]),
         ("Fiyat 50 günlük ortalamanın üstünde", p > s50.iloc[-1]),
         ("Fiyat 52 haftalık dibin en az %30 üstünde", p >= 1.3 * lo),
         ("Fiyat 52 haftalık zirveye en çok %25 uzak", p >= 0.75 * hi)]
    return [(ad, bool(ok)) for ad, ok in m], hi, lo


def uzun_vade(x, a=None, bist=True):
    """a: analiz_motoru.Analiz (göreli güç, haftalık yapı, uzun iptal için). Döner: sözlük + sade metin satırları."""
    c = float(x["Close"].iloc[-1])
    w = haftalik(x)
    ev, s30 = evre(w)
    sb, hi, lo = sablon(x)
    konum = (c - lo) / (hi - lo) * 100 if hi > lo else None
    gecen = sum(ok for _, ok in sb)
    # haftalık seviyeler: motorun dönüş seviyelerinden haftalık dönüşü olanlar
    hepsi = (a.seviyeler.get("hepsi") if a is not None else None) or []
    h_alt = sorted((b for b in hepsi if b.get("haftalik") and b["ust"] < c), key=lambda b: -b["ust"])[:2]
    h_ust = sorted((b for b in hepsi if b.get("haftalik") and b["alt"] > c), key=lambda b: b["alt"])[:2]
    guc = a.guc if a is not None else {}
    yh = a.yapi["haftalik"] if a is not None else {}
    iptal = a.karar.get("iptal_uzun") if a is not None else None
    s30v = ev["s30"] if ev else None

    senaryo = []
    if h_ust:
        zirve_mi = h_ust[0]["ust"] >= hi * 0.995
        senaryo.append(("yukari", f"Haftalık kapanış {_f(h_ust[0]['ust'])} üstünde olursa: "
                        + ("52 haftalık zirve aşılır, önünde direnç kalmaz (en güçlü durum)." if zirve_mi else
                           "uzun vade yükseliş güçlenir" + (f", sıradaki haftalık direnç {_f(h_ust[1]['alt'])}." if len(h_ust) > 1
                                                            else f", sonraki durak 52 haftalık zirve {_f(hi)}."))))
    if s30v:
        senaryo.append(("alim", f"Uzun vadeli alım yeri: 30 haftalık ortalama {_f(_yuvarla(s30v, bist))} civarına geri çekilme"
                        + (f" ya da haftalık destek {_aralik(h_alt[0])}" if h_alt else "")
                        + "; haftayı bu seviyenin üstünde kapatırsa."))
    if iptal:
        uzak = (c - iptal) / c > 0.15
        senaryo.append(("asagi", f"Haftalık kapanış {_f(iptal)} altında olursa: uzun vade yapı bozulur, elde tutma nedeni kalmaz."
                        + (f" Bu seviye %{_f((c - iptal) / c * 100, 0)} aşağıda, çok uzak: pratikte haftalık kapanış 30 haftalık "
                           f"ortalamanın ({_f(_yuvarla(s30v, bist))}) altına inerse pozisyon küçültülür." if uzak and s30v else "")))

    satir = []
    if ev:
        satir.append(f"{ev['ad']}. Fiyat 30 haftalık ortalamanın ({_f(ev['s30'])}) {'üstünde' if c > ev['s30'] else 'altında'}, "
                     f"ortalama son 4 haftada %{_f(ev['egim'], 1)} {'yükseldi' if ev['egim'] > 0 else 'düştü'}.")
    satir.append(f"Trend şablonu: 7 şarttan {gecen} tanesi tamam" + (" (güçlü trend)." if gecen >= 6 else
                 " (trend orta)." if gecen >= 4 else " (trend zayıf)."))
    if ev and ev["evre"] in (1, 3) and gecen >= 5:
        satir.append(f"Not: trend şablonu {gecen}/7 güçlü ama 30 haftalık ortalama yataylaştı; uzun vadeli yükseliş dinleniyor. "
                     + (f"Yeniden 2. evre için haftalık kapanış {_f(h_ust[0]['ust'])} üstünde olmalı." if h_ust else ""))
    if konum is not None:
        satir.append(f"52 haftalık aralıkta konum %{_f(konum, 0)}: dip {_f(lo)}, zirve {_f(hi)} (zirveye %{_f((hi - c) / c * 100, 1)} uzak).")
    if guc.get("puan") is not None:
        satir.append(f"Endekse göre güç {int(guc['puan'])}/100, BIST 50'de {guc.get('sira')}. sırada. Bu sıralama projede geçmiş testi "
                     "geçen tek göstergedir (RAPOR_22).")
    if yh.get("metin"):
        satir.append(yh["metin"])
    return {"evre": ev, "sablon": sb, "sablon_gecen": gecen, "konum52": konum, "zirve52": hi, "dip52": lo,
            "haftalik_destek": h_alt, "haftalik_direnc": h_ust, "senaryolar": senaryo, "satirlar": satir, "iptal": iptal}
