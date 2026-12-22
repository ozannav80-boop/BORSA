"""Destek/direnç haritası: her seviye ANA ya da ARA, dört güç sınıfından biri ve onu oluşturan bütün tekniklerle.

Yöntem: fiyatın döndüğü yerler (günlük ve haftalık), hareketli ortalamalar (20/50/100/200, Kaufman 21), Bollinger, hacim profili, son dipten
ortalama maliyet, Fibonacci, geçen haftanın ve 52 haftanın uçları tek listeye konur; 0,5 ATR içinde üst üste gelenler bir bölge olur.
Puan = tekniklerin ağırlık toplamı. Ağırlık ve sınırlar ölçümden ÖNCE yazıldı (olcum/seviye_haritasi_testi.py). Güç sınıfı tutma garantisi
değildir. Karar üretmez, geleceği görmez. Yatırım tavsiyesi değildir.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import gostergeler as G
import tepki_motoru as TM
from analiz_motoru import net_ro, yuvarla

GENIS_ATR, YAKIN_ATR, KIRILIM_ATR = 0.5, 1.25, 1.5
AD = {"haftalik": "haftalık dönüş", "donus": "günlük dönüş", "rol": "rol değişimi", "yil": "52 haftanın ucu", "sma200": "200 günlük ort.",
      "sma100": "100 günlük ort.", "sma50": "50 günlük ort.", "sma20": "20 günlük ort.", "kaufman": "Kaufman 21", "hacim": "yoğun işlem bölgesi",
      "avwap": "son dipten ort. maliyet", "hafta": "geçen haftanın ucu", "bollinger": "Bollinger bandı", "fib": "Fibonacci"}
AGIRLIK = {"haftalik": 3.0, "yil": 2.5, "sma200": 2.5, "sma100": 1.5, "sma50": 1.5, "hacim": 1.5, "sma20": 1.0, "kaufman": 1.0, "avwap": 1.0,
           "hafta": 1.0, "rol": 1.0, "bollinger": 0.5, "fib": 0.5}          # günlük dönüş: dönüş başına 1, en çok 3
SINIF = ((7.0, "Çok güçlü"), (4.5, "Güçlü"), (2.5, "Orta"), (0.0, "Zayıf"))
ANA = {"haftalik", "yil", "sma200"}                       # ya da en az 3 dönüş
# BIST 50, 2018-10.12.2025, 84.969 gün: kapanıştan (ATR olarak) bu kadar aşağıya 10 işlem günü içinde inilen günlerin oranı
ULASMA = ((0.25, .83), (0.5, .73), (0.75, .63), (1.0, .54), (1.25, .46), (1.5, .40), (1.75, .34), (2.0, .29), (2.25, .24))


def olcum_metni():
    try:
        z = json.loads((Path(__file__).resolve().parent / "olcum" / "sonuclar" / "seviye_haritasi.json").read_text(encoding="utf-8"))
        k = z["donemler"]["dogrulama"]["Çok güçlü"]
        return (f" 2024–2025'te 'çok güçlü' seviyeler sonuçlanan 100 temasın {100 * k['tuttu']:.0f} tanesinde tuttu, rastgele çizilenler "
                f"{100 * k['rastgele']:.0f} tanesinde: seviye yön söylemez, stop ve hedefin yerini söyler.")
    except Exception:
        return ""


def plan_metni(dereceler):
    """Karttaki planın derecesi geçmişte ne yaptı (olcum/seviye_plan_testi.py). Alınacak plan yoksa boş."""
    d = next((k for k in ("uygun", "zayif") if k in dereceler), None)
    try:
        z = json.loads((Path(__file__).resolve().parent / "olcum" / "sonuclar" / "seviye_plan.json").read_text(encoding="utf-8"))["donemler"]["dogrulama"][d]
        x = 100 * z["ort_R"]
        return (f"Kazancı {'riske değen' if d == 'uygun' else 'orta görünen'} {z['n']} planın (2024–2025) %{100 * z['isabet']:.0f} kadarı kârla bitti, 100 lira "
                f"riske ortalama {abs(x):.0f} lira {'kazandırdı' if x > 0 else 'kaybettirdi'}; kural başarı sınavını geçmedi, bu yüzden sinyal değildir.")
    except Exception:
        return ""


def ulasma(uzak_atr):
    return float(np.interp(uzak_atr, *zip(*ULASMA)))


def ortalamalar(c):
    """{ad: seri}: TradingView formülleri."""
    _, ust, alt = G.bollinger(c)
    return {**{f"sma{n}": G.sma(c, n) for n in (20, 50, 100, 200)}, "kaufman": G.kaufman(c), "bb_ust": ust, "bb_alt": alt}


def teknikler(x, atr, seviye, ort=None):
    """[(fiyat, teknik, dönüş sayısı)]. ort: ortalamalar() (temettü düzeltmesiz fiyatla verilirse TradingView ile aynı çıkar)."""
    c = float(x["Close"].iloc[-1])
    ort = ortalamalar(x["Close"].astype(float)) if ort is None else ort
    out = [(float(s.iloc[-1]), "bollinger" if k.startswith("bb") else k, 0) for k, s in ort.items() if pd.notna(s.iloc[-1])]
    out += [(float(v), t, 0) for v, t, *_ in TM._avwap(x) + TM._hacim_profili(x, atr) + TM._fib(x)]
    for b in seviye or []:
        v, tur = float(b["ana"]), {u.get("tur") for u in b.get("uyeler", [])}
        out.append((v, "donus", int(b["donus"])))
        if b.get("haftalik"):
            out.append((v, "haftalik", 0))
        if (v < c and "tepe" in tur) or (v > c and "dip" in tur):
            out.append((v, "rol", 0))
    y = x.tail(252)
    out += [(float(y["High"].max()), "yil", 0), (float(y["Low"].min()), "yil", 0)]
    h = x.index.to_period("W-FRI")
    g = x[h == h[-1] - 1]
    if len(g):
        out += [(float(g["High"].max()), "hafta", 0), (float(g["Low"].min()), "hafta", 0)]
    return [z for z in out if np.isfinite(z[0]) and z[0] > 0]


def puan(pen):
    t = {z[1] for z in pen}
    return sum(AGIRLIK.get(k, 0) for k in t) + min(3, sum(z[2] for z in pen))


def _bolge(pen, c, atr, bist):
    t, p, n = {z[1] for z in pen}, puan(pen), sum(z[2] for z in pen)
    lo, hi = min(z[0] for z in pen), max(z[0] for z in pen)
    destek = hi <= c
    alt, ust = yuvarla(lo, bist, -1), yuvarla(hi, bist, 1)
    return dict(alt=alt, ust=ust, tur="ANA" if t & ANA or n >= 3 else "ARA", guc=next(a for s, a in SINIF if p >= s), puan=round(p, 1), donus=n,
                teknik=[AD[k] + (f" ({n} kez)" if k == "donus" and n > 1 else "") for k in AD if k in t],
                uzak=max(0.0, (c - ust if destek else alt - c)) / atr, yuzde=100 * max(0.0, (c - ust if destek else alt - c)) / c)


def _taraf(ar, c, atr, bist):
    """En yüksek puanlı 0,5 ATR'lik pencereden başlayarak bölgeleri ayırır; bölgeler birbirine binmez."""
    kalan, out = sorted(ar), []
    while kalan:
        pen = max(([z for z in kalan if v[0] <= z[0] <= v[0] + GENIS_ATR * atr] for v in kalan), key=lambda p: (puan(p), -abs(p[0][0] - c)))
        out.append(pen)
        lo, hi = pen[0][0], pen[-1][0]
        kalan = [z for z in kalan if z[0] < lo - 0.2 * atr or z[0] > hi + 0.2 * atr]   # dibindeki tek çizgi ayrı seviye sayılmaz
    bs = []
    for b in (_bolge(p, c, atr, bist) for p in out):       # güçlüden zayıfa; ucuz hissede fiyat adımına yuvarlanınca binen zayıf seviye atılır
        if all(b["ust"] < z["alt"] or b["alt"] > z["ust"] for z in bs):
            bs.append(b)
    return bs


