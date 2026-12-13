"""Aşama 1 ölçüm altyapısı: maliyet, istatistik, dönem/walk-forward, veri düzeltme."""
import numpy as np
import pandas as pd
import pytest

from olcum import istatistik as I
from olcum import maliyet as M
from olcum.dogrulama import donem, walk_forward
from olcum.veri_duzelt import buyuk_sicramalar, duzelt, gercek_carpan


def test_fiyat_adimi_tablosu():
    beklenen = {0.5: 0.01, 19.99: 0.01, 20: 0.02, 49.99: 0.02, 50: 0.05, 99.99: 0.05, 100: 0.10, 249.99: 0.10,
                250: 0.25, 499.99: 0.25, 500: 0.50, 999.99: 0.50, 1000: 1.00, 2499.99: 1.00, 2500: 2.50, 9000: 2.50}
    for p, a in beklenen.items():
        assert M.fiyat_adimi(p) == pytest.approx(a), p


def test_net_getiri_maliyet_ve_kayma():
    # 100 TL'den al (100,10 dolum), 110 TL'den sat (109,90 dolum), her yönde %0,15
    beklenen = 109.90 * (1 - 0.0015) / (100.10 * 1.0015) - 1
    assert M.net_getiri(100.0, 110.0) == pytest.approx(beklenen)
    # düzeltilmiş ölçek: gerçek fiyat 10 kat (çarpan 10) → adım 0,10 gerçek, 0,01 düzeltilmiş
    assert M.alis_fiyati(10.0, 10.0) == pytest.approx(10.01)
    assert M.net_getiri(10.0, 10.0, 10.0, 10.0) < 0


def test_bh_q():
    q = I.bh_q([0.01, 0.04, 0.03, 0.5])
    assert q[0] == pytest.approx(0.04)
    assert q[2] == pytest.approx(0.04 * 4 / 3)  # 0.03·4/2 = 0,06 → sonraki 0,0533 ile min
    assert all(0 <= x <= 1 for x in q)


def test_dsr_artan_deneme_dusurur():
    rng = np.random.default_rng(0)
    r = rng.normal(0.01, 0.05, 300)
    a = I.deflated_sharpe(r, 2, 0.01)["dsr"]
    b = I.deflated_sharpe(r, 500, 0.01)["dsr"]
    assert 0 <= b < a <= 1


def test_brier_beceri_ve_guvenilirlik():
    y = np.array([0, 1] * 50)
    assert I.brier_beceri(np.full(100, 0.5), y, 0.5) == pytest.approx(0.0)
    assert I.brier_beceri(y * 0.9 + 0.05, y, 0.5) > 0
    t = I.guvenilirlik_tablosu(np.linspace(0, 1, 100), y, kutu=5)
    assert sum(n for _, n, _, _ in t) == 100


def test_dusus_ve_kayip_serisi():
    assert I.maks_dusus([0.1, -0.05, -0.1, 0.2]) == pytest.approx(-0.15)
    assert I.en_uzun_kayip_serisi([1, -1, -2, 0, 3, -1]) == 3


def test_donemler():
    assert donem("2022-12-30") == "gelistirme" and donem("2023-01-02") == "dogrulama"
    assert donem("2025-01-02") == "son_sinav" and donem("2017-06-01") == "isinma"


def test_walk_forward_purge():
    t = pd.bdate_range("2018-01-01", "2024-12-31")
    bit = t + pd.tseries.offsets.BDay(10)
    for y, eg, kal, te in walk_forward(t, bit, [2022]):
        assert bit[eg].max() < pd.Timestamp("2021-01-01")
        assert t[kal].min() >= pd.Timestamp("2021-01-01") and bit[kal].max() < pd.Timestamp("2022-01-01")
        assert t[te].min().year == 2022 and t[te].max().year == 2022
        assert not (eg & te).any() and not (kal & te).any()


def test_bedelsiz_duzeltme():
    idx = pd.bdate_range("2024-01-01", periods=10)
    c = np.array([30, 30.3, 30.1, 30.5, 10.2, 10.1, 10.3, 10.2, 10.4, 10.5])
    d = pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": np.full(10, 1000.0)}, index=idx)
    s = buyuk_sicramalar(d)
    assert len(s) == 1 and s[0][2]
    x, duz = duzelt(d)
    r = x["Close"].pct_change().abs().max()
    assert r < 0.05 and x["Volume"].iloc[0] > 1000
    k = gercek_carpan(x.index, [], duz)
    assert k.iloc[0] == pytest.approx(30.5 / 10.2) and k.iloc[-1] == 1.0
    # geri dönen tek günlük hata düzeltilmez
    c2 = c.copy(); c2[4:] = [10.2, 30.4, 30.3, 30.2, 30.4, 30.5]
    d2 = d.assign(Close=c2)
    assert duzelt(d2)[1] == []
