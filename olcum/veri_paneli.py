"""Yeni ölçümlerin (Aşama 2–3) ortak veri paneli. Canlı modüllere dokunmaz; gostergeler/siralama/kurulumlar'ı okur.

- Evren: `evren_tarihce.csv` — her yıl, bir önceki yılın son günü o güne kadarki veriyle en likit 30 hisse (ANA evren);
  karşılaştırma için bugünkü 31 hisse (`olcum.evren.BIST`, "eski evren").
- Veri: `veri_duzelt.temiz_veri` (kalıcı büyük sıçramalar geriye doğru düzeltilmiş kopya) + gerçek fiyat çarpanı.
- Endeks: XU100; dolar bazı: XU100 / USDTRY. USDTRY'nin saat bilgisi atılır.
- Momentum ilk-5: her ay sonu, o günün evreninde `siralama.puan_tablosu` (beş işaret, eşit ağırlık) ile en güçlü 5
  hisse; liste ay sonu kapanışında bilinir, sonraki ay sonuna kadar geçerlidir.
Her kolon t günü için yalnızca t'ye kadarki veriyle hesaplanır.
"""
import numpy as np
import pandas as pd

import siralama as S
from gostergeler import atr, ema, gercek_aralik, gostergeler, rsi
from olcum.altyapi import supheli_gunler
from olcum.evren import BIST
from olcum.veri_duzelt import bolunmeler, ham_oku, temiz_veri
from rejim import hizala, rejim_serisi

KOK_BAS = pd.Timestamp("2017-01-01")


def tarihce():
    from olcum.denetim import TARIHCE
    t = pd.read_csv(TARIHCE)
    t["secim_tarihi"] = pd.to_datetime(t["secim_tarihi"])
    return t


