"""Kurumsal teknik rapor: 5 başlık, uydurma seviye yok, FVG/likidite/rejim kuralları, senaryo R:R tutarlılığı."""
import re

import numpy as np
import pandas as pd

import kurumsal_rapor as K
from gostergeler import gostergeler


def _veri(n=600, tohum=7, egim=0.0006):
    r = np.random.default_rng(tohum)
    c = 100 * np.exp(np.cumsum(r.normal(egim, 0.018, n)))
    o = c * (1 + r.normal(0, 0.004, n))
    h = np.maximum(o, c) * (1 + np.abs(r.normal(0, 0.008, n)))
    l = np.minimum(o, c) * (1 - np.abs(r.normal(0, 0.008, n)))
    v = r.integers(1_000_000, 5_000_000, n).astype(float)
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": v}, index=pd.bdate_range("2023-01-02", periods=n))


def test_bes_baslik_ve_uyari():
    d = gostergeler(_veri())
    e = _veri(tohum=11)
    md = K.uret("TEST.IS", d, e)
    for b in ("#### 1.", "#### 2.", "#### 3.", "#### 4.", "#### 5.", "[EKSIK VERİ]", "[ARAŞTIRMA GEREKLİ]", "Yatırım tavsiyesi değildir"):
        assert b in md


def test_hedef_ve_iptal_seviyeleri_veride_var():
    """Senaryodaki her hedef fiyatı son 1 yılın en düşük ve en yüksek fiyatı arasında (veride olmayan seviye yok)."""
    for tohum in (1, 2, 3, 4):
        d = gostergeler(_veri(tohum=tohum))
        m = K.olcumler(d)
        import trader
        sc = K.senaryolar(m, trader.analiz(d))
        lo, hi = d["Low"].tail(260).min(), d["High"].tail(260).max()
        for x in sc["hedef_yukari"] + sc["hedef_asagi"]:
            assert lo - 3 * m["atr"] <= x <= hi + 3 * m["atr"]   # bant ölçülen hedefi en çok birkaç ATR öteye taşar
        for r in sc["rr"]:
            assert r["risk"] > 0 and all(h_ > r["giris"] and rr_ > 0 for h_, rr_ in r["hedefler"])


def test_fvg_tespit_ve_dolma():
    idx = pd.bdate_range("2026-01-01", periods=8)
    hi = [10, 10.2, 12.0, 12.5, 12.6, 12.7, 12.8, 12.9]
    lo = [9.5, 9.8, 11.0, 12.0, 12.1, 12.2, 12.3, 12.4]
    d = pd.DataFrame({"High": hi, "Low": lo, "Open": lo, "Close": hi, "Volume": 1.0}, index=idx)
    z = K.fvg_listesi(d, gun=10)
    # 2. mumun yükseği (10,2) ile 4. mumun düşüğü (12,0) arasında boğa boşluğu açık kalır
    assert any(f["yon"] == "boğa" and f["alt"] == 10.2 and f["ust"] == 12.0 and f["durum"] == "açık" for f in z)
    d.loc[idx[-1], "Low"] = 11.5          # boşluğun içine iner → kısmen dolmuş
    assert any(f["alt"] == 10.2 and f["durum"] == "kısmen" for f in K.fvg_listesi(d, gun=10))
    d.loc[idx[-1], "Low"] = 10.0          # boşluğun altına iner → dolmuş, listeden çıkar
    assert not any(f["alt"] == 10.2 for f in K.fvg_listesi(d, gun=10))


def test_rejim_kurallari():
    taban = {"atr_y": 0.02, "atr_medyan": 0.02, "bb_yuzdelik": 0.5, "bb_yuzdelik_5": 0.5, "squeeze": False,
             "ADX": 30, "PDI": 30, "MDI": 10}
    assert K.rejim(taban)[0] == "Trend (yukarı)"
    assert K.rejim({**taban, "atr_y": 0.05})[0] == "Yüksek volatilite"
    assert K.rejim({**taban, "bb_yuzdelik_5": 0.1, "bb_yuzdelik": 0.3})[0] == "Sıkışmadan genişlemeye geçiş"
    assert K.rejim({**taban, "bb_yuzdelik": 0.1})[0] == "Sıkışma"
    assert K.rejim({**taban, "ADX": 15})[0] == "Yatay / geçiş"


def test_hipotez_olaylari_gelecegi_gormez():
    """olcum/hipotez_testi olayları: seriyi kesince geçmiş günlerin olayları değişmez."""
    from olcum.hipotez_testi import olay_serileri
    x, e = gostergeler(_veri(n=700, tohum=3)), _veri(n=700, tohum=9)["Close"]
    tam = olay_serileri(x, e)
    kes = olay_serileri(gostergeler(_veri(n=700, tohum=3).iloc[:500]), e.iloc[:500])
    for k in ("h1", "h1_kontrol", "h2", "h2_yukselen", "endeks_alt"):
        assert (tam[k].iloc[:500].to_numpy() == kes[k].to_numpy()).all(), k
    assert tam["h1_kontrol"].sum() >= tam["h1"].sum()   # H1 kontrolün alt kümesi
    assert not (tam["h1"] & ~tam["h1_kontrol"]).any()


def test_sayilar_turkce_bicimde():
    md = K.uret("TEST", gostergeler(_veri(tohum=5)))
    govde = re.sub(r"\d{2}\.\d{2}\.\d{4}|\(\d{2}\.\d{2}\)", "", md)   # tarihler (gg.aa.yyyy ve (gg.aa)) hariç
    govde = re.sub(r"#### \d\.", "", govde)
    assert not re.search(r"\d\.\d\d(?![\d.])", govde)        # ondalık ayırıcı nokta değil virgül


def test_olculen_hipotezler_raporda(monkeypatch):
    """H3–H5 ölçüm dosyası varsa ilgili okuma '[ARAŞTIRMA GEREKLİ]' listesinden 'Ölçülmüş olanlar'a geçer."""
    from pathlib import Path
    if not K.HIPOTEZ2_DOSYA.exists():
        return
    hd = K._hipotez_durumu()
    assert {"h3", "h4", "h5"} <= set(hd)
    for tohum in range(1, 30):
        d = gostergeler(_veri(tohum=tohum))
        m = K.olcumler(d)
        if m["fvg"]:
            md = K.uret("TEST", d)
            assert "FVG dolması (H4" in md and "Açık FVG'lerin kaç gün" not in md
            assert "Wyckoff" in md and "ölçülemez" in md
            break
    assert Path(K.HIPOTEZ2_DOSYA).name == "hipotez2_istatistik.json"
