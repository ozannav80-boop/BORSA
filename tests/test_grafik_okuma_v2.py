"""Grafik okuması v2 (ozet.grafik_okuma_v2, PLAN.md madde 26): kurallar, geleceği görmeme ve gerçek hisse vakaları."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import ozet as O
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

KOK = Path(__file__).resolve().parent.parent
ONBELLEK = KOK / "olcum" / "onbellek"


def _x():
    return gostergeler(sabit_ohlcv())


def _kurallar(g):
    """Her okumada geçerli olması gerekenler."""
    p = g["plan"]
    a, c = p["atr"], p["fiyat"]
    if p["hedef1"] is not None:
        assert p["hedef1"] >= c + O.V2_SATIS_MIN_ATR * a - 0.02 * a          # satış yeri en az 1 ATR yukarıda (yuvarlama payı)
    if p["stop"] is not None:
        giris = min(c, g["alim"]["ust"])
        assert giris - p["stop"] >= O.V2_STOP_MIN_ATR * a - 0.02 * a      # zarar kes en az 1 ATR
    if g["engel_once"] is not None:
        assert g["engel_once"]["alt"] < c + O.V2_SATIS_MIN_ATR * a
    for m in [z for z in (g["alim"], g["satis"], g["alim2"], g["satis2"]) if z]:
        assert not (m["tur"] == {"pivot"} and m["puan"] < O.V2_ESIK)    # zayıf tek pivot elenmiş


def test_v2_kurallari_her_gunde():
    x = _x()
    for t in range(300, len(x), 40):
        _kurallar(O.grafik_okuma_v2(x.iloc[:t + 1]))


def test_v2_gelecegi_gormuyor():
    """Göstergeler tam veriyle hesaplanıp t'de kesilse de, yalnızca t'ye kadarki ham veriyle hesaplansa da okuma aynı."""
    ham = sabit_ohlcv()
    tam = gostergeler(ham)
    for t in (320, 400, 480):
        a = O.grafik_okuma_v2(tam.iloc[:t + 1])
        b = O.grafik_okuma_v2(gostergeler(ham.iloc[:t + 1]))
        assert a["kod"] == b["kod"]
        for k, v in a["plan"].items():
            if isinstance(v, float):
                assert v == pytest.approx(b["plan"][k], rel=1e-6, abs=1e-9)
            else:
                assert v == b["plan"][k]


def test_olcum_gunluk_okumalari_gelecegi_gormuyor():
    from olcum.grafik_okuma_v2_testi import gunluk_okumalar
    x = _x()
    tam = gunluk_okumalar(x.iloc[:330])
    kes = gunluk_okumalar(x.iloc[:300])
    pd.testing.assert_frame_equal(tam.iloc[:len(kes)], kes)


def test_bollinger_yalnizca_dogru_rolde():
    x = _x().iloc[:400].copy()
    c = float(x["Close"].iloc[-1])
    x.loc[x.index[-1], ["BBl", "BBu"]] = [c * 1.01, c * 1.05]           # fiyat bandın altında: alt bant direnç olamaz
    des, dir_, *_ = O.okuma_seviyeleri_v2(x)
    assert not any("Bollinger" in k for m in des + dir_ for k in m["kaynak"])
    x.loc[x.index[-1], ["BBl", "BBu"]] = [c * 0.99, c * 1.01]           # bant içinde: alt destek, üst direnç
    des, dir_, *_ = O.okuma_seviyeleri_v2(x)
    assert not any("üst bandı" in k for m in des for k in m["kaynak"])
    assert not any("alt bandı" in k for m in dir_ for k in m["kaynak"])


def test_onay_ikisi_gerekir():
    i = pd.date_range("2024-01-01", periods=25, freq="B")
    d = pd.DataFrame({"Open": 10.0, "High": 10.5, "Low": 9.5, "Close": 10.0, "Volume": 1000.0}, index=i)
    d.iloc[-1] = [10.0, 10.3, 9.0, 10.2, 1000.0]        # yeşil + alt iğne (1,0/1,3 ≥ %40), hacim normal
    ok, g = O.onay_v2(d)
    assert ok and g == ["yeşil mum", "uzun alt iğne"]
    d.iloc[-1] = [10.0, 10.3, 9.9, 10.2, 1000.0]        # yalnızca yeşil
    assert not O.onay_v2(d)[0]
    d.iloc[-1] = [10.2, 10.3, 9.9, 10.0, 1300.0]        # kırmızı, iğne yok, hacim 1,3×: tek şart
    assert not O.onay_v2(d)[0]


def test_trend_etiketi():
    d = pd.DataFrame({"Close": [110.0], "SMA50": [105.0], "SMA200": [100.0]})
    assert O.trend_etiketi(d) == "trend alımı"
    d["SMA50"] = 95.0
    assert O.trend_etiketi(d) == "tepki alımı"


def test_v1_degismedi():
    """v1 (canlı karnenin ölçtüğü) aynı sonucu verir: v2 ayrı fonksiyon."""
    x = _x().iloc[:420]
    g = O.grafik_okuma(x)
    assert set(g) >= {"plan", "kod", "alim_sinyali"} and "etiket" not in g


# ---- gerçek hisse vakaları: olcum/onbellek'teki veriyle, belirli bir günün okuması (veri yoksa atlanır).
# Yeni vaka eklemek için listeye (sembol, tarih) yaz; kurallar ve okunabilirlik kontrol edilir.
VAKALAR = [
    ("SASA.IS", "2026-12-11"),
    ("ASELS.IS", "2026-12-11"),
    ("GARAN.IS", "2026-12-11"),
    ("THYAO.IS", "2026-12-11"),
    ("AAPL", "2026-12-11"),
    ("EUPWR.IS", "2026-12-11"),
]


@pytest.mark.parametrize("sembol,tarih", VAKALAR)
def test_vaka(sembol, tarih):
    f = ONBELLEK / f"{sembol.replace('.', '_')}_1d.parquet"
    if not f.exists():
        pytest.skip("önbellekte veri yok")
    x = gostergeler(pd.read_parquet(f))
    x = x[x.index <= pd.Timestamp(tarih)]
    if len(x) < 300:
        pytest.skip("veri kısa")
    from seviyeler import trend_cizgileri
    g = O.grafik_okuma_v2(x, trend_cizgileri(x), sembol.endswith(".IS"))
    _kurallar(g)
    p = g["plan"]
    if p["alim_ust"] is not None:
        assert p["alim_ust"] <= p["fiyat"] * 1.001 and p["fiyat"] - p["alim_ust"] <= O.V2_ASAGI_ATR * p["atr"]
    assert g["etiket"] in ("trend alımı", "tepki alımı")
    assert g["ne_yapmali"] and all("RSI" not in m for _, m in g["senaryolar"])
