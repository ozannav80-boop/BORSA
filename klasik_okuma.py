"""Günlük klasik grafik okuması. Yalnızca gözlem, karar üretmez."""
from math import isfinite

from analiz_motoru import yuvarla
from gostergeler import macd, rsi
from kisa_vade_grafik import bantlar, fmt


def gecis(fark):
    """Son iki kapanış arasındaki taraf değişimi."""
    once, simdi = fark.iloc[-2:]
    if not all(map(isfinite, (once, simdi))):
        return None
    if once <= 0 < simdi:
        return "yukarı kesti"
    if once >= 0 > simdi:
        return "aşağı kesti"
    return "üstünde" if simdi > 0 else "altında" if simdi < 0 else "üzerinde kapandı (eşit)"


def ortalama_durumu(x, ort):
    # Her seansı o günün ortalamasıyla karşılaştır. Kırılım mumunu tekrar test sayma.
    fark = (x.Close - ort).tail(11)
    if fark.iloc[-1] == 0:
        return "50 günlük ortalamada kapandı."
    ust = fark.iloc[-1] > 0
    taraf = "üstünde" if ust else "altında"
    for i in range(1, len(fark)):
        once, son = fark.iloc[-i-1], fark.iloc[-i]
        if not all(map(isfinite, (once, son))):
            break
        if (once <= 0 < son if ust else once >= 0 > son):
            if i == 1:
                return "50 günlük ortalamayı bugün aştı." if ust else "Bugün 50 günlük ortalamanın altına indi."
            for j in range(1, i):
                l, h, o = x.Low.iloc[-j], x.High.iloc[-j], ort.iloc[-j]
                if l <= o <= h:
                    return f"50 günlük ortalamayı yeniden test etti, {taraf} kaldı."
            break
    return f"50 günlük ortalamanın {taraf}."


def oku(x, tarih, ozet):
    x = x.loc[:tarih]
    if len(x) < 51 or x.index[-1] != tarih:
        return None
    c = x.Close
    if not all(isfinite(v) and v > 0 for v in c.tail(51)):
        return None
    hat = bantlar(c)
    ort = hat["SMA 50"]
    durum = ortalama_durumu(x, ort)
    r = rsi(c)
    mac, sinyal, hist = macd(c)
    m = mac.iloc[-1]
    hiz = gecis(hist)
    momentum = "MACD sinyali " + hiz if hiz and "kesti" in hiz else (
        "MACD sinyalin " + hiz if hiz and hist.iloc[-1] != 0 else "MACD sinyalle eşit")
    if m < 0 < hist.iloc[-1]:
        momentum += " ama hâlâ negatif"
    elif m > 0 > hist.iloc[-1]:
        momentum += " ama hâlâ pozitif"
    else:
        momentum += " ve " + ("pozitif" if m > 0 else "negatif" if m < 0 else "sıfırda")
    satirlar = []
    for ad in ("SMA 20", "SMA 50", "SMA 200"):
        seri = hat[ad]
        deger = seri.iloc[-1]
        if not isfinite(deger):
            continue
        konum = "üstünde" if c.iloc[-1] > deger else "altında" if c.iloc[-1] < deger else "eşit"
        notu = f"{ad} · {fmt(yuvarla(deger))} TL · Kapanış {konum}"
        eski = seri.iloc[-6]
        if isfinite(eski):
            egim = "yükseldi" if deger > eski else "düştü" if deger < eski else "değişmedi"
            notu += f". Ortalama 5 seans öncesine göre {egim}"
        satirlar.append(notu + ".")
    cakisma = []
    for ad, rol, ad2 in (("BB üst","direnc","direnç"),("BB alt","destek","destek")):
        p = yuvarla(hat[ad].iloc[-1])
        if not p or p <= 0:
            continue
        for b in ozet[rol]:
            if b["alt"] <= p <= b["ust"]:
                cakisma.append(f"{ad} ({fmt(p)}) {ad2} bölgesinde.")
                break
    if hat["BB üst"].iloc[-1] > hat["BB alt"].iloc[-1]:
        konum = "bant içinde"
        for ad, yon, isim in (("BB üst",1,"üst"), ("BB alt",-1,"alt")):
            fark = (c - hat[ad]) * yon
            if fark.iloc[-1] > 0:
                konum = isim + " bandın dışında"
            elif fark.iloc[-2] > 0 and hat["BB alt"].iloc[-1] <= c.iloc[-1] <= hat["BB üst"].iloc[-1]:
                konum = isim + " bandın dışından içeri döndü"
        satirlar.append("Bollinger (20, 2) · Kapanış " + konum + ".")
    if isfinite(r.iloc[-1]):
        olay = gecis(r - 50)
        if olay and "kesti" in olay:
            yorum = "50 çizgisini " + olay
        else:
            yorum = "50 üstünde" if r.iloc[-1] > 50 else "50 altında" if r.iloc[-1] < 50 else "50 seviyesinde"
        satirlar.append(f"RSI (14) · {fmt(r.iloc[-1])} · {yorum}.")
    satirlar.append(f"MACD (12, 26, 9) · {fmt(m)} · Sinyal {fmt(sinyal.iloc[-1])} · Histogram {fmt(hist.iloc[-1])}.")
    return dict(ozet=durum + " " + momentum + ".", detay=cakisma + satirlar, cakisma=cakisma)
