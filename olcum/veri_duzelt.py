"""Ölçüm kopyası için veri düzeltme (Aşama 0b). Canlı panelin verisine ve fonksiyonlarına dokunmaz.

Sorun: yfinance BIST verisinde bazı bedelsiz sermaye artırımları / bölünmeler fiyata yansıtılmamış (ör. HEKTS 09.09.2024
tek günde %−65, KONTR 01.12.2025 %−49) ya da yanlış güne yansıtılmış (CCOLA). Borsa İstanbul'da günlük fiyat sınırı
±%10 olduğundan bu büyüklükte tek günlük hareket gerçek değildir.

Ölçüm kopyasında yapılan:
  1. Tek günde %−35'ten büyük düşüş ya da %+50'den büyük artış ve sonraki 3 günde geri dönmüyorsa (seviye kalıcı
     değişmiş) → kurumsal işlem sayılır; o günden ÖNCEKİ fiyatlar oranla geriye doğru düzeltilir (hacim ters oranla).
     Oran = kapanış_t / kapanış_{t−1}: o günün gerçek getirisi sıfır varsayılır (hata en fazla ±%10).
  2. Geri dönen sıçramalar (ör. tek günlük hatalı fiyat) düzeltilmez; `altyapi.supheli_gunler` (±%10,5) zaten o günü
     içeren işlem pencerelerini dışarıda bırakır.
  3. Gerçek fiyat (fiyat adımı kayması için): düzeltilmiş fiyat × (sonraki bölünmelerin ve 1. maddedeki düzeltmelerin
     çarpımı). Temettü düzeltmesi geri alınmaz (gerçek fiyat biraz düşük tahmin edilir → kayma biraz fazla sayılır,
     temkinli taraf).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.veri_indir import ONBELLEK, _dosya

DUSUS_ESIK, ARTIS_ESIK = -0.35, 0.50
GERI_DONUS_GUN, GERI_DONUS_PAY = 3, 0.5
BOLUNME_DOSYA = ONBELLEK / "bolunmeler.json"


def ham_oku(sembol):
    f = _dosya(sembol, "1d")
    if not f.exists():
        return None
    d = pd.read_parquet(f)
    d = d.copy()
    idx = pd.DatetimeIndex(d.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    d.index = idx.normalize()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    return d.dropna(subset=["Close"])


def buyuk_sicramalar(d):
    """[(tarih, getiri, kalici_mi, oran)] — %−35 / %+50 eşiğini aşan günler."""
    c = d["Close"].to_numpy(float)
    r = np.r_[np.nan, c[1:] / c[:-1] - 1]
    out, gecici = [], []
    for i in np.flatnonzero((r < DUSUS_ESIK) | (r > ARTIS_ESIK)):
        oran = c[i] / c[i - 1]
        ileri = c[i + 1:i + 1 + GERI_DONUS_GUN]
        # geri döndü: sonraki günlerden biri sıçrama öncesine, sıçramanın yarısından fazla yaklaştı
        geri = len(ileri) > 0 and np.any(np.abs(np.log(ileri / c[i - 1])) < GERI_DONUS_PAY * abs(np.log(oran)))
        # bu sıçrama, birkaç gün önceki geçici bir hatanın geri dönüşü mü?
        donus = any(0 < i - j <= GERI_DONUS_GUN for j in gecici)
        if geri:
            gecici.append(i)
        out.append((d.index[i], float(r[i]), not (geri or donus), float(oran)))
    return out


def duzelt(d):
    """Kalıcı büyük sıçramaları geriye doğru düzeltir. Dönüş: (düzeltilmiş kopya, [(tarih, oran)])."""
    x = d.astype(float)
    duz = []
    for t, r, kalici, oran in buyuk_sicramalar(d):
        if not kalici:
            continue
        m = x.index < t
        for k in ("Open", "High", "Low", "Close"):
            x.loc[m, k] = x.loc[m, k] * oran
        if "Volume" in x:
            x.loc[m, "Volume"] = x.loc[m, "Volume"] / oran
        duz.append((t, oran))
    return x, duz


def bolunmeler(semboller, yenile=False):
    """yfinance bölünme kayıtları {sembol: [(tarih, oran)]}; önbellekten, eksikse indirir."""
    kayit = {}
    if BOLUNME_DOSYA.exists():
        kayit = json.loads(BOLUNME_DOSYA.read_text(encoding="utf-8"))
    eksik = [s for s in semboller if yenile or s not in kayit]
    if eksik:
        import yfinance as yf
        for s in eksik:
            try:
                sp = yf.Ticker(s).splits
                kayit[s] = [(str(pd.Timestamp(i).tz_localize(None).date()) if pd.Timestamp(i).tz is not None
                             else str(pd.Timestamp(i).date()), float(v)) for i, v in sp.items()]
            except Exception:
                kayit[s] = None
        BOLUNME_DOSYA.write_text(json.dumps(kayit, ensure_ascii=False), encoding="utf-8")
    return kayit


def gercek_carpan(index, bolunme, duzeltme):
    """Her gün için düzeltilmiş fiyatı gerçek (o günkü) fiyata çeviren çarpan: o günden SONRAKİ bölünme oranlarının ve
    kalıcı sıçrama düzeltmelerinin çarpımı (bölünme oranı 2 → eski fiyat 2 katı)."""
    idx = pd.DatetimeIndex(index)
    f = np.ones(len(idx))
    duz = [(pd.Timestamp(t), 1.0 / float(o)) for t, o in (duzeltme or []) if o and o > 0]
    olay = list(duz)
    for t, v in (bolunme or []):
        t, v = pd.Timestamp(t), float(v or 0)
        if v <= 0:
            continue
        # aynı olay hem yfinance kaydında hem bizim düzeltmemizde varsa (tarihi kaymış kayıt, ör. CCOLA) iki kez sayma
        if any(abs((t - td).days) <= 30 and abs(np.log(v) - np.log(vd)) < 0.3 for td, vd in duz):
            continue
        olay.append((t, v))
    for t, v in olay:
        if v < 0.01:          # yfinance'in 2005 YTL geçişi kaydı (0,001) gibi ölçüm dönemi dışı garip kayıtlar
            continue
        f[idx < t] *= v
    return pd.Series(f, index=idx)


def temiz_veri(sembol, bolunme_kaydi=None):
    """Ölçüm için: (düzeltilmiş OHLCV, gerçek fiyat çarpanı, düzeltme listesi). Veri yoksa None."""
    d = ham_oku(sembol)
    if d is None or len(d) < 50:
        return None
    x, duz = duzelt(d)
    sp = (bolunme_kaydi or {}).get(sembol) if bolunme_kaydi is not None else None
    return x, gercek_carpan(x.index, sp, duz), duz
