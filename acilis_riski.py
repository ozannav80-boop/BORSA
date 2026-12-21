"""Kapanıştan sonraki açılışa fiyat farkı. Gözlemdir, işlem kuralı üretmez."""
from math import isfinite
import numpy as np

from olcum.maliyet import KOMISYON, alis_fiyati, satis_fiyati
from tepki_motoru import _f


def gecmis(x, endeks):
    """120 açılış için bir önceki kapanış dahil 121 eşleşen işlem günü."""
    if endeks is None or len(x) < 121:
        return None
    d = x.tail(121)
    t = d.index
    if not t.is_unique or not t.is_monotonic_increasing or not t.equals(endeks.loc[:t[-1]].index[-121:]):
        return None
    fiyat = d[["Open", "High", "Low", "Close"]].to_numpy(dtype=float)
    if not np.isfinite(fiyat).all() or (fiyat <= 0).any():
        return None
    o, h, l, c = fiyat.T
    if (np.minimum(o, c) < l).any() or (np.maximum(o, c) > h).any():
        return None
    oran = o[1:] / c[:-1]
    i = int(oran.argmin())
    return dict(oran=oran.tolist(), ilk=t[1].strftime("%d.%m.%Y"), son=t[-1].strftime("%d.%m.%Y"),
                tarih=t[i+1].strftime("%d.%m.%Y"), onceki=float(c[i]), acilis=float(o[i+1]),
                en_dusuk=float(oran[i]-1), eksi=int((oran < 1).sum()))


def anlat(g):
    if not g:
        return "120 açılış için aynı takvimde yeterli geçerli fiyat yok."
    bas = f"{g['ilk']} – {g['son']} arasında 120 açılışın {g['eksi']} tanesi önceki kapanışın altındaydı."
    if not g["eksi"]:
        return bas + " Bu dönemde görülmeyen bir kayıp gelecekte yaşanabilir."
    return (bas + f" En sert aşağı açılış {g['tarih']} günü %{_f(100*g['en_dusuk'])}. "
            f"Önceki kapanış {_f(g['onceki'])} TL, açılış {_f(g['acilis'])} TL.")


def prova(g, giris, kapanis, sinir, adet, butce):
    """Her tarih ayrı bir gecedir. Fiyatlar birbirine zincirlenmez."""
    from analiz_motoru import yuvarla
    if not g or not all(isfinite(v) and v > 0 for v in (giris, kapanis, sinir, adet, butce)):
        return None
    if min(giris, kapanis) <= sinir:
        return None
    fiyatlar = [yuvarla(kapanis*k, True, -1) for k in g["oran"]]
    if min(fiyatlar) <= 0:
        return None
    alt = [f for f in fiyatlar if f < sinir]
    sonuc = dict(alt=len(alt), toplam=len(fiyatlar), en_dusuk=min(fiyatlar))
    if alt:
        maliyet = float(alis_fiyati(giris))*(1+KOMISYON)
        kayip = adet*(maliyet-float(satis_fiyati(min(alt)))*(1-KOMISYON))
        sonuc.update(kayip=kayip, asim=max(0., kayip-butce))
    return sonuc
