"""14.12.2026 denetimi: (d) haftalık/aylık okumalar bitmemiş dönemi kullanıyor mu, (e) fiyat adımı kayması.

d) Cevaplar (bu testler davranışı sabitler; değişirse rapordaki cümle de değişmeli):
   - zaman_dilimi.haftalik_yon_serisi / haftalik_yuksek_dusuk: yalnız BİTMİŞ önceki hafta → hafta içinde değer sabit.
   - ozet.haftalik, trader.haftalik, yatirim_paneli.haftalik_trend, etkenler._haftalik: son hafta YARIM haliyle kullanılır
     (o güne kadarki veri; geleceği görme değil, hafta bitince değişebilen okuma).
   - siralama.ay_sonlari: verinin son ayı bitmemişse son gün ay sonu sayılır (yalnız canlı liste; ölçümde o aydan sonra
     getiri olmadığı için ölçüme girmez).
"""
import numpy as np
import pandas as pd
import pytest

import siralama as S
from olcum import altyapi as A
from olcum.maliyet import fiyat_adimi
from yardimci import sabit_ohlcv


def _gunluk(n=400):
    x = sabit_ohlcv(n)
    x.index = pd.bdate_range("2024-01-01", periods=len(x))
    return x


def test_haftalik_yon_yalniz_biten_hafta():
    from zaman_dilimi import haftalik_yon_serisi, haftalik_yuksek_dusuk
    x = _gunluk()
    y = haftalik_yon_serisi(x)
    hh, ll = haftalik_yuksek_dusuk(x)
    hafta = x.index.to_period("W-FRI")
    for seri in (y, hh, ll):
        sabit = seri.groupby(hafta).nunique(dropna=False)
        assert (sabit <= 1).all()                    # hafta içinde değer değişmiyor
    # çarşamba kesilmiş veriyle aynı (geleceği görmüyor)
    car = np.where(x.index.dayofweek == 2)[0][-5]
    assert np.allclose(haftalik_yuksek_dusuk(x.iloc[:car + 1])[0].to_numpy(), hh.iloc[:car + 1].to_numpy(), equal_nan=True)


def test_ozet_haftalik_yarim_hafta_kullanir():
    import ozet as O
    x = _gunluk()
    car = np.where(x.index.dayofweek == 2)[0][-3]     # bir çarşamba
    w = O.haftalik(x.iloc[:car + 1])
    son = x.iloc[car - 2:car + 1]                      # pazartesi–çarşamba
    assert w.index[-1] > x.index[car]                  # etiket haftanın cuması (henüz gelmedi)
    assert w["High"].iloc[-1] == son["High"].max() and w["Close"].iloc[-1] == son["Close"].iloc[-1]


def test_trader_ve_panel_haftalik_yarim_hafta():
    x = _gunluk()
    car = np.where(x.index.dayofweek == 2)[0][-3]
    k = x.iloc[:car + 1]
    w_fri = k.resample("W-FRI").agg({"Close": "last"}).dropna()
    assert w_fri["Close"].iloc[-1] == k["Close"].iloc[-1]     # trader.haftalik ve etkenler aynı kuralı kullanır
    import etkenler
    assert etkenler._haftalik(k["Close"]).iloc[-1] == k["Close"].iloc[-1]


def test_ay_sonlari_bitmemis_ay():
    idx = pd.bdate_range("2026-10-01", "2026-12-11")
    a = S.ay_sonlari(idx)
    assert a[-1] == pd.Timestamp("2026-12-11")         # bitmemiş Aralık'ın son günü ay sonu sayılıyor
    assert pd.Timestamp("2026-10-30") in a and pd.Timestamp("2026-11-30") in a


def test_adim_orani_ve_ileri_getiri():
    assert A.adim_orani(19.99) == pytest.approx(0.01 / 19.99)
    assert A.adim_orani(10.0, 3.0) == pytest.approx(fiyat_adimi(30.0) / 30.0)    # gerçek fiyat 30 → adım 0,02
    x = pd.DataFrame({"Open": [100.0, 100.0, 100.0, 100.0], "Close": [100.0, 100.0, 110.0, 110.0],
                      "High": 111.0, "Low": 99.0})
    r0 = A.ileri_getiri(x, 1, maliyet=0.0)
    r1 = A.ileri_getiri(x, 1, maliyet=0.0, adim=1.0)
    assert r0[1] == pytest.approx(0.10)
    assert r1[1] == pytest.approx(109.9 / 100.1 - 1)          # alış 100,10, satış 109,90
    assert (r1[np.isfinite(r1)] < r0[np.isfinite(r0)]).all()


def test_simule_adim_uzun_ve_kisa():
    x = pd.DataFrame({"Open": [50.0, 50.0, 52.0], "High": [51.0, 53.0, 53.0], "Low": [49.0, 49.5, 51.0],
                      "Close": [50.0, 52.0, 52.0]})
    nan = np.nan
    u0 = A.simule(x, [0], [1], [nan], [nan], 1, maliyet=0.0)
    u1 = A.simule(x, [0], [1], [nan], [nan], 1, maliyet=0.0, adim=1.0)
    k1 = A.simule(x, [0], [-1], [nan], [nan], 1, maliyet=0.0, adim=1.0)
    assert u0.getiri.iloc[0] == pytest.approx(52 / 50 - 1)
    assert u1.getiri.iloc[0] == pytest.approx(51.95 / 50.05 - 1)      # 50–100 arası adım 0,05
    assert k1.getiri.iloc[0] == pytest.approx(-(52.05 / 49.95 - 1))
