"""Veri motoru: fiyat tablosunu denetler, açık mumu ayırır, güvenilir olup olmadığını söyler.

Kaynak yfinance günlük verisidir: 15 dakika kadar gecikmelidir, emir defteri ve gerçek işlem akışı İÇERMEZ.
Fiyat adımı tablosu olcum/maliyet.py'dedir. Bilinmeyen borsa kuralı burada uydurulmaz.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import TypedDict

import numpy as np
import pandas as pd

from enstruman import son_mum_kesin
from kurum.pazar import etkin, fiyat_adimi, hacimli
from olcum.veri_duzelt import buyuk_sicramalar

KOLON = ["Open", "High", "Low", "Close", "Volume"]
EN_AZ_GUN = 260            # 200 günlük ortalama ve eğimi için
BOSLUK_GUN, DONUK_GUN = 12, 5   # takvim günü / işlem günü
KAPANIS = (18, 30)         # BIST kapanış seansı 18.10'da biter; Yahoo yaklaşık 15 dk gecikmeli olduğu için gün 18.30'a kadar açık sayılır (enstruman.py ile aynı)
FIYAT_SINIRI = 0.10        # Yıldız ve Ana Pazar günlük fiyat marjı, baz fiyat = önceki kapanış, içeri yuvarlanır (borsaistanbul.com pazarlar ve
                           # piyasa işleyişi sayfaları, 22.12.2026'da okundu; "ikinci bir duyuruya kadar" geçerli). Alt Pazar vb. farklı olabilir.


class VeriRaporu(TypedDict):
    yeterli: bool
    kalite: str            # iyi / orta / zayıf
    notlar: list[str]
    acik_mum: dict | None
    acik_gun: pd.Timestamp | None
    son_gun: pd.Timestamp | None
    gun: int
    hacim_var: bool
    canli: bool            # son mum bugünün açık mumu ve okumaya katıldı


def simdi_tr() -> datetime:
    return (datetime.now(timezone.utc) + timedelta(hours=3)).replace(tzinfo=None)


def adima_yuvarla(fiyat: float, yon: int = 0) -> float:
    """Fiyatı BIST fiyat adımına oturtur. yon: +1 yukarı, -1 aşağı, 0 en yakın."""
    a = fiyat_adimi(fiyat)
    k = fiyat / a
    n = np.ceil(k - 1e-6) if yon > 0 else np.floor(k + 1e-6) if yon < 0 else np.round(k)
    return round(float(n * a), 2 if a >= .01 else max(4, int(np.ceil(-np.log10(a)))))


def fiyat_sinirlari(kapanis: float) -> tuple[float, float]:
    """Ertesi gün görülebilecek en düşük ve en yüksek fiyat (taban, tavan). Temettü ya da bölünme günü baz fiyat değişir."""
    return adima_yuvarla(kapanis * (1 - FIYAT_SINIRI), 1), adima_yuvarla(kapanis * (1 + FIYAT_SINIRI), -1)


def capraz(x: pd.DataFrame, saatlik: pd.DataFrame | None, gun: int = 20) -> dict | None:
    """Son günlerin günlük mumu, aynı günün 60 dakikalık mumlarından kurulanla uyuşuyor mu? İki akış da Yahoo'dandır: bağımsız ikinci kaynak değildir."""
    if saatlik is None or not len(saatlik):
        return None
    g = saatlik.groupby(saatlik.index.normalize()).agg({"High": "max", "Low": "min", "Close": "last"})
    o = x[["High", "Low", "Close"]].join(g, rsuffix="_s", how="inner").tail(gun)
    if len(o) < 5:
        return None
    f = pd.concat([(o[k + "_s"] / o[k] - 1).abs() for k in ("High", "Low", "Close")], axis=1).max(axis=1)
    return dict(gun=len(o), uyusan=int((f <= .015).sum()), kotu=[f"{t:%d.%m.%Y}" for t in f.index[f > .015]])


