"""Çapalı VWAP ölçümü (RAPOR_14): panelle aynı değer, geleceği görmeme, kesişme günü."""
import numpy as np
import pandas as pd

import trader as T
from gostergeler import gostergeler
from olcum import vwap_testi as V
from yardimci import sabit_ohlcv


def test_panelle_ayni_deger():
    """Her kesim gününde ölçümün dip/tepe VWAP'ı, trader.hacim()'in o gün panelde yazdığıyla aynı."""
    x = gostergeler(sabit_ohlcv())
    dip, tepe = V.capali_vwap_serileri(x)
    for kesim in (300, 377, 450, len(x)):
        panel = T.hacim(x.iloc[:kesim])["vwap"]
        for ad, seri in (("dip", dip), ("tepe", tepe)):
            if ad in panel and panel[ad] is not None:
                assert np.isclose(panel[ad], seri[kesim - 1]), (kesim, ad)
            else:
                assert np.isnan(seri[kesim - 1]), (kesim, ad)


def test_gelecegi_gormuyor():
    x = gostergeler(sabit_ohlcv())
    ec = x["Close"]
    tam = V.olay_serileri(x, ec)
    for kesim in (300, 450):
        kes = V.olay_serileri(x.iloc[:kesim], ec.iloc[:kesim])
        assert (tam.iloc[:kesim].to_numpy() == kes.to_numpy()).all()
        d1, t1 = V.capali_vwap_serileri(x)
        d2, t2 = V.capali_vwap_serileri(x.iloc[:kesim])
        assert np.allclose(d1[:kesim], d2, equal_nan=True) and np.allclose(t1[:kesim], t2, equal_nan=True)


def test_kesisme_gunu():
    """Elle kurulmuş seri: dipten VWAP'ın altına kapanış yalnızca ilk gün olay sayılır."""
    n = 140
    idx = pd.bdate_range("2024-01-01", periods=n)
    c = np.r_[np.linspace(100, 60, 20), np.linspace(60, 90, 100), [70, 69, 68] + [68] * 17]
    x = pd.DataFrame({"Open": c, "High": c + 0.5, "Low": c - 0.5, "Close": c, "Volume": 1e6}, index=idx)
    ol = V.olay_serileri(x, x["Close"])
    dip, _ = V.capali_vwap_serileri(x)
    gun = np.flatnonzero(ol["v1_dip_alti"].to_numpy())
    assert len(gun) == 1
    t = gun[0]
    assert c[t] < dip[t] and c[t - 1] >= dip[t - 1]


def test_vwap_notu(tmp_path):
    import json
    z = lambda f, a, u: {"10": {"fazla": f, "fazla_alt": a, "fazla_ust": u}}  # noqa: E731
    ist = {"v1_dip_alti": {"gecti": False, **{dn: z(-0.002, -0.005, 0.001) for dn in ("gelistirme", "dogrulama", "son_sinav")}},
           "v2_tepe_ustu": {"gecti": False, **{dn: z(-0.001, -0.004, 0.002) for dn in ("gelistirme", "dogrulama", "son_sinav")}}}
    f = tmp_path / "v.json"
    f.write_text(json.dumps(ist), encoding="utf-8")
    m = T.vwap_notu(f)
    assert "tutmadı" in m and "tersine" in m and "sıfırı dışlamıyor" in m and "-%0,20" in m
    ist["v1_dip_alti"]["gecti"] = True
    f.write_text(json.dumps(ist), encoding="utf-8")
    assert "testte tuttu" in T.vwap_notu(f)
    assert T.vwap_notu(tmp_path / "yok.json") is None
