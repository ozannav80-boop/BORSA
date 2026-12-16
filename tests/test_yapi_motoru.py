"""Yapı motoru (PLAN.md 37B): geleceği görmeme, elle kurulmuş örnek, haftalık yapı, hata dayanıklılığı."""
import numpy as np
import pandas as pd

import yapi_motoru as Y
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

KOLON = ["sinyal", "sinyal_htfsiz", "dokunus", "stop", "tp1", "rr", "z_alt", "z_ust", "kir_b", "htf", "gunluk"]


def _esit(a, b):
    a, b = a.reset_index(drop=True), b.reset_index(drop=True)
    for k in KOLON:
        x, y = a[k], b[k]
        if not pd.api.types.is_numeric_dtype(x) or x.dtype == bool:
            assert (x.astype(object).fillna("-") == y.astype(object).fillna("-")).all(), k
        else:
            assert np.allclose(x.to_numpy(float), y.to_numpy(float), equal_nan=True), k


def test_gelecegi_gormuyor():
    for seed in (0, 1, 2):
        x = gostergeler(sabit_ohlcv(700, seed=seed))
        x["Volume"] = x["Volume"] * 1e3
        tam = Y.seriler(x)
        for kes in (300, 451, 650):
            _esit(tam.iloc[:kes], Y.seriler(x.iloc[:kes]))


def test_haftalik_yapi_tamamlanmamis_haftayi_kullanmaz():
    x = sabit_ohlcv(400, seed=3)
    s = Y.haftalik_yapi_serisi(x)
    # aynı haftanın bütün günleri aynı değeri taşır (yalnız önceki haftalar kullanılır)
    hafta = pd.DatetimeIndex(x.index).to_period("W-FRI")
    assert s.groupby(hafta).nunique(dropna=False).max() == 1
    assert set(s.dropna()) <= {"yukselis", "dusus", "yatay"}


def _zigzag():
    """Elle kurulmuş seri: 10 gün +10 yükseliş, 6 gün −9,5 geri çekilme (her dalga 0,5 yukarı: HH-HL). Geri çekilme,
    kırılımı başlatan dibe (talep bölgesine) iner; mumlar düşüşte kırmızı, hacim sabit."""
    pts = [(0, 100.0)]
    while pts[-1][0] < 300:
        g, p = pts[-1]
        pts += [(g + 10, p + 10), (g + 16, p + 0.5)]
    x = np.arange(300)
    c = np.interp(x, [a for a, _ in pts], [b for _, b in pts])
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) + 0.4, "Low": np.minimum(o, c) - 0.4, "Close": c,
                         "Volume": np.full(300, 1e6)}, index=pd.bdate_range("2024-01-01", periods=300))


def _teyitli(d, gunler):
    """Verilen günlerde mumu yeşil (kapanış aralığın üst %10'unda) ve hacmi 2 kat yap; High/Low değişmez."""
    d = d.copy()
    for t in gunler:
        lo, hi = d.at[t, "Low"], d.at[t, "High"]
        d.at[t, "Open"], d.at[t, "Close"], d.at[t, "Volume"] = lo + 0.1 * (hi - lo), hi - 0.1 * (hi - lo), 2e6
    return d


def test_sinyal_yalniz_butun_sartlar_birlikteyken():
    d = gostergeler(_zigzag())
    s = Y.seriler(d, bist=False)
    dok = s[s["dokunus"]]
    assert len(dok) >= 5                               # her dalgada bölgeye ilk dönüş var
    assert not s["sinyal"].any()                       # ama kırmızı mum + sabit hacim: hiç sinyal yok
    assert (dok["neden"] == "mum").all()
    s2 = Y.seriler(gostergeler(_teyitli(d, dok.index)[["Open", "High", "Low", "Close", "Volume"]]), bist=False)
    assert s2.loc[dok.index, "hacim_ok"].all() and s2.loc[dok.index, "mum"].all()
    # sinyal yalnız haftalık yükselişte ve R/Ö ≥ 2 iken
    sg = s2[s2["sinyal"]]
    assert len(sg) and (sg["htf"] == "yukselis").all() and (sg["rr"] >= Y.RR_MIN).all()
    assert set(s2.loc[s2["dokunus"] & ~s2["sinyal"], "neden"]) <= {"htf", "rr"}


def test_elle_ornek_seviyeler():
    d0 = gostergeler(_zigzag())
    dok = Y.seriler(d0, bist=False)
    dok = dok[dok["dokunus"]].index
    d = gostergeler(_teyitli(d0, dok)[["Open", "High", "Low", "Close", "Volume"]])
    s = Y.seriler(d, bist=False)
    t = pd.Timestamp("2024-03-07")
    r, i = s.loc[t], d.index.get_loc(t)
    assert r["sinyal"] and r["htf"] == "yukselis"
    # bölge: kırılımı başlatan dip (2. dalganın dibi 101,0 → düşük 100,6)
    assert np.isclose(r["z_alt"], 100.6)
    a, c = d["ATR"].iloc[i], d["Close"].iloc[i]
    assert np.isclose(r["stop"], 100.6 - 0.25 * a)                         # yapısal zarar kes
    assert Y.STOP_MIN * a <= c - r["stop"] <= Y.STOP_MAX * a
    assert np.isclose(r["tp1"], 110.4)                                     # ilk teyitli tepe (110 + 0,4)
    assert np.isclose(r["rr"], (110.4 - c) / (c - r["stop"]))
    y = Y.oku(d.loc[:t], bist=False)
    assert y["durum"] == "sinyal" and np.isclose(y["plan"]["stop"], r["stop"])


def test_eksik_ve_kisa_veri():
    assert len(Y.seriler(sabit_ohlcv(5))) == 5
    x = gostergeler(sabit_ohlcv(300))
    x.iloc[100:105, x.columns.get_loc("Close")] = np.nan
    s = Y.seriler(x)
    assert (s["neden"].iloc[100:105] == "veri").all() and not s["sinyal"].iloc[100:105].any()
    y = Y.oku(gostergeler(sabit_ohlcv(300)))
    assert y["durum"] in ("sinyal", "bekliyor", "yok") and Y.yapi_satiri(y).startswith("Haftalık:")
    assert Y.yapi_satiri(None) == "Yapı okunamadı."


def test_panel_notu_kanitsiz_ve_olculmedi():
    assert "Ölçülmedi" in Y.kanit_notu(None)
    assert "yalnız BIST" in Y.kanit_notu({"gecti": True}, "abd_hisse")
    assert "tutmadı" in Y.kanit_notu({"gecti": False, "karar": "GEÇMEDİ"})
    assert "geçti" in Y.kanit_notu({"gecti": True})
    assert "kanıtı yok" in Y.kanit_notu({"gecti": False, "karar": "KARAR VERİLEMEZ (az işlem)"})
    d0 = gostergeler(_zigzag())
    dok = Y.seriler(d0, bist=False)
    dok = dok[dok["dokunus"]].index
    d = gostergeler(_teyitli(d0, dok)[["Open", "High", "Low", "Close", "Volume"]])
    ps = Y.panel_satiri(Y.oku(d.loc[:"2024-03-07"], bist=False), {"gecti": False, "karar": "GEÇMEDİ"})
    assert ps["metin"].startswith("Haftalık: yükselen") and "zarar kes" in ps["sart"] and "tutmadı" in ps["not"]
    assert " al" not in ps["sart"]                    # sinyal günü bile 'al' denmez
