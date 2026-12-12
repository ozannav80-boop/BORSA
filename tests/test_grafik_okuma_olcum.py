"""Grafik okuması geçmiş ölçümü (PLAN.md 25): okuma geleceği görmez, şart kodu PLAN'daki gibi."""
import numpy as np
import pandas as pd

from gostergeler import gostergeler
from olcum.grafik_okuma_testi import DON, gecer_mi, gunluk_okumalar
from yardimci import sabit_ohlcv


def test_gunluk_okuma_gelecegi_gormuyor():
    x = gostergeler(sabit_ohlcv(n=330))
    tam = gunluk_okumalar(x)
    kes = gunluk_okumalar(x.iloc[:300])
    a, b = tam.iloc[:len(kes)], kes
    assert len(kes) == 300 - 250
    assert (a.index == b.index).all()
    for k in ("alim_alt", "stop", "satis"):
        assert np.allclose(pd.to_numeric(a[k]).to_numpy(float), pd.to_numeric(b[k]).to_numpy(float), equal_nan=True)
    assert (a["kod"] == b["kod"]).all() and (a["sinyal"] == b["sinyal"]).all()


def _ist(ort, fazla, taban, n=(40, 20, 20)):
    return {dn: {"olay": {"n": k, "ort": ort, "fazla": fazla}, "taban": {"fazla": taban}} for dn, k in zip(DON, n)}


def test_gecme_sarti():
    assert gecer_mi(_ist(0.01, 0.005, 0.001))
    assert not gecer_mi(_ist(-0.001, 0.005, 0.001))          # ortalama ≤ 0
    assert not gecer_mi(_ist(0.01, -0.001, -0.002))          # endekse göre ≤ 0
    assert not gecer_mi(_ist(0.01, 0.001, 0.002))            # tabandan kötü
    assert not gecer_mi(_ist(0.01, 0.005, 0.001, n=(29, 20, 20)))  # geliştirmede n < 30


def test_gecmis_cumlesi():
    import senaryo as SN
    assert "henüz ölçülmedi" in SN.gecmis_cumlesi(None)
    g = {"gecti": False, **{dn: {"olay": {"n": 10, "ort": -0.001, "fazla": 0.002}} for dn in DON}}
    m = SN.gecmis_cumlesi(g)
    assert "tutmadı" in m and "30 işlem" in m and "%-0,10" in m and "%+0,20" in m
    g["gecti"] = True
    assert "geçmişte tuttu" in SN.gecmis_cumlesi(g)
