"""Seviye kartı: teknik.py'nin bulduğu bölgelere bir analistin soracağı soruların cevabını ekler.

Bölge ve puan burada DEĞİŞMEZ (ölçülen hal korunur). Eklenenler: güç adı, uzaklık, dokunuş ve tepki, rol değişimi, fiyatın bölgede
geçirdiği süre, hacim, haftalık karşılığı, tazelik, geçerlilik ve ölçülmüş olasılık (varsa).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from kurum import teknik as T
from kurum.veri_motoru import adima_yuvarla, fiyat_adimi
from piyasa_yapisi import haftalik_veri

GUC = ("zayıf", "orta", "güçlü")
EN_COK = 5


def guc_sinifi(p: float) -> int:
    return int(np.searchsorted(T.ESIK[T.SURUM][1:], p, side="right"))


YENI_GUN = 5


def yeni_uc(x: pd.DataFrame, alt: float, ust: float, yn: int) -> bool:
    """Bölge yalnız son günlerin yeni dibi (ya da zirvesi) mi? Daha önce bir yıl boyunca oraya hiç inilmediyse (çıkılmadıysa) orada alıcı ya da satıcı henüz görülmemiştir
    (DOAS 23.12.2026: günün kendi dibi 96,65 "destek" yazıyordu)."""
    once, son = x.iloc[:-YENI_GUN], x.iloc[-YENI_GUN:]
    return bool(len(once) and (once["Low"].min() > ust + 1e-9 >= son["Low"].min() if yn < 0 else once["High"].max() < alt - 1e-9 <= son["High"].max()))


def uc_adi(x: pd.DataFrame, alt: float, ust: float, yn: int) -> str | None:
    """Son günlerden önceki bir yılda hiç işlem görmemiş bölge: 'dip' / 'zirve' (son günlerin ucu) ya da 'bos' (yalnız üstünden atlanmış boşluk). Yoksa None.
    Yeni zirvesine çıkan hissede o zirve fiyatın altında kalınca "zayıf destek" yazıyordu (CWENE, TOASO 30.01.2026: 322,25–326); orada alıcı henüz görülmemiştir."""
    if yeni_uc(x, alt, ust, yn):
        return "dip" if yn < 0 else "zirve"
    once, pay = x.iloc[:-YENI_GUN], 1e-9
    if not len(once) or not (once["High"].max() < alt - pay if yn < 0 else once["Low"].min() > ust + pay):
        return None
    return "zirve" if yn < 0 and ust >= x["High"].max() - pay else "dip" if yn > 0 and alt <= x["Low"].min() + pay else "bos"


def _dokunus(x: pd.DataFrame, alt: float, ust: float, a: float, yn: int) -> dict:
    """Son bir yılda bölgeye ayrı ayrı gelişler, YÖNÜYLE. Direnç için alttan, destek için üstten gelişler sayılır; ters yönden gelişler ayrı tutulur.
    Fiyat bölgeyi kapanışla geçip kopmadan geri yoklarsa bu öbür yönden yeni bir geliştir (YKBNK 23.12.2026: 32,96 altına inip beş gün alttan dönmüştü, "belirgin satış yemedi" yazıyordu).
    döndü: 5 günde en az 1 ATR geri; geçti: 5 günde bölgenin öbür yanında kapanış. Son 5 gündeki gelişin sonucu 'bekleyen'dir."""
    h, l, c, v = (x[k].to_numpy(float) for k in ("High", "Low", "Close", "Volume"))
    ic = (l <= ust) & (h >= alt)
    n, don, gec, bek, son = {1: 0, -1: 0}, {1: 0, -1: 0}, {1: 0, -1: 0}, {1: 0, -1: 0}, None
    k = None
    for i in np.flatnonzero(ic):
        if i == 0:
            continue
        y = -1 if c[i - 1] > ust else 1 if c[i - 1] < alt else 0                    # 1: alttan geldi, -1: üstten geldi
        if ic[i - 1] and (k is None or y in (0, k)):                              # aynı ziyaret sürüyor
            continue
        son, k = x.index[i], y or 1
        n[k] += 1
        for q in c[i:i + 6]:                                                      # hangisi önce olduysa o
            if k * (q - (ust if k > 0 else alt)) > .25 * a:
                gec[k] += 1
                break
            if k * ((alt if k > 0 else ust) - q) >= a:
                don[k] += 1
                break
        else:
            bek[k] += i + 5 >= len(c)
    ort = v.mean()
    igne = int((((h > ust) & (c < alt)) | ((l < alt) & (c > ust))).sum())                  # iğne aştı, kapanış geri döndü
    yan = np.where(c > ust, 1, np.where(c < alt, -1, 0))
    yan = yan[yan != 0]
    return dict(gelis=n[yn], tepki=don[yn], gecti=gec[yn], bekleyen=bek[yn], ters_gelis=n[-yn], ters_tepki=don[-yn], igne=igne, delik=int((np.diff(yan) != 0).sum()), son=son,
                rol_degisti=bool(don[1] and don[-1]), kalma=int(((c >= alt) & (c <= ust)).sum()), hacim=float(v[ic].mean() / ort) if ic.any() and ort > 0 else None)


def kart(x: pd.DataFrame, i: int, b: dict, yn: int, haftalik: list[float], prof: dict | None, yuvarla: bool = True) -> dict:
    r = x.iloc[i]
    c, a = float(r["Close"]), float(r["ATR"])
    g = x.iloc[max(0, i - T.PENCERE):i + 1]
    yakin = b["alt"] if yn > 0 else b["ust"]
    neden = list(b["neden"])
    hft = any(b["alt"] <= z <= b["ust"] for z in haftalik)                        # yalnız bölgenin içindeki haftalık dönüş; geniş pay hemen her bölgeyi işaretliyordu
    if hft:
        neden.append("haftalık grafikte de dönüş yeri")
    if prof:
        for ad, z in (("en çok işlem gören fiyat", prof["poc"]), ("yoğun işlem alanının üst sınırı", prof["vah"]), ("yoğun işlem alanının alt sınırı", prof["val"])):
            if b["alt"] - .25 * a <= z <= b["ust"] + .25 * a:
                neden.append(ad)
    s = guc_sinifi(b["puan"])
    # desteğin üst kenarı aşağı yuvarlanır: geri çekilme planının giriş fiyatı da öyledir, ekranda ikisi aynı sayı olur (22.12.2026: 5.939,99 desteği, 5.939,98 giriş)
    al, us = (adima_yuvarla(b["alt"], -1), adima_yuvarla(b["ust"], 1 if yn > 0 else -1)) if yuvarla else (b["alt"], b["ust"])
    if yuvarla and yn > 0 and al <= c:                                          # yuvarlama bölgeyi fiyatın öbür yanına taşımasın
        al = adima_yuvarla(b["alt"], 1)
        if al <= c + 1e-9 < us:                                                 # alt kenar fiyatın tam üstüne yuvarlandıysa direnç bir sonraki kademeden başlar
            al = adima_yuvarla(c + .5 * fiyat_adimi(c), 1)
    al, us = min(al, us), max(al, us)
    d = _dokunus(g, al, us, a, yn)                                               # sayım ekranda yazan bölgeyle yapılır: grafikten elle sayan aynı sayıyı bulur
    return dict(alt=al, ust=us, merkez=(al + us) / 2, yon=yn, uzaklik=yakin / c - 1, atr_uzaklik=abs(yakin - c) / a, puan=b["puan"], sinif=s, guc=GUC[s], eski=bool(b.get("eski")), uc=(uc := None if b.get("eski") else uc_adi(g, al, us, yn)), yeni=uc in ("dip", "zirve"), neden=list(dict.fromkeys(neden)), haftalik=hft, **d,
                gecerli="taze" if d["son"] is not None and (x.index[i] - d["son"]).days <= 90 else "eski" if d["son"] is not None else "henüz sınanmadı")


def eski_seviyeler(x: pd.DataFrame, i: int, yn: int, sinir: float, adet: int) -> list[dict]:
    """Bir yıllık pencerede o yanda yer kalmadıysa (yeni dip ya da zirve) daha eski haftalık dönüşler. Yalnız harita: puanı ara seviye kadardır, plan kurulmaz."""
    w = haftalik_veri(x.iloc[:max(0, i - T.PENCERE) + 1][["Open", "High", "Low", "Close", "Volume"]])
    a, v = float(x["ATR"].iloc[i]), []
    for s, y in ((w["High"], 1), (w["Low"], -1)):
        q = s * y
        v += s[(q == q.rolling(5, center=True).max())].tolist()
    v = sorted((z for z in v if yn * (z - sinir) > .5 * a), key=lambda z: yn * z)
    out: list[dict] = []
    while v and len(out) < adet:
        g = [z for z in v if yn * (z - v[0]) <= T.BOLGE_ATR * a]
        if len(g) >= 2:                                                           # tek seferlik uç değil, en az iki dönüş
            out.append(dict(alt=min(g), ust=max(g), puan=T.ESIK[T.SURUM][0], donus=len(g), eski=True, neden=[f"bir yıldan eski {len(g)} haftalık dönüş"]))
        v = [z for z in v if z not in g]
    return out


def _ayir(l: list[dict], yn: int) -> list[dict]:
    """Fiyat adımına yuvarlanınca üst üste binen komşu bölgeleri ayırır (ADESE 0,43 TL: 0,47–0,48 ile 0,47–0,50). Yer kalmayan bölge düşer; yakın olan kalır."""
    out: list[dict] = []
    for b in l:
        if out and yn > 0 and b["alt"] < out[-1]["ust"]:
            b = {**b, "alt": out[-1]["ust"]}
        elif out and yn < 0 and b["ust"] > out[-1]["alt"]:
            b = {**b, "ust": out[-1]["alt"]}
        if out and b["ust"] <= b["alt"] and b["alt"] in (out[-1]["alt"], out[-1]["ust"]):
            continue
        out.append({**b, "merkez": (b["alt"] + b["ust"]) / 2})
    return out


def harita(x: pd.DataFrame, i: int | None = None, prof: dict | None = None, yuvarla: bool = True) -> dict:
    """Bütün destek ve dirençler, yakından uzağa; her yanda en çok 5."""
    i = len(x) - 1 if i is None else i
    dr, ds, _ = T.seviyeler(x, i, T.ESIK[T.SURUM][0])
    c, a = float(x["Close"].iloc[i]), float(x["ATR"].iloc[i])
    for bs, yn in ((dr, 1), (ds, -1)):
        if len(bs) < 2:
            bs += eski_seviyeler(x, i, yn, (bs[-1]["ust" if yn > 0 else "alt"] if bs else c), 2 - len(bs))
    w = haftalik_veri(x.iloc[:i + 1][["Open", "High", "Low", "Close", "Volume"]]).tail(104)
    hz = []
    for v, y in ((w["High"], 1), (w["Low"], -1)):
        s = v * y
        hz += v[(s == s.rolling(5, center=True).max())].tolist()
    orta = T.ESIK[T.SURUM][1]

    def sec(bs: list[dict]) -> list[dict]:
        """En yakın 5 bölge; planın dayandığı ilk orta/güçlü bölge daha uzaktaysa o da listede olur, yoksa plan ekranda olmayan bir yere kurulmuş görünür (ons gümüş 21.12.2026: 57,25)."""
        k = bs[:EN_COK]
        return k if any(b["puan"] >= orta for b in k) else k + [b for b in bs[EN_COK:] if b["puan"] >= orta][:1]
    d, s = [kart(x, i, b, 1, hz, prof, yuvarla) for b in sec(dr)], [kart(x, i, b, -1, hz, prof, yuvarla) for b in sec(ds)]
    if not yuvarla:
        return dict(direnc=d, destek=s)
    # fiyata kuruş altı farkla yapışık çizgi yuvarlanınca fiyatın kendisi olur: orası direnç değildir (HEKTS 06.01.2026: 3,19 hem destek hem direnç yazıyordu)
    d = [b for b in d if b["ust"] > c + 1e-9]
    # fiyatın iki katından yukarıdaki ya da yarısından aşağıdaki yer bugünün haritası değildir (RALYH 400'den 4'e indi, 5,66'da 165 "direnç" görünüyordu)
    return dict(direnc=[b for b in _ayir(d, 1) if b["alt"] <= 2 * c], destek=[b for b in _ayir(s, -1) if b["ust"] >= .5 * c])
