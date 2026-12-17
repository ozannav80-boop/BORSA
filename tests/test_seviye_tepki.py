"""Seviye tepki ölçümü (PLAN.md 41): tepki kuralı elle kurulmuş örnekte, harita yalnız o güne kadarki veriyle."""
import numpy as np
import pandas as pd

from olcum import seviye_tepki_testi as S
from yardimci import sabit_ohlcv


def _seri(h, l, c):
    return np.array(h, float), np.array(l, float), np.array(c, float)


def test_destek_tepki_ve_kirilis():
    # destek 98–100, ATR 2: tepki yüksek ≥ 102, kırılış kapanış < 97
    H, L, C = _seri([101, 100, 101, 103, 103] + [101] * 8, [99, 98, 99, 100, 100] + [99] * 8,
                    [100, 99, 100, 102, 102] + [100] * 8)
    assert S.tepki_sonucu(H, L, C, 1, 98, 100, 2, 1) == ("tepki", 3)
    H2, L2, C2 = _seri([101, 100, 99, 98] + [98] * 9, [99, 98, 95, 94] + [94] * 9, [100, 99, 96, 95] + [95] * 9)
    assert S.tepki_sonucu(H2, L2, C2, 1, 98, 100, 2, 1) == ("kirildi", 2)


def test_ayni_gun_ikisi_basarisiz_ve_sayim_ertesi_gun():
    # j=2'de hem yüksek ≥ 102 hem kapanış < 97 → kırıldı
    H, L, C = _seri([101, 100, 103] + [100] * 10, [99, 98, 95] + [99] * 10, [100, 99, 96] + [100] * 10)
    assert S.tepki_sonucu(H, L, C, 1, 98, 100, 2, 1) == ("kirildi", 2)
    # temas gününün kendisi sayılmaz: t=1'de yüksek 105 olsa da sonuç ondan sonra aranır
    H, L, C = _seri([101, 105] + [100] * 11, [99, 97] + [99] * 11, [100, 99] + [99.5] * 11)
    assert S.tepki_sonucu(H, L, C, 1, 98, 100, 2, 1) == ("sonucsuz", 11)
    assert S.tepki_sonucu(H, L, C, 5, 98, 100, 2, 1) == (None, None)        # veri t+10'a ulaşmıyor


def test_direnc_simetrik():
    # direnç 100–102, ATR 2: tepki düşük ≤ 98, kırılış kapanış > 103
    H, L, C = _seri([99, 101, 100, 99] + [99] * 9, [98, 99, 99, 97] + [98] * 9, [98.5, 100, 99.5, 98] + [98.5] * 9)
    assert S.tepki_sonucu(H, L, C, 1, 100, 102, 2, -1) == ("tepki", 3)
    H, L, C = _seri([99, 101, 104] + [104] * 10, [98, 99, 101] + [101] * 10, [98.5, 100, 103.5] + [103] * 10)
    assert S.tepki_sonucu(H, L, C, 1, 100, 102, 2, -1) == ("kirildi", 2)


def test_harita_gelecegi_gormuyor():
    from gostergeler import gostergeler
    g = gostergeler(sabit_ohlcv(420))
    car = np.ones(len(g))
    u = 330
    k1, u1, k2, u2 = {}, {}, {}, {}
    for w in range(u - 3, u):
        S.harita_gunu(g, car, w, k1, u1)
        S.harita_gunu(g.iloc[:u + 1], car, w, k2, u2)
    tam = S.harita_gunu(g, car, u, k1, u1)
    kes = S.harita_gunu(g.iloc[:u + 1], car, u, k2, u2)
    assert tam == kes and len(tam) > 0


def test_harita_gercek_fiyat_olceginde():
    """Çarpan 2 ise harita gerçek fiyatta (×2) kurulur, düzeltilmiş ölçekte döner: yuvarlak sayılar gerçek fiyattan."""
    from gostergeler import gostergeler
    g = gostergeler(sabit_ohlcv(420))
    z = S.harita_gunu(g, np.full(len(g), 2.0), 330, {}, {})
    yuv = [b for b in z if b[2] & (1 << S.TURLER.index("yuvarlak")) and b[0] == b[1]]
    import ozet as O
    c = float(g["Close"].iloc[330]) * 2
    adim = O.yuvarlak_adim(c)
    assert yuv and all(abs((b[0] * 2) / adim - round((b[0] * 2) / adim)) < 1e-9 for b in yuv)


def test_bootstrap_fark_ve_grup():
    rng = np.random.default_rng(1)
    hafta = pd.period_range("2020-01-06", periods=60, freq="W").repeat(10)
    g = (rng.random(600) < 0.6).astype(float)
    s = (rng.random(600) < 0.4).astype(float)
    b = S.fark_bootstrap(g, hafta, s, hafta)
    assert 0.1 < b["fark"] < 0.3 and b["alt"] > 0 and b["p"] <= 0.01
    df = pd.DataFrame({"maske": [1, 2, 3], "guclu": [True, False, True]})
    assert list(S.grup_maskesi(df, "pivot")) == [True, False, True]
    assert list(S.grup_maskesi(df, "zayif")) == [False, True, False]