def gun_normal(s):
    s = s.copy()
    idx = pd.DatetimeIndex(s.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    s.index = idx.normalize()
    return s[~s.index.duplicated(keep="last")].sort_index()


def piyasa():
    """XU100 OHLC, USDTRY kapanış ve XU100 dolar bazı (aynı takvim: XU100 günleri)."""
    xu = ham_oku("XU100.IS")
    u = gun_normal(pd.read_parquet(__import__("olcum.veri_indir", fromlist=["ONBELLEK"]).ONBELLEK / "USDTRY=X_1d.parquet"))
    usd = hizala(u["Close"], xu.index)
    xu = xu.copy()
    xu["USD"] = usd
    xu["XU_USD"] = xu["Close"] / usd
    xu["XU_USD_SMA200"] = xu["XU_USD"].rolling(200).mean()
    xu["REJIM_USD"] = (xu["XU_USD"] > xu["XU_USD_SMA200"]).where(xu["XU_USD_SMA200"].notna())
    r = np.log(xu["Close"]).diff()
    xu["VOL20"] = r.rolling(20).std() * np.sqrt(252)
    xu["VOL_YUZDELIK"] = xu["VOL20"].rolling(500, min_periods=250).rank(pct=True)
    xu["USD20"] = usd.pct_change(20)
    return xu


def hisse_hazirla(d, xu):
    """Düzeltilmiş OHLCV → gösterge ve kural kolonları."""
    x = gostergeler(d[["Open", "High", "Low", "Close", "Volume"]])
    c, h, l, v = x["Close"], x["High"], x["Low"], x["Volume"]
    x["EMA20"], x["EMA13"] = ema(c, 20), ema(c, 13)
    x["RSI2"] = rsi(c, 2)
    x["SMA5"], x["SMA150"] = c.rolling(5).mean(), c.rolling(150).mean()
    tr = gercek_aralik(x)
    x["ATR5"], x["ATR50"] = tr.rolling(5).mean(), tr.rolling(50).mean()
    rng = h - l
    x["NR7"] = rng <= rng.rolling(7).min()
    x["HACIM_ORAN"] = v / v.rolling(20).mean().shift(1).replace(0, np.nan)
    rj = rejim_serisi(x)
    x["EGIM200"], x["ATR_YUZDE"] = rj["EGIM200"], rj["ATR_YUZDE"]
    x["MOM_12_1"] = c.shift(21) / c.shift(252) - 1
    ec = hizala(xu["Close"], x.index)
    x["XU_ACILIS"], x["XU_KAPANIS"] = hizala(xu["Open"], x.index), ec
    x["USD"] = hizala(xu["USD"], x.index)
    for n in (20, 63, 126, 252):
        x[f"RS{n}"] = c.pct_change(n) - ec.pct_change(n)
    return x


def panel(semboller=None, bilgi=True):
    """{sembol: DataFrame} (düzeltilmiş veri + kolonlar + CARPAN + SUPHELI), piyasa tablosu, tarihçe."""
    tar = tarihce()
    if semboller is None:
        semboller = sorted(set(tar[tar.sira <= 30].sembol) | set(BIST))
    xu = piyasa()
    sp = bolunmeler(semboller)
    out = {}
    for s in semboller:
        r = temiz_veri(s, sp)
        if r is None:
            continue
        d, carpan, duz = r
        d = d[d.index >= KOK_BAS]
        if len(d) < 300:
            continue
        x = hisse_hazirla(d, xu)
        x["CARPAN"] = carpan.reindex(x.index).to_numpy()
        x["SUPHELI"] = supheli_gunler(x, s)
        out[s] = x
    if bilgi:
        print(f"Panel: {len(out)} hisse", flush=True)
    return out, xu, tar


def evren_listesi(tar, t, n=30):
    """t günü geçerli tarihsel evren: seçim tarihi ≤ t olan en son yılın listesi."""
    gecerli = tar[(tar.secim_tarihi <= pd.Timestamp(t)) & (tar.sira <= n)]
    if gecerli.empty:
        return []
    y = gecerli.yil.max()
    return list(gecerli[gecerli.yil == y].sembol)


def evren_maskesi(p, tar, n=30):
    """{sembol: bool Series} — o gün tarihsel likit-n evreninde mi."""
    out = {}
    yillar = sorted(tar.yil.unique())
    for s, x in p.items():
        m = pd.Series(False, index=x.index)
        for y in yillar:
            sec = tar[(tar.yil == y) & (tar.sira <= n)]
            if s in set(sec.sembol):
                a = sec.secim_tarihi.iloc[0]
                b = tar[tar.yil == y + 1].secim_tarihi.iloc[0] if (tar.yil == y + 1).any() else pd.Timestamp("2100-01-01")
                m[(x.index > a) & (x.index <= b)] = True
        out[s] = m
    return out


def momentum_listeleri(p, tar=None, sabit_evren=None, ilk_n=S.ILK_N):
    """Ay sonu → ilk-5 listesi. Evren: sabit_evren verilirse o liste, yoksa o günün tarihsel likit-30'u."""
    takvim = pd.DatetimeIndex(sorted(set().union(*[x.index for x in p.values()])))
    aylar = S.ay_sonlari(takvim[takvim >= pd.Timestamp("2017-12-01")])
    out = {}
    for a in aylar:
        ev = sabit_evren if sabit_evren is not None else evren_listesi(tar, a)
        oz = {s: p[s] for s in ev if s in p}
        tab = S.gun_tablosu(oz, a)
        if tab.empty:
            out[a] = []
            continue
        pt = S.puan_tablosu(tab).dropna(subset=["puan"])
        out[a] = list(pt.index[:ilk_n])
    return out


def ilk5_maskesi(p, listeler):
    """{sembol: bool Series} — t günü (kapanışta bilinen) en son ay sonu listesinde mi."""
    aylar = pd.DatetimeIndex(sorted(listeler))
    out = {}
    for s, x in p.items():
        k = np.searchsorted(aylar.values, x.index.values, side="right") - 1
        m = np.zeros(len(x), bool)
        for i, j in enumerate(k):
            if j >= 0 and s in listeler[aylar[j]]:
                m[i] = True
        out[s] = pd.Series(m, index=x.index)
    return out
