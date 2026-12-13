"""Risk modülü: pozisyon boyutu, sınırlar, düşüş freni, VİOP, günlük."""
import numpy as np
import pandas as pd
import pytest

from risk.boyut import dusus_freni, pozisyon, yarim_kelly
from risk.gunluk import karne, r_carpani, sermaye_egrisi
from risk.viop import viop_durumu


def test_pozisyon_varsayilan_risk():
    p = pozisyon(100_000, 50.0, 48.0)
    assert p["lot"] == 250 and p["risk_tl"] == pytest.approx(500) and p["engel"] is None


def test_risk_ust_siniri_yuzde_bir():
    assert pozisyon(100_000, 50.0, 48.0, risk=0.05)["risk_orani"] == pytest.approx(0.01)


def test_toplam_acik_risk_sinir():
    acik = [{"sembol": f"X{i}", "giris": 10.0, "stop": 9.0, "lot": 1000} for i in range(4)]   # 4 000 TL = %4
    assert pozisyon(100_000, 50.0, 48.0, acik=acik)["engel"]


def test_sektor_siniri():
    acik = [{"sembol": "AKBNK.IS", "giris": 10, "stop": 9.5, "lot": 10}, {"sembol": "GARAN.IS", "giris": 10, "stop": 9.5, "lot": 10}]
    assert "sektör" in pozisyon(100_000, 50.0, 48.0, acik=acik, sembol="YKBNK.IS")["engel"]
    assert pozisyon(100_000, 50.0, 48.0, acik=acik, sembol="THYAO.IS")["engel"] is None


def test_dusus_freni():
    assert dusus_freni(95, 100)[1] == "normal"
    assert dusus_freni(89, 100)[1] == "yarim"
    assert dusus_freni(85, 100)[1] == "dur"
    assert pozisyon(89_000, 50.0, 48.0, zirve=100_000)["risk_orani"] == pytest.approx(0.0025)
    assert pozisyon(84_000, 50.0, 48.0, zirve=100_000)["lot"] == 0


def test_yarim_kelly_bilgi():
    assert yarim_kelly(0.5, 2.0, -1.0) == pytest.approx(0.125)
    assert yarim_kelly(0.3, 1.0, -1.0) == 0.0


def test_viop_surdurme():
    # 10 sözleşme × 100 çarpan × 50 TL = 50 000 TL, teminat %10 → 5 000 başlangıç, 3 750 sürdürme
    v = viop_durumu(10, 100, 49.0, 50.0, 0.10, 5000)
    assert v["baslangic"] == pytest.approx(5000) and v["surdurme"] == pytest.approx(3750)
    assert v["hesap_degeri"] == pytest.approx(4000) and v["uyari"]
    assert v["cagri_fiyati"] == pytest.approx(48.75)


def test_gunluk_karne_ve_uyari():
    df = pd.DataFrame({"tarih": ["2026-01-01"] * 3, "sembol": ["A", "B", "C"], "yon": [1, 1, 1], "giris": [10, 10, 10],
                       "stop": [9, 9, 9], "cikis": [12, 9, np.nan], "lot": [100, 100, 100],
                       "cikis_tarih": ["2026-01-05", "2026-01-06", None], "not": ["", "", ""]})
    assert list(r_carpani(df).round(6)[:2]) == [2.0, -1.0]
    k = karne(df)
    assert k["n"] == 2 and k["beklenti_R"] == pytest.approx(0.5) and "anlamlı değil" in k["uyari"] and k["acik"] == 1
    assert sermaye_egrisi(df, 10_000) == (pytest.approx(10_100), pytest.approx(10_200))