def harita(x, atr, seviye, bist=True, ort=None):
    """{'destek': yakından uzağa, 'direnc': yakından uzağa}"""
    c = float(x["Close"].iloc[-1])
    ar = teknikler(x, atr, seviye, ort)
    ds = sorted(_taraf([z for z in ar if z[0] <= c], c, atr, bist), key=lambda b: -b["ust"])
    dr = sorted(_taraf([z for z in ar if z[0] > c], c, atr, bist), key=lambda b: b["alt"])
    return dict(destek=ds, direnc=dr, fiyat=c, atr=atr)


def gosterilecek(bs, n=3):
    """Ekran: en yakın n seviye + içlerinde güçlü ANA yoksa ilk güçlü ANA."""
    sec = bs[:n]
    if not any(b["tur"] == "ANA" and b["guc"] in ("Güçlü", "Çok güçlü") for b in sec):
        sec += [b for b in bs[n:] if b["tur"] == "ANA" and b["guc"] in ("Güçlü", "Çok güçlü")][:1]
    return sec


def _hedefler(h, giris, atr):
    """1-10 günlük işlemde ulaşılabilir hedef: ilk iki direnç, en çok 3 ve 4 ATR yukarıda."""
    v = [b for b in h["direnc"] if b["guc"] != "Zayıf" and b["alt"] > giris + 0.5 * atr][:2]
    return [b for b, en_cok in zip(v, (3, 4)) if b["alt"] <= giris + en_cok * atr]


