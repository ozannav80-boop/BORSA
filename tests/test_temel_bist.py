"""PLAN.md 62 (T21–T23): temel puanın BIST geçmişinde sınanması. Ağsız; indirilen veriyi kullanmaz."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from bilanco import enflasyon as E, gecmis, olcu, tablo as T
from olcum import temel_bist_testi as Q


def _tablo(endeksli=True, son=(2026, 9)):
    """Kaynağın bugün verdiği tablo: ara dönem kârı bir yıl sonraki raporun parasıyla yazılıdır."""
    d = {}
    for y in range(2019, 2027):
        for a in (3, 6, 9, 12):
            if (y, a) <= son:
                b = 100. * (y - 2018) * a / 12
                k = 1.0
                if endeksli and y >= 2023 and a != 12 and (y + 1, a) <= son:
                    k = E.carpan((y, a), (y + 1, a))
                d[(y, a)] = dict(net=b * k, net_bilanco=b, satis=10 * b * k, ozkaynak=1000. * (y - 2018), aktif=3000., sermaye=100., fvok=2 * b * k, amortisman=b * k)
    t = dict(kod="X", tur=T.SANAYI, son=son, donem=d, para="TRY")
    return T.hazirla(t)


def test_yeniden_yazilan_kar_o_gunku_haline_doner():
    t = _tablo()
    assert t["endeksli"] and t["donem"][(2025, 9)]["net"] > 1.1 * t["donem"][(2025, 9)]["net_bilanco"]
    y = Q.kes(t, (2025, 9))
    assert y["donem"][(2025, 9)]["net"] == pytest.approx(y["donem"][(2025, 9)]["net_bilanco"]) and max(y["donem"]) == (2025, 9) and t["donem"][(2025, 9)]["net"] > y["donem"][(2025, 9)]["net"]


@pytest.mark.parametrize("d", [(2021, 9), (2022, 9), (2025, 6)])
def test_sonraki_donemler_sonucu_degistirmez(d):
    """d'den sonraki bütün dönemler bozulsa da o günün ölçüleri aynı kalır (2024'ten sonrası için yalnız para çevrimi sonraki raporun varlığına bakar, tutarına değil)."""
    t = _tablo()
    a = olcu.hesapla(Q.kes(t, d))
    for q in t["donem"]:
        if q > d:
            t["donem"][q] = {k: -7e6 for k in t["donem"][q]}
    b = olcu.hesapla(Q.kes(t, d))
    assert a["net"] == b["net"] and a["roe"] == b["roe"] and a["satis_buyume"] == b["satis_buyume"] and a["f"] == b["f"]


def test_bilanco_yasal_son_gunden_once_bilinmez():
    son = {(2017, 12): date(2018, 3, 11), (2018, 3): date(2018, 5, 10), (2018, 6): date(2018, 8, 19), (2023, 12): date(2024, 5, 20), (2024, 3): date(2024, 6, 21), (2024, 6): date(2024, 9, 30), (2024, 12): date(2025, 3, 11)}
    assert all(gecmis.bilinir(d) > g for d, g in son.items())
    assert Q.beklenen(pd.Timestamp("2024-04-30")) == (2023, 9) in Q.BOZUK and Q.beklenen(pd.Timestamp("2024-05-31")) == (2023, 12) and Q.beklenen(pd.Timestamp("2023-02-28")) == (2022, 9)


def test_piyasa_degeri_bolunmeyi_geri_alir(monkeypatch):
    ix = pd.bdate_range("2020-01-01", periods=400)
    b = pd.Series(0., index=ix)
    b.iloc[100], b.iloc[300] = 2., 5.                                           # bugünkü fiyat iki bedelsize göre düzeltilmiş
    monkeypatch.setattr(Q, "fiyatlar", lambda: {"X.IS": pd.DataFrame({"Close": 10., "Stock Splits": b}, index=ix)})
    assert Q.piyasa("X.IS", 100., (2019, 12), ix[50]) == pytest.approx(10 * 2 * 5 * 100)      # o gün fiyat 100, pay 100
    assert Q.piyasa("X.IS", 100., (2019, 12), ix[200]) == pytest.approx(10 * 5 * 200)         # ilk bedelsizden sonra fiyat 50, pay 200
    assert Q.piyasa("X.IS", 200., (2020, 6), ix[200]) == pytest.approx(10 * 5 * 200)          # yeni bilanço payı zaten 200 yazıyor


def test_portfoy_elle(monkeypatch):
    ix = pd.bdate_range("2024-01-01", periods=200)
    def x(g):
        c = 100 * (1 + g) ** np.arange(200)
        return pd.DataFrame({"Open": c, "Close": c, "Adj Close": c, "Stock Splits": 0.}, index=ix)
    monkeypatch.setattr(Q, "fiyatlar", lambda: {"XU100.IS": x(.001), "A.IS": x(.002), "B.IS": x(.0)})
    F = Q.Fiyatlar(["A.IS", "B.IS"])
    b, r = F.dilim(ix[10], ["A.IS"], "Adj Close")
    assert b == 11 and len(r) == Q.TUT and r[0] == pytest.approx(-Q.MASRAF) and r[5] == pytest.approx(.002) and r[-1] == pytest.approx(.002 - Q.MASRAF)
    _, r2 = F.dilim(ix[10], ["A.IS", "B.IS"], "Adj Close")
    assert .0009 < r2[5] < .0011 and F.dilim(ix[-1], ["A.IS"], "Close") is None


def test_donemler_ve_sart():
    assert [Q.donem_no(pd.Timestamp(g)) for g in ("2018-01-31", "2020-06-30", "2020-07-31", "2023-02-28", "2023-05-31", "2024-04-30", "2024-05-31", "2026-11-30")] == [0, 0, 1, 1, None, None, 2, 2]


def test_ekrandaki_hukum_kayitli_sonuctan_gelir():
    import json
    from pathlib import Path

    from bilanco import karne as K
    m = K.bist_notu()
    if not Q.CIKTI.exists():
        assert m == "BIST'te sınanmadı." and K.bist_kisa() == ""
        return
    j = json.loads(Q.CIKTI.read_text(encoding="utf-8"))
    assert ("geçmedi" in m) == (j["t21"]["sonuc"] == "GEÇMEDİ") == bool(K.bist_kisa()) and m in K.sinav_notu()
    r = Q.RAPOR.read_text(encoding="utf-8")
    assert all(f"**{j[t]['sonuc']}**" in r for t in ("t21", "t22", "t23")) and "hayatta kalma" in r and "Yatırım tavsiyesi değildir" in r
    kok = Path(__file__).resolve().parents[1]
    assert "K.bist_kisa()" in (kok / "bilanco" / "ekran.py").read_text(encoding="utf-8") and "K.bist_notu()" in (kok / "sayfalar" / "sirketler.py").read_text(encoding="utf-8")
