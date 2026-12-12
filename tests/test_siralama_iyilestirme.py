"""RAPOR_20 adayları: artık momentum, uyarı filtresi, tutma tamponu."""
import numpy as np
import pandas as pd

from olcum import siralama_iyilestirme_testi as T


def _seriler(n=60, tohum=1):
    rng = np.random.default_rng(tohum)
    p = pd.period_range("2015-01", periods=n, freq="M")
    rm = pd.Series(rng.normal(0.01, 0.05, n), index=p)
    e = pd.Series(rng.normal(0, 0.03, n), index=p)
    return 0.002 + 1.3 * rm + e, rm, e


def test_artik_momentum_gelecegi_gormuyor():
    r, rm, _ = _seriler()
    tam = T.artik_momentum(r, rm)
    kes = T.artik_momentum(r.iloc[:40], rm.iloc[:40])
    ortak = kes.index
    assert len(ortak) > 10 and np.allclose(tam.loc[ortak].to_numpy(), kes.to_numpy())


def test_artik_momentum_piyasayi_ayiklar():
    r, rm, e = _seriler(n=48)
    a = T.artik_momentum(r, rm)
    assert a.index[0] == r.index[T.MIN_AY - 1]   # 24 geçerli ay gerekir
    # yalnızca piyasa hareketi farklı olan iki hisse aynı artık momentumu alır
    a2 = T.artik_momentum(0.002 + 1.3 * rm * 1.0 + e, rm)
    assert np.allclose(a.to_numpy(), a2.to_numpy())
    # piyasa 2 kat büyüse de artık (yaklaşık) değişmez: beta ayrılır
    rm2 = rm * 2
    a3 = T.artik_momentum(0.002 + 0.65 * rm2 + e, rm2)
    assert np.allclose(a.to_numpy(), a3.to_numpy(), atol=1e-8)


def test_artik_momentum_son_ayi_atlar():
    r, rm, _ = _seriler(n=40)
    a = T.artik_momentum(r, rm)
    r2 = r.copy()
    r2.iloc[-1] += 0.5          # son ay (P) artığı değişir ama P−11…P−1 toplamına girmez; yalnızca std ve beta etkilenir
    a2 = T.artik_momentum(r2, rm)
    assert np.allclose(a.iloc[:-1].to_numpy(), a2.iloc[:-1].to_numpy())


def test_tampon_tutar_ve_doldurur():
    l1 = list("ABCDEFGHIJKL")
    l2 = list("GHIJKLMABCDE")     # A..E sırası 8..12; tampon 10 → A, B, C tutulur, D, E çıkar
    sec = T.secim_tampon([l1, l2], n=5, tampon=10)
    assert sec[0] == list("ABCDE")
    assert sec[1][:3] == list("ABC") and sec[1][3:] == list("GH")


def test_uyari_var_pencere():
    g = pd.bdate_range("2024-01-01", periods=20)
    s = pd.Series(False, index=g)
    s.iloc[10] = True
    assert T.uyari_var(s, g[14], gun=5)        # 10. gün son 5 gün içinde (10–14)
    assert not T.uyari_var(s, g[15], gun=5)
    assert not T.uyari_var(s, g[9], gun=5)     # gelecekteki uyarı görülmez


def test_siralama_aylar_ay_sonu_ve_getiri():
    from olcum import siralama_aylar as SA
    assert SA.ay_sonu_mu("2026-11-30") and not SA.ay_sonu_mu("2026-12-11")
    g = pd.bdate_range("2026-10-01", "2026-12-11")
    takvim = pd.DatetimeIndex(g)
    ay = SA.tamamlanan_ay_sonlari(takvim)
    assert list(ay.strftime("%Y-%m-%d")) == ["2026-10-30", "2026-11-30"]
    x = pd.DataFrame({"Open": np.arange(len(g)) + 100.0, "Close": np.arange(len(g)) + 100.5}, index=g)
    r, son = SA._getiri(x, pd.Timestamp("2026-10-30"), pd.Timestamp("2026-11-30"))
    assert np.isclose(r, x.loc["2026-12-01", "Open"] / x.loc["2026-11-02", "Open"] - 1) and son == pd.Timestamp("2026-12-01")
    r, son = SA._getiri(x, pd.Timestamp("2026-11-30"), None)
    assert np.isclose(r, x["Close"].iloc[-1] / x.loc["2026-12-01", "Open"] - 1) and son == g[-1]