def temettuler(d: pd.DataFrame | None, son: pd.Timestamp) -> list[dict]:
    """Son bir yılın temettüleri: [{tarih, tutar, oran}]. oran = tutar / önceki kapanış. Kaynakta 'Dividends' sütunu yoksa boş."""
    if d is None or "Dividends" not in d.columns:
        return []
    ix = pd.DatetimeIndex(d.index)
    ix = (ix.tz_localize(None) if ix.tz is not None else ix).normalize()
    v, c = d["Dividends"].fillna(0).to_numpy(float), d["Close"].ffill().to_numpy(float)
    return [dict(tarih=ix[i], tutar=float(v[i]), oran=float(v[i] / c[i - 1])) for i in np.flatnonzero(v > 0)
            if i and son - pd.Timedelta(days=370) <= ix[i] <= son and c[i - 1] > 0 and v[i] / c[i - 1] < .5]


def temettulu(x: pd.DataFrame, tm: list[dict]) -> pd.DataFrame:
    """Getiri kıyası için: temettüden önceki fiyatlar temettü kadar aşağı çekilir (ölçümlerdeki düzeltilmiş fiyatla aynı)."""
    if not tm:
        return x
    x = x.copy()
    for q in tm:
        x.loc[x.index < q["tarih"], ["Open", "High", "Low", "Close"]] *= 1 - q["oran"]
    return x


def kirintisiz(f: pd.DataFrame) -> pd.DataFrame:
    """Kaynağın 32 bitlik sayı kırıntısını siler: 75,80000305 -> 75,80. Kırıntı kalırsa tam kapanış fiyatındaki eski dönüş, kaynağa göre bir gün destek bir gün direnç
    sayılıyordu (CCOLA 22.12.2026: liste 72,40, hisse sayfası 74,55). Bölünmeyle küsuratlanmış gerçek fiyatlara dokunulmaz."""
    r = f.round(2)
    return f.where((f - r).abs() > 4e-7 * f.abs(), r)


KAPANIS_PAYI = 0.03            # BIST: günlük hacmin kapanış seansındaki payı; gün içi mumlarda hiç yoktur (28.12.2026: 5 dakikalık toplam / günlük = 0,97)
PAY_GUN, PAY_EN_AZ = 20, 0.15     # gün sonu hacmi: son 20 günün aynı saatteki payından; günün hacminin %15'i geçilmeden tahmin yapılmaz


def _ilk_mum_eksigi(saatlik: pd.DataFrame, yerel: pd.DatetimeIndex, gunluk: pd.Series) -> pd.Series:
    """Yahoo, BIST'in ilk saatlik mumunun (09.30-10.30; içinde 10.00-10.30 işlemi var) hacmini hep 0 verir. Günün en yoğun yarım saati sayılmayınca gün sonu tahmini
    saat 13.00'te gerçeğin ortanca 1,5 katı çıkıyordu (39 gün x 50 hisse; bu düzeltmeyle 1,00). Eksik = günlük hacim - saatlik toplam - kapanış seansı. İlk mumu 09.30 olmayan ya da hacmi dolu günde 0."""
    v, gun = saatlik["Volume"].fillna(0).to_numpy(float), yerel.normalize()
    bos = pd.Series((yerel.hour * 60 + yerel.minute == 570) & (v == 0), index=gun).groupby(level=0).any()
    top = pd.Series(v, index=gun).groupby(level=0).sum()
    return (gunluk * (1 - KAPANIS_PAYI) - top.reindex(gunluk.index)).clip(lower=0).where(bos.reindex(gunluk.index, fill_value=False), 0).fillna(0)


