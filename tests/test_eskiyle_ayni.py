"""Aşama 0 davranışı değiştirmemeli: yeni modüller eski/ kopyasıyla birebir aynı sonucu vermeli."""
import pandas as pd
import pytest

import gostergeler as g
import hisse_analiz as ha
import veri
import yatirim_paneli as yp
from yardimci import sabit_ohlcv

VERILER = [sabit_ohlcv(seed=s) for s in (0, 1, 2)]


@pytest.mark.parametrize("d", VERILER)
def test_panel_gostergeleri(eski_panel, d):
    c = d["Close"]
    pd.testing.assert_series_equal(yp.rsi(c), eski_panel.rsi(c))
    pd.testing.assert_series_equal(yp.rsi(c, 2), eski_panel.rsi(c, 2))
    for a, b in zip(yp.macd(c), eski_panel.macd(c)):
        pd.testing.assert_series_equal(a, b)
    pd.testing.assert_series_equal(yp.atr(d), eski_panel.atr(d))
    pd.testing.assert_series_equal(yp._tr(d), eski_panel._tr(d))
    for a, b in zip(yp.stoch(d), eski_panel.stoch(d)):
        pd.testing.assert_series_equal(a, b)
    for a, b in zip(yp.adx(d), eski_panel.adx(d)):
        pd.testing.assert_series_equal(a, b)
    pd.testing.assert_series_equal(yp.obv(d), eski_panel.obv(d))
    yeni, eski, bb = yp.gostergeler(d), eski_panel.gostergeler(d), ["BBu", "BBl"]
    pd.testing.assert_frame_equal(yeni.drop(columns=bb), eski.drop(columns=bb))
    std = c.rolling(20).std(ddof=0)                        # 21.12.2026: Bollinger bilerek TradingView tanımına geçti (bölen 20)
    pd.testing.assert_series_equal(yeni["BBu"], eski["SMA20"] + 2 * std, check_names=False)
    pd.testing.assert_series_equal(yeni["BBl"], eski["SMA20"] - 2 * std, check_names=False)


@pytest.mark.parametrize("d", VERILER)
def test_walk_forward_yardimcilari(eski_panel, d):
    c = d["Close"]
    pd.testing.assert_series_equal(yp._a1_rsi(c), eski_panel._a1_rsi(c))
    pd.testing.assert_series_equal(yp._a1_rsi(c, 10), eski_panel._a1_rsi(c, 10))
    pd.testing.assert_series_equal(yp.a1_adx(d), eski_panel.a1_adx(d), check_names=False)
    for p in ({}, {"hizli": 8, "yavas": 21, "sinyal": 9}):
        pd.testing.assert_series_equal(yp.a1_sig_macd(c, **p), eski_panel.a1_sig_macd(c, **p))
    for p in ({}, {"n": 10, "alt": 25, "ust": 65}):
        pd.testing.assert_series_equal(yp.a1_sig_rsi(c, **p), eski_panel.a1_sig_rsi(c, **p))


def test_rsi_yukselen_seride_eski_farklar_korunuyor(eski_panel):
    """Kayıp 0 iken panel RSI 100, walk-forward RSI NaN veriyordu: ikisi de korunmalı."""
    c = pd.Series(range(1, 40), dtype=float)
    pd.testing.assert_series_equal(yp.rsi(c), eski_panel.rsi(c))
    pd.testing.assert_series_equal(yp._a1_rsi(c), eski_panel._a1_rsi(c))


@pytest.mark.parametrize("d", VERILER)
@pytest.mark.parametrize("uzunluk", [30, 120, 252, 600])
def test_hisse_analiz_teknik(eski_ha, d, uzunluk):
    h = d.tail(uzunluk)
    assert ha.teknik(h) == eski_ha.teknik(h)


def test_eski_karar_fonksiyonlari_kaldirildi():
    """Aşama 4: karar tek kaynaktan (motor.karar) gelir; eski karar sistemleri yok."""
    import yatirim_paneli as yp
    assert not hasattr(ha, "sinyal")
    for ad in ("basit_karar", "sonuc_karari", "usta_analiz", "kanit_dengesi", "karar_ozet_hesapla", "teknik_skor",
               "tahmin_deftere_yaz", "karne_goster", "net_anlati_goster", "sade_anlatim_goster", "analist_yorumu"):
        assert not hasattr(yp, ad), ad


def test_veri_kontrol_ayni(eski_panel):
    d = sabit_ohlcv()
    d.iloc[300, d.columns.get_loc("Close")] *= 1.2   # sıçrama + aralık dışı kapanış
    for sembol in ("THYAO.IS", "AAPL", "BTC-USD"):
        assert veri.veri_kontrol(d, sembol) == eski_panel.veri_kontrol(d, sembol)


def test_varlik_turu_ve_sentetik_ayni(eski_panel):
    for s in ("GRAM-ALTIN", "GC=F", "USDTRY=X", "DX-Y.NYB", "^GSPC", "XU100.IS", "BTC-USD", "THYAO.IS", "AAPL"):
        assert veri.varlik_turu(s) == eski_panel.varlik_turu(s)
    ons, kur = sabit_ohlcv(seed=3), sabit_ohlcv(seed=4)
    pd.testing.assert_frame_equal(veri.sentetik_gram(ons, kur), eski_panel.sentetik_gram(ons, kur))


def test_panel_ayni_nesneleri_kullaniyor():
    """Panel artık göstergeleri ve veri fonksiyonlarını kendisi tanımlamıyor, modüllerden alıyor."""
    assert yp.rsi is g.rsi and yp.gostergeler is g.gostergeler and yp.adx is g.adx
    assert yp.yukle is veri.yukle and yp.yukle_varlik is veri.yukle_varlik
    assert yp.veri_kontrol is veri.veri_kontrol and yp.benchmark_yukle is veri.benchmark_yukle