def _plan(kod, b, giris, zk, h, atr, bist):
    hs = _hedefler(h, giris, atr)
    acik = not hs
    h1 = hs[0]["alt"] if hs else yuvarla(giris + 2 * (giris - zk), bist)
    h2 = hs[1]["alt"] if len(hs) > 1 else yuvarla(giris + 3 * (giris - zk), bist) if acik else h1
    rok = TM._kar(net_ro(giris, zk, h1, bist), net_ro(giris, zk, h2, bist))
    return dict(kod=kod, bolge=b, giris=giris, zarar_kes=zk, hedef1=h1, hedef2=h2, net_ro_kar=rok, derece=TM._derece(rok), acik=acik)


def planlar(h, bist=True):
    """{'tetik', 'tepki'}: hepsi haritadaki seviyelerden. tepki en çok 1,25 ATR, tetik en çok 1,5 ATR uzakta."""
    c, atr, out = h["fiyat"], h["atr"], {}
    d = [b for b in h["destek"] if b["guc"] != "Zayıf" and b["uzak"] <= YAKIN_ATR and b["ust"] < c]
    if d:
        b = max(d, key=lambda z: (z["puan"], -z["uzak"]))
        out["tepki"] = _plan("tepki", b, b["ust"], TM._zk(b["alt"], b["ust"], atr, bist), h, atr, bist)
    r = next((b for b in h["direnc"] if b["guc"] != "Zayıf" and b["uzak"] <= KIRILIM_ATR), None)
    if r:
        g = r["ust"]
        zk = yuvarla(min(max(r["alt"] - 0.25 * atr, g - 1.5 * atr), g - atr), bist, -1)
        out["tetik"] = _plan("tetik", r, g, zk, h, atr, bist)
    return out


def gosterge_satirlari(x, ort=None):
    """Analistin grafiğin altında baktığı şeyler, sade dille: [(ad, metin, True/False/None)]."""
    c = x["Close"].astype(float)
    ort = ortalamalar(c) if ort is None else ort
    son, f = float(c.iloc[-1]), TM._f
    o = [(k, float(ort[k].iloc[-1])) for k in ("sma20", "kaufman", "sma50", "sma100", "sma200") if pd.notna(ort[k].iloc[-1])]
    ustte = [z for z in o if son > z[1]]
    out = [("Ortalamalar", f"fiyat {len(o)} ortalamanın {len(ustte)} tanesinin üstünde: "
            + ", ".join(f"{AD[k].replace(' ort.', '')} {f(v)} {'▲' if son > v else '▼'}" for k, v in o),
            True if len(ustte) == len(o) else False if len(ustte) <= 1 else None)]
    r = G.rsi(c)
    rv, rm = float(r.iloc[-1]), float(r.rolling(14).mean().iloc[-1])
    out.append(("RSI", f"{f(rv, 0)}: " + ("çok ısınmış, yeni alım riskli" if rv >= 70 else "alıcılar önde" if rv >= 55 else "kararsız" if rv >= 45 else
                "satıcılar önde" if rv >= 30 else "çok satılmış, tepki gelebilir") + f"; kendi ortalamasının ({f(rm, 0)}) {'üstünde' if rv > rm else 'altında'}",
                None if rv >= 70 or 45 <= rv < 55 else rv >= 55))
    m, s, hi = G.macd(c)
    ust, sifir = hi.iloc[-1] > 0, m.iloc[-1] > 0
    out.append(("MACD", ("alım tarafında" if ust else "satış tarafında") + (", güçleniyor" if (hi.iloc[-1] > hi.iloc[-2]) == ust else ", zayıflıyor")
                + ("" if ust == sifir else "; ama sıfırın altında, dönüş henüz erken" if ust else "; ama sıfırın üstünde, büyük resim bozulmadı"),
                None if ust != sifir else bool(ust)))
    bu, ba = float(ort["bb_ust"].iloc[-1]), float(ort["bb_alt"].iloc[-1])
    yer = (son - ba) / (bu - ba) if bu > ba else 0.5
    out.append(("Bollinger", f"{f(ba)} ile {f(bu)} arası; fiyat " + ("üst banda dayandı, buradan geri çekilme sık görülür" if yer >= 0.9 else
                "alt banda dayandı" if yer <= 0.1 else "bandın üst yarısında" if yer >= 0.5 else "bandın alt yarısında"), None if yer >= 0.9 or yer <= 0.1 else yer >= 0.5))
    v = x["Volume"].astype(float)
    k = float(v.iloc[-1] / v.iloc[-21:-1].mean()) if v.iloc[-21:-1].mean() > 0 else None
    if k is not None:
        art = son > float(c.iloc[-2])
        out.append(("Hacim", f"normalin {f(k, 1)} katı: " + ("yükselişin arkasında güç var" if art and k >= 1.2 else "yükseliş var ama hacim zayıf" if art else
                    "satış güçlü" if k >= 1.2 else "düşüşte hacim zayıf"), True if art and k >= 1.2 else False if not art and k >= 1.2 else None))
    return out
