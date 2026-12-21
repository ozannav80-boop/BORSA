"""Tepki motoru: kısa vade (1-10 gün) için tepki bölgeleri ve tetik seviyeleri.

Usta bir trader fiyatın altındaki ilk "alıcı çıkar" yeri tek bir dönüş noktasıyla değil, birden çok aracın ÇAKIŞTIĞI yerle
belirler. Bu modül şu araçları toplar ve 0,5 ATR içinde çakışanları tek bölgede birleştirir:
  - dönüş seviyeleri (analiz_motoru.seviyeler: fiyatın gerçekten döndüğü yerler)
  - EMA20, SMA50, SMA200 (hareketli ortalamalar)
  - son önemli dipten başlayan ağırlıklı ortalama fiyat (AVWAP)
  - hacim profili: son 120 günde en çok işlem yapılan fiyatlar
  - son dalganın Fibonacci 0,382 / 0,5 / 0,618 geri çekilmesi
  - kırılıp üstüne çıkılmış eski tepe (rol değişimi)
Puan = bölgede çakışan ayrı araç sayısı (+ dönüş sayısı). Ayrıca dirence yapışıp sıkışan fiyat için "tetik" bulunur.

Geleceği görmez: her şey yalnız x'in son gününe kadarki veriyle hesaplanır. Kural ve eşikler olcum/tepki_testi.py ile ölçülür;
ölçüm sonucu olcum/sonuclar/tepki_testi.json'dan okunur. Ölçümü geçmeyen kurulum "gözlem" etiketiyle gösterilir, AL demez.
Streamlit'ten bağımsız. Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent
OLCUM = KOK / "olcum" / "sonuclar" / "tepki_testi.json"

CAKISMA_ATR = 0.5        # araçlar arası en çok 0,5 ATR ise aynı bölge
BOLGE_MAX_ATR = 0.8      # bölge en çok 0,8 ATR geniş
BAKIS_ATR = 3.0          # fiyattan en çok 3 ATR uzaktaki bölgeler
GUCLU_PUAN = 3           # en az 3 ayrı araç çakışıyorsa "güçlü tepki bölgesi"
VP_GUN, VP_ADIM_ATR = 120, 0.25
SALINIM_GUN = 60         # Fibonacci için son dalga
AVWAP_GUN = 40           # AVWAP çapası: son 40 günün en düşük günü
SIKISMA_GUN = (3, 6)     # dirence yapışma: son 3-6 günün tepeleri 0,4 ATR içinde
SIKISMA_ATR = 0.4
TETIK_HACIM = 1.2
ZK_MIN_ATR, ZK_PAY_ATR = 1.0, 0.25
TETIK_ZK_MAX_ATR = 1.5   # kırılım alımında zarar kes girişten en çok 1,5 ATR aşağıda
SURE = 10                # kısa vade: en çok 10 işlem günü
TAVSIYE = "Yatırım tavsiyesi değildir."

AD = {"donus": "fiyatın döndüğü seviye", "ema20": "20 günlük ortalama", "sma50": "50 günlük ortalama",
      "sma200": "200 günlük ortalama", "avwap": "son dipten bu yana ortalama maliyet", "hacim": "çok işlem gören fiyat",
      "fib": "son yükselişin geri çekilme oranı", "eski_tepe": "kırılan eski tepe"}


def _f(x, nd=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "-"
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _atr(x, n=14):
    h, l, c = (x[k].astype(float) for k in ("High", "Low", "Close"))
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def _yuvarla(p, bist=True, yon=0):
    try:
        from analiz_motoru import yuvarla
        return yuvarla(p, bist, yon)
    except Exception:                                    # pragma: no cover - modül tek başına kullanılırsa
        return round(float(p), 2)


# ---------------------------------------------------------------- araçlar (her biri: [(fiyat, tür, not)])
def _ortalamalar(x):
    c = x["Close"].astype(float)
    out = []
    for ad, s in (("ema20", c.ewm(span=20, adjust=False).mean()), ("sma50", c.rolling(50).mean()),
                  ("sma200", c.rolling(200).mean())):
        v = s.iloc[-1]
        if pd.notna(v):
            egim = s.iloc[-1] - s.iloc[-6] if len(s) > 6 and pd.notna(s.iloc[-6]) else 0.0
            out.append((float(v), ad, "yükseliyor" if egim > 0 else "düşüyor"))
    return out


def _avwap(x):
    y = x.iloc[-AVWAP_GUN:]
    i = int(np.argmin(y["Low"].values))
    if i >= len(y) - 2:                                  # dip bugün/dün: çapa olmaz
        return []
    z = y.iloc[i:]
    tp = (z["High"] + z["Low"] + z["Close"]) / 3
    v = z["Volume"].astype(float)
    if v.sum() <= 0:
        return []
    return [(float((tp * v).sum() / v.sum()), "avwap", f"{y.index[i]:%d.%m} dibinden bu yana")]


def _hacim_profili(x, atr):
    y = x.iloc[-VP_GUN:]
    lo, hi = float(y["Low"].min()), float(y["High"].max())
    adim = max(VP_ADIM_ATR * atr, 1e-9)
    kenar = np.arange(lo, hi + adim, adim)
    if len(kenar) < 5:
        return []
    hist = np.zeros(len(kenar))
    for h, l, v in zip(y["High"].values, y["Low"].values, y["Volume"].values):
        m = (kenar >= l) & (kenar <= h)
        if m.any():
            hist[m] += float(v) / m.sum()
    esik = np.quantile(hist, 0.8)
    tepe = [i for i in range(1, len(hist) - 1) if hist[i] >= esik and hist[i] >= hist[i - 1] and hist[i] >= hist[i + 1]]
    tepe = sorted(tepe, key=lambda i: -hist[i])[:3]
    return [(float(kenar[i] + adim / 2), "hacim", "son 120 günde en çok işlem gören fiyatlardan") for i in tepe]


def _fib(x):
    y = x.iloc[-SALINIM_GUN:]
    ih, il = int(np.argmax(y["High"].values)), int(np.argmin(y["Low"].values))
    hi, lo = float(y["High"].iloc[ih]), float(y["Low"].iloc[il])
    if hi <= lo:
        return []
    out = []
    for r in (0.382, 0.5, 0.618):
        p = hi - r * (hi - lo) if il < ih else lo + r * (hi - lo)
        out.append((p, "fib", f"%{r * 100:.1f} ({'yükselişin' if il < ih else 'düşüşün'} geri dönüşü)"))
    return out


def _donusler(bolgeler, c):
    out = []
    for b in bolgeler or []:
        rol = b.get("rol", "")
        kirilan_tepe = b["ust"] < c and any(u.get("tur") == "tepe" for u in b.get("uyeler", []))
        out.append((float(b["ana"]), "eski_tepe" if kirilan_tepe and "destek" not in rol else "donus",
                    f"{b['donus']} kez döndü", b))
    return out


# ---------------------------------------------------------------- bölgeler
def _kumele(araclar, atr):
    araclar = sorted(araclar, key=lambda a: a[0])
    kume = []
    for a in araclar:
        if kume and a[0] - kume[-1][-1][0] <= CAKISMA_ATR * atr and a[0] - kume[-1][0][0] <= BOLGE_MAX_ATR * atr:
            kume[-1].append(a)
        else:
            kume.append([a])
    return kume


SIKI_ATR = 0.5           # geniş kümede araçların EN YOĞUN olduğu 0,5 ATR'lik pencere bölge olur


def _sikilastir(k, atr):
    """Küme 0,5 ATR'den genişse, en çok AYRI aracın sığdığı 0,5 ATR'lik pencereyi bölge yapar; kalanlar ayrı kümelenir."""
    k = sorted(k, key=lambda a: a[0])
    if k[-1][0] - k[0][0] <= SIKI_ATR * atr:
        return [k]
    en, en_i = None, 0
    for i, a in enumerate(k):
        pen = [z for z in k if a[0] <= z[0] <= a[0] + SIKI_ATR * atr]
        puan = (len({z[1] for z in pen}), len(pen))
        if en is None or puan > en[0]:
            en, en_i = (puan, pen), i
    secilen = en[1]
    kalan = [z for z in k if z not in secilen]
    return [secilen] + [y for g in _kumele(kalan, atr) for y in _sikilastir(g, atr)]


def _bolge(k, c, atr, bist):
    sira = ["donus", "eski_tepe", "sma200", "sma50", "ema20", "avwap", "hacim", "fib"]
    turler = sorted({a[1] for a in k}, key=sira.index)
    donus = sum(a[3]["donus"] for a in k if len(a) > 3)
    alt, ust = min(a[0] for a in k), max(a[0] for a in k)
    if ust - alt < 0.2 * atr:                            # tek çizgi: okunur olsun diye ±0,1 ATR
        m = (alt + ust) / 2
        alt, ust = m - 0.1 * atr, m + 0.1 * atr
    puan = len(turler) + min(donus, 4) * 0.5
    orta = _yuvarla((alt + ust) / 2, bist)
    alt, ust = _yuvarla(alt, bist, -1), _yuvarla(ust, bist, 1)   # yön, ekranda görünen sınıra göre: kenardaki fiyat bölgenin içindedir
    return {"alt": alt, "ust": ust, "orta": orta,
            "turler": turler, "arac_sayisi": len(turler), "donus": donus, "puan": round(puan, 1),
            "guclu": len(turler) >= GUCLU_PUAN or (len(turler) >= 2 and donus >= 2),
            "yon": "alt" if ust < c else ("ust" if alt > c else "icinde"),
            "uzaklik_atr": round(((c - ust) if ust < c else (alt - c) if alt > c else 0.0) / atr, 2),
            "uzaklik_yuzde": round(((c - ust) / c if ust < c else (alt - c) / c if alt > c else 0.0) * 100, 1),
            "neden": ", ".join(AD[t] for t in turler[:4]) + (f" ve {len(turler) - 4} araç daha" if len(turler) > 4 else ""),
            "araclar": [AD[t] for t in turler]}


def _ayrik(bs, c, atr, bist):
    """Fiyat adımına yuvarlanınca üst üste binen bantları tek bölge yapar: aynı yer iki ayrı destek/direnç görünmesin."""
    out = []
    for b in sorted(bs, key=lambda z: z["alt"]):
        if not out or out[-1]["ust"] < b["alt"]:
            out.append(b)
            continue
        e = out.pop()
        alt, ust, donus = e["alt"], max(e["ust"], b["ust"]), e["donus"] + b["donus"]
        t = [k for k in AD if k in e["turler"] or k in b["turler"]]
        uzak = max(0.0, c - ust, alt - c)
        out.append({"alt": alt, "ust": ust, "orta": _yuvarla((alt + ust) / 2, bist), "turler": t, "arac_sayisi": len(t),
                    "donus": donus, "puan": round(len(t) + min(donus, 4) * 0.5, 1),
                    "guclu": len(t) >= GUCLU_PUAN or (len(t) >= 2 and donus >= 2),
                    "yon": "alt" if ust < c else ("ust" if alt > c else "icinde"),
                    "uzaklik_atr": round(uzak / atr, 2), "uzaklik_yuzde": round(uzak / c * 100, 1),
                    "neden": ", ".join(AD[k] for k in t[:4]) + (f" ve {len(t) - 4} araç daha" if len(t) > 4 else ""),
                    "araclar": [AD[k] for k in t]})
    return out


def bolgeler(x, atr=None, seviye_bolgeleri=None, bist=True):
    """Fiyatın altında ve üstünde tepki bölgeleri. seviye_bolgeleri: analiz_motoru.seviyeler(x, atr) çıktısı (verilmezse hesaplanır)."""
    atr = float(_atr(x).iloc[-1]) if atr is None else float(atr)
    c = float(x["Close"].iloc[-1])
    if seviye_bolgeleri is None:
        try:
            from analiz_motoru import seviyeler
            seviye_bolgeleri = seviyeler(x, atr, bist)
        except Exception:
            seviye_bolgeleri = []
    araclar = (_ortalamalar(x) + _avwap(x) + _hacim_profili(x, atr) + _fib(x) + _donusler(seviye_bolgeleri, c))
    araclar = [a for a in araclar if abs(a[0] - c) <= BAKIS_ATR * atr]
    bs = [_bolge(k2, c, atr, bist) for k in _kumele(araclar, atr) for k2 in _sikilastir(k, atr)]
    bs = _ayrik(bs, c, atr, bist)
    alt = sorted((b for b in bs if b["yon"] == "alt"), key=lambda b: -b["ust"])
    ust = sorted((b for b in bs if b["yon"] == "ust"), key=lambda b: b["alt"])
    icinde = next((b for b in bs if b["yon"] == "icinde"), None)
    return {"alt": alt, "ust": ust, "icinde": icinde, "atr": atr, "fiyat": c}


# ---------------------------------------------------------------- tetik: dirence yapışıp sıkışma
def sikisma(x, atr):
    """Son 3-6 günün tepeleri 0,4 ATR içinde ve dipler yükseliyorsa: tavana yapışma (alıcı direnci zorluyor)."""
    h, l = x["High"].astype(float), x["Low"].astype(float)
    for n in range(SIKISMA_GUN[1], SIKISMA_GUN[0] - 1, -1):
        th, tl = h.iloc[-n:], l.iloc[-n:]
        if th.max() - th.min() <= SIKISMA_ATR * atr and tl.iloc[-1] > tl.iloc[0] and tl.min() >= tl.iloc[0] - 0.1 * atr:
            return {"gun": n, "tavan": float(th.max()), "dip": float(tl.min()), "son_dip": float(tl.iloc[-1]),
                    "metin": f"Son {n} gündür fiyat {_f(th.max())} civarına dayanıp geri çekiliyor ama her gün daha yüksek dipten "
                             f"dönüyor: alıcılar bu tavanı zorluyor."}
    return None


# ---------------------------------------------------------------- kısa vade planı
def _zk(dayanak_alt, giris, atr, bist):
    return _yuvarla(min(dayanak_alt - ZK_PAY_ATR * atr, giris - ZK_MIN_ATR * atr), bist, -1)


def _ro(giris, zk, hedef, bist=True):
    try:
        from analiz_motoru import net_ro
        return net_ro(giris, zk, hedef, bist)
    except Exception:
        r = giris - zk
        return (hedef - giris) / r if r > 0 else None


RO_UYGUN, RO_ZAYIF = 1.5, 1.0   # kısmi çıkışlı oran: ≥1,5 uygun · 1,0-1,5 zayıf (yarım lot) · <1,0 değmez


def _kar(ro1, ro2):
    """Yarısı hedef1'de, yarısı hedef2'de satılırsa masraf sonrası ortalama kazanç/zarar oranı."""
    if ro1 is None or ro2 is None:
        return ro1 if ro2 is None else ro2
    return (ro1 + ro2) / 2


def _derece(rok):
    if rok is None:
        return "degmez"
    return "uygun" if rok >= RO_UYGUN else "zayif" if rok >= RO_ZAYIF else "degmez"


def olcum_yukle():
    try:
        return json.loads(OLCUM.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _etiket(kod, olcum):
    o = (olcum or {}).get(kod)
    if not o:
        return "gözlem (henüz ölçülmedi)", None
    if o.get("n", 0) < 30:
        return f"gözlem (yetersiz örnek: {o.get('n', 0)})", o
    return ("ölçüldü, avantaj var" if o.get("gecti") else "ölçüldü, avantaj yok: gözlem"), o


def momentum(x):
    """RSI(14), MACD histogramı ve yönü, Bollinger (20, 2) genişliğinin son 120 gündeki yeri. Yalnız yorum içindir, karara girmez."""
    c = x["Close"].astype(float)
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = float(100 - 100 / (1 + up.iloc[-1] / dn.iloc[-1])) if dn.iloc[-1] > 0 else 100.0
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist = m - m.ewm(span=9, adjust=False).mean()
    from gostergeler import bollinger
    s20, ust, alt = bollinger(c)
    gen = (ust - alt) / s20
    yer = float((gen.iloc[-120:] <= gen.iloc[-1]).mean())
    return {"rsi": rsi, "macd": float(m.iloc[-1]), "hist": float(hist.iloc[-1]), "hist_artiyor": bool(hist.iloc[-1] > hist.iloc[-2]),
            "bb_ust": float(ust.iloc[-1]), "bb_alt": float(alt.iloc[-1]), "bb_genislik_yeri": yer}


def kisa_vade(x, atr=None, seviye_bolgeleri=None, hacim_orani=None, bist=True, olcum=None):
    """Kısa vade (1-10 gün) planı: tepki alımı ve tetik alımı. Her biri giriş, zarar kes, iki hedef, net oran ve sade metinle."""
    atr = float(_atr(x).iloc[-1]) if atr is None else float(atr)
    c = float(x["Close"].iloc[-1])
    v = x["Volume"].astype(float)
    if hacim_orani is None and len(v) > 21:
        hacim_orani = float(v.iloc[-1] / v.iloc[-21:-1].mean())
    olcum = olcum_yukle() if olcum is None else olcum
    bz = bolgeler(x, atr, seviye_bolgeleri, bist)
    ust_guclu = [b for b in bz["ust"] if "donus" in b["turler"] or "eski_tepe" in b["turler"] or b["arac_sayisi"] >= 2]
    hedefler = lambda p: [b for b in ust_guclu if b["alt"] > p + 0.5 * atr]
    planlar = []

    # 1) Tepki alımı: fiyatın altındaki en yakın güçlü bölge (en çok 2 ATR aşağıda)
    # en çok aracın çakıştığı güçlü bölge (eşitse fiyata yakın olan): usta, ilk çizgiye değil en kalabalık zemine bakar
    adaylar = [b for b in bz["alt"] if b["guclu"] and b["uzaklik_atr"] <= 2.0]
    tb = max(adaylar, key=lambda b: (b["arac_sayisi"], -b["uzaklik_atr"]), default=None)
    if tb is not None:
        giris = tb["ust"]
        zk = _zk(tb["alt"], giris, atr, bist)
        hs = hedefler(giris)
        h1 = hs[0]["alt"] if hs else _yuvarla(giris + 2 * (giris - zk), bist)
        h2 = hs[1]["alt"] if len(hs) > 1 else _yuvarla(giris + 3 * (giris - zk), bist)
        h1, h2 = sorted((h1, h2))                          # tek direnç varken hesaplanan hedef daha yakın çıkabilir
        ro = _ro(giris, zk, h1, bist)
        ro2 = _ro(giris, zk, h2, bist)
        rok = _kar(ro, ro2)
        et, o = _etiket("tepki", olcum)
        planlar.append({
            "kod": "tepki", "ad": "Tepki alımı (geri çekilmede)", "bolge": tb, "giris": giris, "zarar_kes": zk,
            "hedef1": h1, "hedef2": h2, "net_ro": ro, "net_ro2": ro2, "net_ro_kar": rok, "derece": _derece(rok),
            "etiket": et, "olcum": o,
            "sart": f"Fiyat {_f(tb['alt'])}–{_f(tb['ust'])} arasına iner, gün içinde buraya değer ve günü {_f(tb['ust'])} üstünde, "
                    f"yeşil (açılıştan yüksek) kapatırsa",
            "neden": f"Bu bölgede {tb['arac_sayisi']} ayrı araç üst üste geliyor: {tb['neden']}.",
            "uzaklik": f"Fiyattan %{_f(tb['uzaklik_yuzde'], 1)} aşağıda.",
            "uygun": _derece(rok) == "uygun"})

    # 2) Tetik alımı: hemen üstteki direnç (en çok 1,5 ATR yukarıda) ya da sıkışma tavanı
    sk = sikisma(x, atr)
    dr = next((b for b in bz["ust"] if b["uzaklik_atr"] <= 1.5 and ("donus" in b["turler"] or "eski_tepe" in b["turler"]
                                                                       or b["guclu"])), None)
    tavan = None
    if sk and sk["tavan"] >= c:
        tavan = sk["tavan"]
    if dr is not None and (tavan is None or dr["ust"] < tavan + 0.5 * atr):
        tavan = max(tavan or 0, dr["ust"])
    if tavan is not None and tavan - c <= 1.5 * atr:
        giris = _yuvarla(tavan, bist, 1)
        # Kırılım bozulursa fiyat seviyenin altına geri döner: zarar kes son yükselen dibin altı, ama girişten en çok 1,5 ATR
        dayanak = sk["son_dip"] if sk else float(x["Low"].iloc[-2:].min())
        zk = _yuvarla(min(max(dayanak - ZK_PAY_ATR * atr, giris - TETIK_ZK_MAX_ATR * atr), giris - ZK_MIN_ATR * atr), bist, -1)
        hs = hedefler(giris)
        taban_boyu = giris - float(x["Low"].iloc[-20:].min())
        h1 = hs[0]["alt"] if hs else _yuvarla(giris + 2 * (giris - zk), bist)
        h2 = hs[1]["alt"] if len(hs) > 1 else _yuvarla(giris + min(max(taban_boyu, 2 * (giris - zk)), 3 * (giris - zk)), bist)
        h1, h2 = sorted((h1, h2))                          # tek direnç varken hesaplanan hedef daha yakın çıkabilir
        ro = _ro(giris, zk, h1, bist)
        ro2 = _ro(giris, zk, h2, bist)
        rok = _kar(ro, ro2)
        et, o = _etiket("tetik", olcum)
        planlar.append({
            "kod": "tetik", "ad": "Tetik alımı (direnç kırılırsa)", "bolge": dr, "sikisma": sk, "giris": giris, "zarar_kes": zk,
            "hedef1": h1, "hedef2": h2, "net_ro": ro, "net_ro2": ro2, "net_ro_kar": rok, "derece": _derece(rok),
            "etiket": et, "olcum": o,
            "sart": f"Günlük kapanış {_f(giris)} üstünde olur ve işlem hacmi son 20 günün ortalamasının en az {_f(TETIK_HACIM, 1)} katı olursa",
            "neden": (sk["metin"] + " " if sk else "") + (f"{_f(giris)} bölgesi: {dr['neden']}." if dr else ""),
            "uzaklik": f"Fiyattan %{_f((giris - c) / c * 100, 1)} yukarıda.",
            "uygun": _derece(rok) == "uygun"})

    # Okunur özet: borsadan anlamayan biri için 5 satır
    alt1 = bz["alt"][0] if bz["alt"] else None
    satirlar = []
    if sk:
        satirlar.append(sk["metin"])
    if alt1:
        satirlar.append(f"İlk tepki yeri {_f(alt1['alt'])}–{_f(alt1['ust'])} (fiyattan %{_f(alt1['uzaklik_yuzde'], 1)} aşağıda): "
                        f"{alt1['neden']}.")
    for p in planlar:
        satirlar.append(f"{p['ad']}: {p['sart']} → giriş {_f(p['giris'])}, zarar kes {_f(p['zarar_kes'])}, hedef {_f(p['hedef1'])} "
                        f"sonra {_f(p['hedef2'])}." + {"uygun": "", "zayif": " Oran zayıf: yarım lot.", "degmez": " Kazanç yeri dar: almaya değmez."}[p["derece"]]
                        + f" [{p['etiket']}]")
    if not planlar:
        satirlar.append("Fiyatın yakınında kısa vade için güçlü tepki yeri ya da tetik seviyesi yok: beklemek en iyisi.")
    try:
        mom = momentum(x)
    except Exception:
        mom = None
    return {"bolgeler": bz, "sikisma": sk, "planlar": planlar, "satirlar": satirlar, "hacim_orani": hacim_orani, "momentum": mom,
            "sure": SURE, "tavsiye": TAVSIYE}


def grafik_bolgeleri(kv, en_cok=2):
    """Grafikte gösterilecek tepki bantları: [(alt, ust, etiket)] (fiyatın altındaki en güçlü 2 bölge)."""
    alt = [b for b in kv["bolgeler"]["alt"] if b["guclu"]][:en_cok]
    return [(b["alt"], b["ust"], f"TEPKİ ({b['arac_sayisi']} araç)") for b in alt]


# ---------------------------------------------------------------- senaryo ağacı (kısa vade, 1-10 gün)
RISK_ORANI = 0.01        # işlem başına sermayenin %1'i (Van Tharp / kurumsal risk bütçesi)
KIRMIZI_CARPAN = 0.5     # borsa zayıfken pozisyon yarıya (oynaklık/rejim yönetimi, Barroso & Santa-Clara uyarlaması)


def lot(giris, zk, sermaye, risk_orani=RISK_ORANI, carpan=1.0):
    """Zarar kese gelirse sermayenin risk_orani'ni kaybettirecek adet; girişin sermayeyi aşmasına izin vermez."""
    r = giris - zk
    if r <= 0 or not sermaye:
        return 0
    return int(max(0, min(sermaye * risk_orani * carpan / r, sermaye / giris)))


