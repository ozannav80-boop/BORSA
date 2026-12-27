"""Fiyat geçmişiyle bilançoyu birleştiren hesaplar: çarpanların geçmişi, alıkonan kâr testi, gerçek getiri. Bilanço, yayımlanmış sayılacağı tarihten önce kullanılmaz."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from bilanco import enflasyon as E, olcu
from bilanco.tablo import SANAYI, deger, son12

GECIKME = {12: 80, 3: 60, 6: 65, 9: 60}                                           # yasal süreye (konsolide 70 / 40 / 50 gün, II-14.1) pay eklenmiş gün sayısı: bilanço bu kadar sonra bilinir sayılır
# Süresi uzatılan dönemler: enflasyon muhasebesinin ilk uygulandığı üç dönemde SPK 10 ve 6 hafta ek süre verdi (81/1820); 2020 salgın uzatması kaynaktan doğrulanamadı, ihtiyaten eklendi
GECIKME_OZEL = {(2019, 12): 110, (2020, 3): 90, (2023, 12): 145, (2024, 3): 95, (2024, 6): 97}


def ay_sonu(d: tuple[int, int]) -> date:
    y, a = d
    return date(y + a // 12, a % 12 + 1, 1) - timedelta(days=1)


def bilinir(d: tuple[int, int]) -> date:
    """Dönemin bilançosunun kesin açıklanmış sayıldığı gün; daha önce hiçbir geçmiş hesabında kullanılmaz."""
    return ay_sonu(d) + timedelta(days=GECIKME_OZEL.get(d, GECIKME[d[1]]))


def aylik(gunluk: pd.Series) -> pd.Series:
    s = gunluk.dropna().copy()
    s.index = pd.DatetimeIndex(s.index).tz_localize(None)
    return s.resample("ME").last().dropna()


def carpan_gecmisi(t: dict, fiyat: pd.Series, sermaye: float) -> pd.DataFrame:
    """Ay sonlarında F/K, PD/DD, FD/FAVÖK. fiyat: bölünmeye göre düzeltilmiş, temettüsü düşülmemiş günlük kapanış; sermaye: bugünkü pay sayısı."""
    a = aylik(fiyat)
    bilinen = sorted((bilinir(d), d) for d in t["donem"] if d[1] in GECIKME)
    kay, onb = [], {}

    def ver(d):
        if d not in onb:
            n, oz = son12(t, "net", d), deger(t, d, "ozkaynak", "yayin")
            fv, am = (son12(t, k, d) for k in ("fvok", "amortisman")) if t["tur"] == SANAYI else (None, None)
            onb[d] = (n, oz, fv + am if None not in (fv, am) else None, _firma_eki(t, d))
        return onb[d]
    for g, f in a.items():
        uy = [d for y, d in bilinen if y <= g.date()]
        d = next((q for q in reversed(uy) if ver(q)[0] is not None), None)
        if d is None or (g.date() - ay_sonu(d)).days > 460:
            continue
        n, oz, fa, nb = ver(d)
        p = float(f) * sermaye
        fd = p + nb if nb is not None else None
        kay.append((g, p / n if n and n > 0 else np.nan, p / oz if oz and oz > 0 else np.nan, fd / fa if fd and fa and fa > 0 and fd > 0 else np.nan))
    return pd.DataFrame(kay, columns=["ay", "fk", "pddd", "fd_favok"]).set_index("ay")


def _firma_eki(t: dict, d) -> float | None:
    """Firma değerinde piyasa değerine eklenen kısım: net borç + azınlık payı."""
    nb = olcu.net_borc(t, d, "yayin")
    return None if nb is None else nb + (deger(t, d, "azinlik", "yayin") or 0)


def orta(seri: pd.Series, en_az: int = 18) -> float | None:
    """Kendi geçmişinin ortası; çok kısa ya da çoğu boş seride None."""
    s = seri.dropna()
    return float(s.median()) if len(s) >= en_az else None


def alikonan(t: dict, fiyat: pd.Series, sermaye: float, yil: int = 5) -> dict | None:
    """Buffett'ın bir lira testi: dağıtılmayan kârların toplamına karşı piyasa değeri ne kadar arttı (hepsi bugünkü parayla; ortakların koyduğu yeni para çıkarılır)."""
    y = olcu.yillar(t, yil)
    a = aylik(fiyat)
    if len(y) < yil or not len(a):
        return None
    bas = pd.Timestamp(ay_sonu((y[0] - 1, 12)))
    if a.index[0] > bas:
        return None
    ilk, son = float(a[a.index <= bas].iloc[-1]) * sermaye, float(a.iloc[-1]) * sermaye
    tut = sum((deger(t, (q, 12), "net") or 0) + (deger(t, (q, 12), "temettu") or 0) for q in y)
    yeni = sum(max(0.0, deger(t, (q, 12), "sermaye_artirim") or 0) for q in y)
    if tut <= 0:
        return None
    k = E.carpan((y[0] - 1, 12)) if t.get("para", "TRY") == "TRY" else 1.0
    return dict(oran=(son - ilk * k - yeni) / tut, yil=yil)


def getiri(fiyat: pd.Series, temettu: pd.Series | None, bas: date, tutar: float = 1.0) -> dict | None:
    """bas günü konan paranın bugünkü hali. Temettü, dağıtıldığı gün yeniden aynı hisseye konmuş sayılır (vergi ve komisyon hariç). fiyat bölünmeye göre düzeltilmiş olmalı."""
    f = fiyat.dropna().copy()
    f.index = pd.DatetimeIndex(f.index).tz_localize(None).normalize()
    f = f[f.index >= pd.Timestamp(bas)]
    if len(f) < 2:
        return None
    adet, nakit = tutar / float(f.iloc[0]), 0.0
    if temettu is not None and len(temettu):
        m = temettu[temettu > 0].copy()
        m.index = pd.DatetimeIndex(m.index).tz_localize(None).normalize()
        for g, v in m[m.index > f.index[0]].items():
            s = f[f.index >= g]
            if len(s):
                nakit += adet * float(v)
                adet += adet * float(v) / float(s.iloc[0])
    return dict(bas=f.index[0].date(), son=f.index[-1].date(), deger=adet * float(f.iloc[-1]), fiyat_deger=tutar * float(f.iloc[-1] / f.iloc[0]), temettu=nakit, tutar=tutar)


def enflasyon_carpani(bas: date, son: date | None = None) -> tuple[float, bool]:
    """(Fiyatlar kaç katına çıktı, son ay henüz açıklanmadı mı). Ay içi günler, o ayın ve önceki ayın endeksi arasında doğrusal paylaştırılır."""
    def ic(g: date) -> float:
        o = (g.year, g.month - 1) if g.month > 1 else (g.year - 1, 12)
        a, b = E.i(*o), E.i(g.year, g.month)
        return a + (b - a) * g.day / ay_sonu((g.year, g.month)).day
    s = son or date.today()
    return ic(s) / ic(bas), (s.year, s.month) > E.son_ay()