def gun_sonu_hacmi(x: pd.DataFrame, saatlik: pd.DataFrame | None, an: pd.Timestamp | None, surekli: bool = False) -> tuple[pd.DataFrame, float | None]:
    """Açık günün yarım hacmini gün sonuna taşır: bu saate kadar olağan günlük hacmin ne kadarı işlem görüyorsa ona bölünür. Yoksa öğlen her hisse "hacimsiz" görünürdü.
    Dönüş: (tablo, pay). Pay bilinmiyorsa günün hacmi son 20 günün ortalaması yazılır (ne destek ne engel sayılır) ve pay None'dur. surekli: kriptoda kaynak zaten son 24 saatin hacmini verir."""
    if len(x) < PAY_GUN + 1 or surekli:
        return x, 1.0 if surekli else None
    pay, ix = None, pd.DatetimeIndex(x.index)
    gunler = (ix.tz_localize(None) if ix.tz is not None else ix).normalize()
    if saatlik is not None and len(saatlik) and an is not None and pd.DatetimeIndex(saatlik.index).tz is not None:
        s = pd.DatetimeIndex(saatlik.index)
        simdi, yerel = an.tz_convert(s.tz), s.tz_localize(None)
        gecen = (simdi - simdi.normalize()).total_seconds() / 60 - (yerel.hour * 60 + yerel.minute)      # mumun başından günün bu saatine kadar geçen dakika
        t = (saatlik["Volume"].fillna(0).to_numpy(float) * np.clip(np.asarray(gecen, float) / 60, 0, 1))
        t = pd.Series(t, index=yerel.normalize()).groupby(level=0).sum()
        g = pd.Series(x["Volume"].to_numpy(float), index=gunler).iloc[-PAY_GUN - 1:-1]
        t = t + _ilk_mum_eksigi(saatlik, yerel, g).reindex(t.index).fillna(0) * float(np.clip((simdi - simdi.normalize()).total_seconds() / 60 - 600, 0, 30) / 30)
        o = (t.reindex(g.index) / g.where(g > 0)).dropna()
        if len(o) >= PAY_GUN // 2:
            pay = float(min(o.median(), 1.0))
    pay = pay if pay is not None and pay >= PAY_EN_AZ else None
    v = float(x["Volume"].iloc[-1]) / pay if pay else float(x["Volume"].iloc[-PAY_GUN - 1:-1].mean())
    x = x.copy()
    x["Volume"] = x["Volume"].astype(float)
    x.iloc[-1, x.columns.get_loc("Volume")] = v
    return x, pay


