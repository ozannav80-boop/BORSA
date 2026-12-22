"""Günlük/haftalık işlemcinin olmazsa olmazları: 7 ölçülebilir ışık + 3 uyarı (takvim, gece riski, işlem hacmi).

Aynı fonksiyon hem ekranda hem ölçümde (olcum/kontrol_listesi_testi.py) kullanılır; böylece ekranda görünen liste ölçülen listedir.
Karar üretmez, a.karar değişmez. Yalnız x'in son gününe kadarki veriyi kullanır. Yatırım tavsiyesi değildir.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analiz_motoru import KIRILIM_HACIM, KOVALAMA_ATR, RO_MIN

OLCUM = Path(__file__).resolve().parent / "olcum" / "sonuclar" / "kontrol_listesi.json"
GUC_DILIM = 2 / 3                                         # 3 aylık getiride hisselerin en iyi üçte biri
KOVA = ((0, 3, "az"), (4, 5, "orta"), (6, 7, "cok"))       # yeşil ışık sayısı kümeleri (ölçümden önce sabitlendi)
BILANCO_GUN, LIKIT_TL = 10, 50_000_000


def _f(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")


def oran_yaz(v):
    """Aşağı yuvarlar: 1,46 '1,5' görünüp eşiği geçmiş sanılmasın."""
    return _f(int(v * 10 + 1e-9) / 10)


def kova(n):
    return next(ad for a, b, ad in KOVA if a <= n <= b)


def seriler(x, xu):
    """Işıkların günlük serisi (oran ve güç hariç). xu: BIST100 kapanışı."""
    c, v = x["Close"].astype(float), x["Volume"].astype(float)
    s20, s50, s150 = (c.rolling(n).mean() for n in (20, 50, 150))
    h, l = x["High"].astype(float), x["Low"].astype(float)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    e = xu.astype(float)
    borsa = (e > e.rolling(200).mean()).reindex(x.index, method="ffill").eq(True)
    return pd.DataFrame({"borsa": borsa, "haftalik": (c > s150) & (s150 > s150.shift(20)),
                         "gunluk": (c > s50) & (s50 > s50.shift(5)), "uzak": (c - s20) / atr,
                         "hacim_kat": v / v.shift(1).rolling(20).mean(), "arti": c > c.shift(1)})


def guc_yuzdesi(evren, xu, sembol, x):
    """Hissenin 63 günlük getirisi, evrendeki hisselerin kaçta kaçından iyi (0-1). 20'den az hisse varsa None.
    Endeks bütün hisselerden aynı çıkarılacağı için sıralamayı değiştirmez."""
    t, out = x.index[-1], []
    if len(x) < 64:
        return None
    ben = float(x["Close"].iloc[-1] / x["Close"].iloc[-64] - 1)
    for s, d in (evren or {}).items():
        if s == sembol or d is None or len(d) < 64:
            continue
        i = pd.DatetimeIndex(d.index)
        d = d[(i.tz_localize(None) if i.tz is not None else i).normalize() <= t]
        if len(d) >= 64:
            out.append(float(d["Close"].iloc[-1] / d["Close"].iloc[-64] - 1))
    return float(np.mean([z < ben for z in out])) if len(out) >= 20 else None


def isiklar(s, guc, oran):
    """s: seriler() son satırı. Dönüş: [(ad, True/False/None, kısa açıklama)], her zaman 7 satır."""
    hk = float(s["hacim_kat"]) if pd.notna(s["hacim_kat"]) and np.isfinite(s["hacim_kat"]) else None
    uz = float(s["uzak"]) if pd.notna(s["uzak"]) else None
    return [
        ("Borsa", bool(s["borsa"]), "BIST 100 uzun ortalamasının " + ("üstünde, rüzgâr arkada" if s["borsa"] else "altında, rüzgâr karşıdan")),
        ("Büyük yön (haftalık)", bool(s["haftalik"]), "yukarı" if s["haftalik"] else "yukarı değil"),
        ("Kısa yön (günlük)", bool(s["gunluk"]), "yukarı" if s["gunluk"] else "yukarı değil"),
        ("Hisse gücü", None if guc is None else guc >= GUC_DILIM,
         "karşılaştıracak veri yok" if guc is None else f"son 3 ayda BIST 50 hisselerinin %{100 * guc:.0f} kadarını geçti"),
        ("Hacim", None if hk is None else hk >= KIRILIM_HACIM and bool(s["arti"]),
         "veri yok" if hk is None else f"normalin {_f(hk)} katı" + ("" if s["arti"] else ", ama gün düşüşle bitti")),
        ("Kovalama yok", None if uz is None else uz <= KOVALAMA_ATR,
         "veri yok" if uz is None else "fiyat ortalamasına yakın" if uz <= KOVALAMA_ATR else "fiyat çok uzadı, geri çekilmesi beklenir"),
        ("Kazanç riske değiyor", None if oran is None else oran >= RO_MIN,
         "yakında planlanacak yer yok" if oran is None else f"1 lira riske {oran_yaz(oran)} lira kazanç yeri (en az {_f(RO_MIN)})")]


def uyarilar(x, bilanco=None, temettu=None):
    """[(ad, durum, açıklama)]: takvim, gece riski, işlem hacmi. durum None = veri yok (yeşil sayılmaz)."""
    t, out = x.index[-1], []
    yakin = [(ad, (pd.Timestamp(g) - t).days, g) for ad, g in (("bilanço", bilanco), ("temettü", temettu)) if g is not None]
    yakin = [z for z in yakin if 0 <= z[1] <= BILANCO_GUN]
    if yakin:
        out.append(("Takvim", False, " ve ".join(f"{ad} {pd.Timestamp(g):%d.%m}" for ad, _, g in yakin) + ": o güne işlem taşımak ayrı risk"))
    elif bilanco is None or pd.Timestamp(bilanco) < t:
        out.append(("Takvim", None, "bilanço tarihi bilinmiyor, KAP'tan bak"))
    else:
        out.append(("Takvim", True, f"{BILANCO_GUN} gün içinde bilanço ya da temettü görünmüyor"))
    g = (x["Open"].astype(float) / x["Close"].astype(float).shift(1) - 1).tail(120).dropna()
    if len(g) >= 60:
        kotu = float(g.min())
        out.append(("Gece riski", kotu > -0.05, f"son {len(g)} açılışın en kötüsü %{_f(max(0.0, -100 * kotu))} aşağıdaydı; stop bundan korumaz"))
    tl = float((x["Close"].astype(float) * x["Volume"].astype(float)).tail(20).median())
    out.append(("Kolay satılır mı", tl >= LIKIT_TL, "günde yaklaşık " + (f"{_f(tl / 1e9)} milyar" if tl >= 1e9 else f"{tl / 1e6:.0f} milyon") + " TL işlem görüyor"))
    return out


def olcum_metni(n=None):
    """Ölçüm sonucunu tek cümleyle söyler; dosya yoksa None."""
    try:
        z = json.loads(OLCUM.read_text(encoding="utf-8"))
        d = z["donemler"]["dogrulama"]
        k = d[kova(n)] if n is not None else d["hepsi"]
        if k["n"] < 30:
            return f"Bu kadar yeşil ışıkta geçmiş örnek az ({k['n']}), sonuç çıkarılamaz."
        fark, r = k["ort_R"] - k["kontrol_R"], 100 * k["ort_R"]
        hukum = ("rastgele günden iyi çıktı" if z["gecti"] and kova(n or 7) == "cok" else "rastgele günden belirgin iyi değil" if fark < 0.10 else
                 "rastgele günden iyi, ama iki dönemde birden doğrulanmadı")
        return (f"Geçmişte (2024–2025) bu kadar ışıkla gelen {k['n']} alımın %{100 * k['isabet']:.0f} kadarı kârla bitti; 100 lira riske ortalama "
                f"{abs(r):.0f} lira {'kazandırdı' if r > 0 else 'kaybettirdi'}, {hukum}.")
    except Exception:
        return None