def borsa_satiri(endeks):
    """BIST100 için kısa vade bağlamı: 200 günlük ortalamaya göre yer ve en yakın tepki/direnç bölgesi (aynı tepki motoruyla)."""
    try:
        e = endeks[["Open", "High", "Low", "Close", "Volume"]].astype(float).dropna()
        if len(e) < 220:
            return None
        a = float(_atr(e).iloc[-1])
        c, s200 = float(e["Close"].iloc[-1]), float(e["Close"].rolling(200).mean().iloc[-1])
        bz = bolgeler(e, a, seviye_bolgeleri=[], bist=False)
        alt = next((b for b in bz["alt"] if b["arac_sayisi"] >= 2), None)
        ust = next((b for b in bz["ust"] if b["arac_sayisi"] >= 2), None)
        m = f"BIST100 {_f(c, 0)}: 200 günlük ortalamanın ({_f(s200, 0)}) {'üstünde' if c > s200 else 'altında'}."
        if alt:
            m += f" Endeks {_f(alt['alt'], 0)} altında kapanırsa kırılım alımlarını ertele."
        if ust:
            m += f" {_f(ust['ust'], 0)} üstü kapanış tüm piyasa için olumlu."
        return m
    except Exception:
        return None


def senaryo_agaci(x, kv, atr, piyasa_kirmizi=False, iptal_kisa=None, sermaye=100_000.0, bist=True):
    """Kısa vade için 'şu olursa şunu yap' ağacı. Her dal: koşul (kapanışla), eylem, giriş, zarar kes, hedefler, adet, yönetim.
    Yalnız kv (tepki_motoru.kisa_vade) ve son fiyattan; yeni seviye uydurmaz."""
    c = float(x["Close"].iloc[-1])
    pl = {p["kod"]: p for p in kv.get("planlar", [])}
    alt = [b for b in kv["bolgeler"]["alt"] if b["guclu"]]
    carpan = KIRMIZI_CARPAN if piyasa_kirmizi else 1.0
    dallar = []

    def yonetim(p):
        r = p["giris"] - p["zarar_kes"]
        return (f"Fiyat {_f(_yuvarla(p['giris'] + r, bist, 1))} (1R kâr) olursa zarar kesi girişe ({_f(p['giris'])}) çek: artık zararla kapanmaz. "
                f"{_f(p['hedef1'])} gelirse yarısını sat, kalanı için zarar kesi son 2 günün en düşüğünün altına taşı; "
                f"{_f(p['hedef2'])} gelirse kalanı sat. {SURE} işlem günü içinde hiçbiri olmazsa çık (para boşta beklemesin).")

    if "tetik" in pl:
        p = pl["tetik"]
        n = lot(p["giris"], p["zarar_kes"], sermaye, carpan=carpan)
        dallar.append({
            "yon": "yukari", "baslik": f"YUKARI: {_f(p['giris'])} kırılırsa",
            "kosul": p["sart"] + ".",
            "eylem": {"uygun": "Ertesi gün açılışta AL", "zayif": "Ertesi gün açılışta AL, ama oran zayıf: yarım lot",
                      "degmez": "Alma: hedefe yer dar, sıradaki direnç çok yakın"}[p["derece"]],
            "plan": p, "adet": (n if p["derece"] == "uygun" else n // 2 if p["derece"] == "zayif" else 0),
            "alt": [f"Kapanış {_f(p['giris'])} üstünde ama hacim düşükse: alma, ertesi gün de üstünde kapanırsa al.",
                    f"Gün içinde {_f(p['giris'])} geçilip kapanış altında olursa: sahte kırılım, alma.",
                    f"Ertesi gün açılış {_f(_yuvarla(p['giris'] + 0.5 * atr, bist, 1))} üstündeyse: kovalama, geri gelmesini bekle "
                    f"(zarar kes uzaklaşır, oran bozulur)."],
            "yonetim": yonetim(p) if p["derece"] != "degmez" else ""})
    if "tepki" in pl:
        p, b = pl["tepki"], pl["tepki"]["bolge"]
        n = lot(p["giris"], p["zarar_kes"], sermaye, carpan=carpan)
        sonraki = next((z for z in alt if z["ust"] < b["alt"]), None)
        dallar.append({
            "yon": "asagi", "baslik": f"AŞAĞI: {_f(b['alt'])}–{_f(b['ust'])} tepki yerine inerse",
            "kosul": p["sart"] + ".",
            "eylem": {"uygun": "Ertesi gün açılışta AL", "zayif": "Ertesi gün açılışta AL, ama oran zayıf: yarım lot",
                      "degmez": "Alma: hedefe yer dar"}[p["derece"]],
            "plan": p, "adet": (n if p["derece"] == "uygun" else n // 2 if p["derece"] == "zayif" else 0),
            "alt": [f"Bölgeye inip kırmızı kapanırsa: henüz alma, ertesi gün yeşil kapanışı bekle.",
                    f"{_f(b['alt'])} altında günlük kapanış olursa: tepki yeri kırıldı, alma. "
                    + (f"Sıradaki tepki yeri {_f(sonraki['alt'])}–{_f(sonraki['ust'])}." if sonraki else
                       "Yakında başka güçlü tepki yeri yok, düşüş hızlanabilir."),
                    "Hacimle sert düşerek gelirse (hacim ortalamanın 1,5 katı ve üstü): satıcı güçlü, ilk gün alma."],
            "yonetim": yonetim(p) if p["derece"] != "degmez" else ""})
    ust_sinir = pl["tetik"]["giris"] if "tetik" in pl else None
    alt_sinir = pl["tepki"]["bolge"]["ust"] if "tepki" in pl else (alt[0]["ust"] if alt else None)
    if ust_sinir and alt_sinir:
        dallar.append({"yon": "yatay", "baslik": f"ARADA: {_f(alt_sinir)} ile {_f(ust_sinir)} arasında kalırsa",
                       "kosul": "Fiyat iki seviye arasında gidip geliyorsa.",
                       "eylem": "İşlem yok, bekle. Ortada alınırsa zarar kes uzak, hedef yakın kalır.", "plan": None, "adet": 0,
                       "alt": [], "yonetim": ""})
    elde = None
    if iptal_kisa:
        h = pl.get("tetik", pl.get("tepki"))
        elde = (f"Elindeyse: {_f(iptal_kisa)} altında günlük kapanışta çık"
                + (f"; {_f(h['hedef1'])} civarında yarısını satmak düşünülebilir." if h else "."))
    return {"fiyat": c, "dallar": dallar, "elde": elde, "carpan": carpan, "sermaye": sermaye, "risk_orani": RISK_ORANI,
            "not": ("Borsa zayıf: adetler yarıya indirildi." if piyasa_kirmizi else "")
                   + " Adet: zarar kese gelirse sermayenin %1'ini kaybettirecek miktar."}


# ---------------------------------------------------------------- analist çağrısı ile karşılaştırma (uygulama kendini analistle sınar)
def analist_karsilastir(x, tarih, giris, bist=True):
    """Analistin o günkü giriş fiyatı, uygulamanın AYNI GÜN (yalnız o güne kadarki veriyle) verdiği seviyelerle aynı yerde mi?
    Döner: {'eslesme': 'tepki'|'tetik'|'direnc'|'destek'|'farkli'|'veri yok', 'metin': ...}."""
    try:
        y = x[x.index <= pd.Timestamp(tarih)]
        if len(y) < 260:
            return {"eslesme": "veri yok", "metin": "veri yetersiz"}
        a = float(_atr(y).iloc[-1])
        kv = kisa_vade(y, a, bist=bist, olcum={})
        g = float(giris)
        for p in kv["planlar"]:
            if p["kod"] == "tepki" and p["bolge"]["alt"] - 0.25 * a <= g <= p["bolge"]["ust"] + 0.25 * a:
                return {"eslesme": "tepki", "metin": f"aynı yer: uygulamanın tepki bölgesi {_f(p['bolge']['alt'])}–{_f(p['bolge']['ust'])}"}
            if p["kod"] == "tetik" and abs(g - p["giris"]) <= 0.5 * a:
                return {"eslesme": "tetik", "metin": f"aynı yer: uygulamanın kırılım tetiği {_f(p['giris'])}"}
        bz = kv["bolgeler"]
        for b in bz["alt"]:
            if b["alt"] - 0.25 * a <= g <= b["ust"] + 0.25 * a:
                return {"eslesme": "destek", "metin": f"uygulamada destek {_f(b['alt'])}–{_f(b['ust'])} (plan yoktu)"}
        for b in bz["ust"]:
            if b["alt"] - 0.25 * a <= g <= b["ust"] + 0.25 * a:
                return {"eslesme": "direnc", "metin": f"uygulamada direnç {_f(b['alt'])}–{_f(b['ust'])} (plan yoktu)"}
        en = min(bz["alt"] + bz["ust"], key=lambda b: abs(b["orta"] - g), default=None)
        return {"eslesme": "farkli", "metin": "uygulamada bu fiyatta seviye yoktu"
                + (f" (en yakın {_f(en['orta'])})" if en else "")}
    except Exception as e:
        return {"eslesme": "veri yok", "metin": f"karşılaştırılamadı ({type(e).__name__})"}
