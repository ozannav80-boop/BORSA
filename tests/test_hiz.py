"""Hızlandırma sonucu değiştirmemeli: seviyeler yalnızca son günler için hesaplanınca karar ve plan karnesi aynı kalır."""
import json

import numpy as np
import pandas as pd

import motor
import plan
import seviyeler


def _veri(n=900, tohum=3):
    r = np.random.default_rng(tohum)
    c = 100 * np.exp(np.cumsum(r.normal(0.0004, 0.018, n)))
    o = c * (1 + r.normal(0, 0.004, n))
    h = np.maximum(o, c) * (1 + np.abs(r.normal(0, 0.008, n)))
    l = np.minimum(o, c) * (1 - np.abs(r.normal(0, 0.008, n)))
    v = r.integers(1_000_000, 5_000_000, n).astype(float)
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": v},
                        index=pd.bdate_range("2021-01-04", periods=n))


def test_seviye_serisi_bas_sonrasi_ayni():
    d = _veri()
    tam = seviyeler.seviye_serisi(d)
    kis = seviyeler.seviye_serisi(d, bas=600)
    pd.testing.assert_frame_equal(tam.iloc[600:], kis.iloc[600:])
    assert kis.iloc[:600].isna().all().all()


def test_karar_ve_plan_karnesi_ayni(monkeypatch):
    for tohum in (1, 2, 3):
        d = _veri(tohum=tohum)
        yeni = motor.karar(d)
        monkeypatch.setattr(motor, "SEVIYE_CANLI_GUN", None)
        eski = motor.karar(d)
        monkeypatch.undo()
        assert json.dumps(yeni, sort_keys=True, default=str) == json.dumps(eski, sort_keys=True, default=str)
        orj = seviyeler.seviye_serisi
        py = plan.plan_karnesi(d, test_gun=400)
        monkeypatch.setattr(plan, "seviye_serisi", lambda x, bas=0: orj(x))
        assert plan.plan_karnesi(d, test_gun=400) == py
        monkeypatch.undo()


def _takip_eski(hisse_c, etken_c, pencere=104, esik=1.0, tur="takip"):
    """Hızlandırma öncesi döngü (her hafta ayrı np.cov/corrcoef); referans."""
    import etkenler as E
    h, e = E._getiri(E._haftalik(hisse_c)), E._getiri(E._haftalik(etken_c))
    x = pd.concat([h, e], axis=1, join="inner").dropna()
    if len(x) < pencere + 20:
        return None
    hv, ev = x.iloc[:, 0].values, x.iloc[:, 1].values
    isabet, beklenen = [], []
    for t in range(pencere, len(x) - 1):
        hh, ee = hv[t - pencere:t], ev[t - pencere:t]
        s = ee.std()
        if s <= 0:
            continue
        b = np.cov(hh, ee)[0, 1] / ee.var()
        if abs(np.corrcoef(hh, ee)[0, 1]) < 0.2:
            continue
        if tur == "takip":
            if abs(ev[t]) <= esik * s:
                continue
            yon = np.sign(b * ev[t])
        else:
            artik = hh - b * ee
            fark = b * ev[t] - hv[t]
            if abs(fark) <= esik * artik.std():
                continue
            yon = np.sign(fark)
        if yon == 0 or hv[t + 1] == 0:
            continue
        isabet.append(np.sign(hv[t + 1]) == yon)
        p = float((hh > 0).mean())
        beklenen.append(p if yon > 0 else 1 - p)
    if len(isabet) < 8:
        return None
    return {"n": len(isabet), "isabet": float(np.mean(isabet)), "taban": float(np.mean(beklenen))}


def test_takip_testi_eskisiyle_ayni():
    import etkenler as E
    for tohum in (4, 5, 6):
        r = np.random.default_rng(tohum)
        idx = pd.bdate_range("2015-01-01", periods=2200)
        e = pd.Series(100 * np.exp(np.cumsum(r.normal(0, 0.012, 2200))), index=idx)
        h = pd.Series(50 * np.exp(np.cumsum(0.8 * np.log(e).diff().fillna(0).values + r.normal(0, 0.01, 2200))), index=idx)
        for tur in ("takip", "yetisme"):
            assert E.takip_testi(h, e, tur=tur) == _takip_eski(h, e, tur=tur)
