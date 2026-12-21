"""Kapanış bazlı gözlem ve örnek risk bütçesi. Emir veya yön kararı üretmez."""
from math import isfinite, floor

import numpy as np
import pandas as pd

from analiz_motoru import yuvarla, net_ro, KIRILIM_HACIM
from gostergeler import atr
from olcum.maliyet import KOMISYON, alis_fiyati, satis_fiyati


def kama(c):
    """Kaufman (10,2,30). İlk 10 kapanışın ortalamasıyla başlar."""
    hareket = c.diff().abs().rolling(10).sum()
    er = c.diff(10).abs().div(hareket.where(hareket > 0)).where(hareket != 0, 0)
    alpha = (2/31 + er.clip(0, 1) * (2/3 - 2/31)) ** 2
    ilk = c.rolling(10).mean().to_numpy()
    sonuc = np.full(len(c), np.nan)
    for i, (fiyat, hiz) in enumerate(zip(c.to_numpy(), alpha.to_numpy())):
        if i and isfinite(sonuc[i-1]) and isfinite(hiz):
            sonuc[i] = sonuc[i-1] + hiz * (fiyat - sonuc[i-1])
        else:
            sonuc[i] = ilk[i]
    return pd.Series(sonuc, index=c.index)


def seriler(x):
    c = x.Close
    k = kama(c)
    gen = atr(x, 14)
    tavan = x.High.shift(1).rolling(20).max()
    taban = x.Low.shift(1).rolling(20).min()
    v = x.get("Volume", pd.Series(np.nan, index=x.index))
    baz = v.where(v > 0).shift(1).rolling(20).mean()
    return pd.DataFrame(dict(kama=k, ust=k+gen, alt=k-gen, tavan=tavan, taban=taban,
                             hacim=v.where(v > 0)/baz, kir=c > tavan,
                             yon=(k > k.shift(5)) & (c > k)), index=x.index)


def olay(x, s):
    """İlk kırılım eşiğini üç seans sabit tut. Sonraki zirveyle geriye dönük değiştirme."""
    if len(x) < 21 or not np.isfinite(s.tavan.iloc[-1]):
        return None
    c = x.Close.iloc[-1]
    for i in range(max(20,len(x)-4),len(x)-1):
        if not s.kir.iloc[i]:
            continue
        esik = s.tavan.iloc[i]
        if (x.Close.iloc[i+1:-1] <= esik).any():
            continue
        if c <= esik:
            return "kayip", esik, f"{x.index[i]:%d.%m} kırılımı kapanışta geri verildi."
        if x.Low.iloc[-1] <= esik:
            return "test", esik, "Eski zirve bugün test edildi ve kapanışta korundu."
    r = s.iloc[-1]
    if r.kir:
        if not isfinite(r.hacim):
            return "eksik", r.tavan, "Zirve aşıldı. Hacim doğrulanamadı."
        if r.hacim < KIRILIM_HACIM:
            return "zayif", r.tavan, "Zirve aşıldı ama hacim eşiğin altında."
        return "kirilim", r.tavan, "Önceki 20 seansın zirvesi hacimle aşıldı."
    if x.High.iloc[-1] > r.tavan:
        return "fitil", r.tavan, "Zirve gün içinde aşıldı ancak kapanışta korunamadı."
    if c < r.taban:
        return "dip", r.taban, "Önceki 20 seansın dibinin altında kapanış."
    return "izle", r.tavan, "Önceki 20 seansın zirvesi aşılmadı."


def f(n):
    return f"{n:.2f}".replace(".", ",")


def incele(x, tarih, s=None):
    x = x.loc[:tarih]
    if len(x)<21 or x.index[-1]!=tarih or not x.index.is_unique or not x.index.is_monotonic_increasing:
        return None
    son = x.tail(21)
    if not (np.isfinite(son[["Low","Close","High"]]).all().all() and
            ((son.Low>0)&(son.Low<=son.Close)&(son.Close<=son.High)).all()):
        return None
    if s is None:
        s = seriler(x)
    s = s.loc[:tarih]
    kod, esik, metin = olay(x,s)
    r = s.iloc[-1]
    yon = "yükseldi" if r.kama>s.kama.iloc[-6] else "düştü" if r.kama<s.kama.iloc[-6] else "yatay kaldı"
    taraf = "üstünde" if x.Close.iloc[-1]>r.kama else "altında" if x.Close.iloc[-1]<r.kama else "ile aynı"
    v = f(r.hacim)+" kat" if isfinite(r.hacim) else "veri eksik"
    return dict(kod=kod, esik=yuvarla(esik), baslik=f(yuvarla(esik))+" TL · "+metin,
                detay=[f"Kaufman ortalaması {f(yuvarla(r.kama))} TL. Son 5 seansta {yon}. Kapanış ortalamanın {taraf}.",
                       f"Önceki 20 seans · Dip {f(yuvarla(r.taban))} TL · Zirve {f(yuvarla(r.tavan))} TL.",
                       f"Hacim önceki 20 seansa göre {v}. Kırılım eşiği {f(KIRILIM_HACIM)} kat.",
                       "Kesikli bantlar Kaufman ortalamasına bir ATR eklenip çıkarılarak çizilir. Kırılım sonrası eski zirve 3 seans izlenir."])


def boyut(nakit, butce, giris, stop, ilk):
    """Varsayımsal giriş. İlk engele oran ve iki yönde maliyetli adet sınırı."""
    if not all(isfinite(v) and v>0 for v in (nakit,butce,giris,stop,ilk)) or not stop<giris<ilk:
        return None
    maliyet = float(alis_fiyati(giris))*(1+KOMISYON)
    fark = maliyet - float(satis_fiyati(stop))*(1-KOMISYON)
    adet = floor(min(nakit/maliyet,butce/fark))
    return dict(adet=adet, risk=adet*fark, tutar=adet*maliyet, oran=net_ro(giris,stop,ilk))


def tarama(kodlar, endeks, tarih, yukle):
    """Aynı takvimdeki hisseleri endekse göre 20 seanslık farkla sırala."""
    e = endeks.loc[:tarih].tail(20+1)
    if len(e)<21 or e.index[-1]!=tarih or not (e.Close>0).all():
        return [],list(kodlar)
    sonuc, eksik = [], []
    for kod in kodlar:
        x = yukle(kod)
        if x is None or not x.loc[:tarih].tail(21).index.equals(e.index):
            eksik.append(kod)
            continue
        x = x.loc[:tarih]
        s = seriler(x)
        b = incele(x,tarih,s)
        if not b:
            eksik.append(kod)
            continue
        fark = 100*(x.Close.iloc[-1]/x.Close.iloc[-21]-e.Close.iloc[-1]/e.Close.iloc[0])
        sonuc.append({"Hisse":kod.removesuffix(".IS"),"Fark (puan)":round(float(fark),2),
                      "KAMA üstü ve yükseliyor":"Evet" if s.yon.iloc[-1] else "Hayır",
                      "Kapanış gözlemi":b["baslik"]})
    return sorted(sonuc,key=lambda r:-r["Fark (puan)"]),eksik