def dogrula(d: pd.DataFrame | None, simdi: datetime | None = None, bist: bool = True, sembol: str = "", canli: bool = False) -> tuple[pd.DataFrame, VeriRaporu]:
    """Dönüş: (yalnız kapanmış ve geçerli mumlar, rapor). Hatalı satır düzeltilmez, atılır ve yazılır. canli: bugünün açık mumu atılmaz, son fiyatla okumaya katılır."""
    simdi = simdi or simdi_tr()
    bos: VeriRaporu = dict(yeterli=False, kalite="zayıf", notlar=["Fiyat verisi yok."], acik_mum=None, acik_gun=None, son_gun=None, gun=0, hacim_var=False, canli=False)
    if d is None or not len(d) or not set(KOLON) <= set(d.columns):
        return pd.DataFrame(columns=KOLON, dtype=float), bos
    x = d[KOLON].astype(float).copy()
    idx = pd.DatetimeIndex(x.index)
    x.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
    notlar, ceza = [], 0
    if x.index.duplicated().any():
        notlar.append("Aynı gün iki kez vardı; son kayıt kullanıldı.")
        ceza += 1
    x = x[~x.index.duplicated(keep="last")].sort_index()
    dolu = x["Close"].notna()
    if dolu.any() and not dolu.iloc[-1]:                                        # kaynak son günü boş veriyor (gece bakımı ya da işlem yok)
        eksik = x.index[-1]
        x = x.loc[:dolu[dolu].index[-1]]
        if eksik.date() < simdi.date() or (simdi.hour, simdi.minute) >= KAPANIS:
            notlar.append(f"{eksik:%d.%m.%Y} kapanışı kaynakta henüz yok; analiz {x.index[-1]:%d.%m.%Y} kapanışına göre.")
    x[KOLON[:4]] = kirintisiz(x[KOLON[:4]])
    f = x[["Open", "High", "Low", "Close"]]
    kotu = ~np.isfinite(f).all(axis=1) | (f <= 0).any(axis=1) | (x["High"] < f[["Open", "Close", "Low"]].max(axis=1) * 0.999) | \
        (x["Low"] > f[["Open", "Close", "High"]].min(axis=1) * 1.001)
    if kotu.tail(EN_AZ_GUN).any():
        notlar.append(f"Son bir yılda {int(kotu.tail(EN_AZ_GUN).sum())} hatalı mum atıldı.")
        ceza += 1
    x = x[~kotu]
    x["High"], x["Low"] = x[["Open", "High", "Low", "Close"]].max(axis=1), x[["Open", "High", "Low", "Close"]].min(axis=1)
    x["Volume"] = x["Volume"].fillna(0).clip(lower=0)
    if not len(x):
        return x, bos
    acik = acik_gun = None
    acik_mi = (x.index[-1].date() == simdi.date() and (simdi.hour, simdi.minute) < KAPANIS and simdi.weekday() < 5) if bist else not son_mum_kesin(x.index[-1], sembol, simdi)
    if acik_mi and not canli:
        acik, acik_gun = {k: float(v) for k, v in x.iloc[-1].items()}, x.index[-1]
        x = x.iloc[:-1]
        notlar.append("Bugünkü mum henüz kapanmadı; karar dünkü kapanışa göredir.")
    if not len(x):
        return x, {**bos, "acik_mum": acik, "acik_gun": acik_gun}
    if bist:                                                                     # günlük sınır %10: kalıcı %35+ sıçrama, kaynağa işlenmemiş bedelsiz/bölünmedir (ölçüm verisiyle aynı kural)
        for t, _, kalici, oran in buyuk_sicramalar(x):
            if kalici:
                once = x.index < t
                x.loc[once, ["Open", "High", "Low", "Close"]] *= oran
                x.loc[once, "Volume"] /= oran
                if once.sum() and (x.index[-1] - t).days <= 400:
                    notlar.append(f"{t:%d.%m.%Y} günündeki bedelsiz ya da bölünme kaynağa işlenmemiş; önceki fiyatlar orana göre düzeltildi.")
    sic = temettulu(x, temettuler(d, x.index[-1]))["Close"].pct_change().tail(EN_AZ_GUN)      # büyük temettü günü "olağan dışı" değildir
    sic = sic[sic.abs() > (0.105 if bist else 0.5 if etkin()["kod"] == "kripto" else 0.35)]
    if len(sic):
        notlar.append("Olağan dışı fiyat sıçraması: " + ", ".join(f"{t:%d.%m.%Y} (%{v * 100:+.0f})" for t, v in sic.tail(3).items())
                      + ". Bölünme ya da veri hatası olabilir; eski seviyelere temkinli bak.")
        ceza += 2
    ara = pd.Series(x.index[-EN_AZ_GUN:]).diff().dt.days
    if len(ara) and ara.max() > (2 if etkin()["kod"] == "kripto" else BOSLUK_GUN):                 # en uzun bayram tatili sığar; fazlası kaynakta kayıp gündür
        j = int(ara.idxmax())
        notlar.append(f"Kaynakta {x.index[-EN_AZ_GUN:][j - 1]:%d.%m.%Y} ile {x.index[-EN_AZ_GUN:][j]:%d.%m.%Y} arasında fiyat yok; o aralığı kapsayan ortalama ve seviyeler eksik veriyle hesaplandı.")
        ceza += 1
    s60 = x.tail(60)
    don = (s60["High"] == s60["Low"]) & (s60["Close"] == s60["Close"].shift(1))
    seri = int(don.groupby((~don).cumsum()).sum().max()) if len(don) else 0
    if etkin()["kod"] == "kripto":                                               # yuvarlanmış coin fiyatını motor ayrıca ve doğru nedeniyle söyler
        seri = 0
    if seri >= DONUK_GUN:
        notlar.append(f"Fiyat son 60 günde {seri} gün üst üste hiç oynamadı: işlem durdurulmuş ya da kaynak donmuş olabilir. Ortalamalar ve günlük oynama yanıltıcıdır.")
        ceza += 3
    hv = x["Volume"].tail(60)
    hacim_var = bool((hv > 0).mean() >= 0.8)
    if not hacim_var:
        notlar.append("Hacim verisi eksik; hacme dayalı okuma yapılmadı." if hacimli() else "Bu pazarda güvenilir hacim verisi yok; okuma yalnız fiyata dayanır.")
        ceza += hacimli()
    gecen = (simdi.date() - x.index[-1].date()).days
    if gecen > 5:
        notlar.append(f"Son veri {x.index[-1]:%d.%m.%Y} tarihli: güncel değil.")
        ceza += 2
    if len(x) < EN_AZ_GUN:
        notlar.append(f"Yalnız {len(x)} günlük geçmiş var; en az {EN_AZ_GUN} gün gerekir.")
        ceza += 2
    return x, dict(yeterli=len(x) >= EN_AZ_GUN and gecen <= 10 and seri < 2 * DONUK_GUN, kalite="iyi" if ceza == 0 else "orta" if ceza <= 2 else "zayıf", notlar=notlar,
                   acik_mum=acik, acik_gun=acik_gun, son_gun=x.index[-1], gun=len(x), hacim_var=hacim_var, canli=bool(acik_mi and canli))
