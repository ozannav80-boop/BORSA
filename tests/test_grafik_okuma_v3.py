"""Grafik okuması v3 (ozet.grafik_okuma_v3, PLAN.md madde 27): kırılım, sert mum, güçlü destek; TUPRS vakası."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import ozet as O
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

VERI = Path(__file__).resolve().parent / "veri"


def _tuprs():
    h = pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True)
    return gostergeler(h)


@pytest.fixture(scope="module")
def tuprs():
    from seviyeler import trend_cizgileri
    d = _tuprs()
    return d, O.grafik_okuma_v3(d, trend_cizgileri(d), True)


# ---- kullanıcının vakası: TUPRS 11.12.2026, kapanış 317,50, gün −%4,44 (v1 "fiyat alım yerinde" demişti)
def test_tuprs_kirilim_alim_demez(tuprs):
    d, g = tuprs
    assert d["Close"].iloc[-1] == pytest.approx(317.5)
    assert g["gun_degisim"] == pytest.approx(-0.0444, abs=5e-4) and g["sert_hareket"]
    assert g["kod"] == "kirilim_asagi" and not g["alim_sinyali"]
    assert "alım yok" in g["ne_yapmali"] and "alım yerinde" not in g["ne_yapmali"]
    alt, ust, k = g["kirilim"]
    assert k == 0 and 320 <= alt <= ust <= 327                       # kırılan bant tabanı (3–8 Aralık dipleri)


def test_tuprs_sert_mum_ve_uzun_vade(tuprs):
    _, g = tuprs
    assert g["sert_mum"]
    assert g["uzun_vade"] == "yukarı ama bozuluyor"                  # SMA20 < SMA50, fiyat SMA200 üstünde


def test_tuprs_rol_degisimi_ve_seviyeler(tuprs):
    d, g = tuprs
    p = g["plan"]
    assert g["engel_once"]["kaynak"] == ["kırılan destek"]          # kırılan destek ilk direnç
    assert p["engel"] == pytest.approx(324.75, abs=0.5)
    assert p["hedef1"] == pytest.approx(float(d["SMA20"].iloc[-1]), abs=1.0)   # sonra SMA20 (~333)
    s200 = float(d["SMA200"].iloc[-1])
    # Ön kayıtlı puanlamada SMA200 + 300 bölgesi (kullanıcının "asıl destek"i) yalnızca 4 puan alır (tek temas):
    # güçlü sayılmaz, ama senaryoda sıradaki bölge olarak (zayıf) yazılır. Eşik bu vakaya göre değiştirilmedi.
    des = O.okuma_seviyeleri_v2(d, None, yuvarlak=True)[0]
    s200_bolge = next(m for m in des if m["alt"] - 1 <= s200 <= m["ust"] + 1)
    assert any("yuvarlak sayı 300" in k for k in s200_bolge["kaynak"]) and s200_bolge["puan"] < O.V3_GUCLU
    asagi = dict(g["senaryolar"])["Aşağı"]
    assert "zayıf" in asagi and "301" in asagi                        # SMA200 bölgesi senaryoda sırayla geçer
    assert p["stop"] < p["alim_alt"] - 0.3 * p["atr"]                # zarar kes güçlü desteğin altında
    adlar = [e for e, _ in g["senaryolar"]]
    assert {"Aşağı", "Tepki", "Sahte kırılım"} <= set(adlar)


# ---- genel kurallar
def test_sert_satis_mumu():
    i = pd.date_range("2024-01-01", periods=30, freq="B")
    d = pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.0, "Volume": 1000.0, "ATR": 2.0}, index=i)
    d.iloc[-1] = [100.0, 100.5, 95.5, 96.0, 1300.0, 2.0]           # −%4, dipte kapanış, hacim 1,3×
    assert O.sert_satis_mumu(d)
    d.iloc[-1] = [100.0, 100.5, 95.5, 96.0, 1000.0, 2.0]           # hacim normal
    assert not O.sert_satis_mumu(d)
    d.iloc[-1] = [100.0, 100.5, 95.5, 98.0, 1300.0, 2.0]           # kapanış dipte değil
    assert not O.sert_satis_mumu(d)


def test_kirilim_geri_alininca_biter():
    c = np.array([110.0, 109.0, 104.0, 103.0])
    d = pd.DataFrame({"Close": c})
    assert O.kirilim_v3(d, {1: (105.0, 106.0)}) is not None or O.kirilim_v3(d, {2: (105.0, 106.0)})
    assert O.kirilim_v3(d, {2: (105.0, 106.0)}) == (105.0, 106.0, 1)
    d2 = pd.DataFrame({"Close": [110.0, 104.0, 107.0]})              # kırıldı, sonra üst kenarın üstünde kapandı
    assert O.kirilim_v3(d2, {1: (105.0, 106.0), 2: (105.0, 106.0)}) is None


def test_kirilim_v3_alttan_girip_donmek_direncten_donus():
    """PLAN.md 41, kullanıcının örneği (BIMAS 16.12.2026): bölge 392,25–394,34; kapanışlar 374, 378, 386, 393,25,
    382,75. Fiyat bölgeye alttan girdi, tutunamadı: 'destek kırıldı' değil 'dirençten dönüş'; alım yine yok."""
    bolge = (392.25, 394.34)
    d = pd.DataFrame({"Close": [374.0, 378.0, 386.0, 393.25, 382.75]})
    z = O.kirilim_v3(d, {1: bolge})
    assert z == (bolge[0], bolge[1], 0) and O.kirilim_turu(d, z) == "direnc_donusu"
    c = np.r_[np.linspace(350.0, 372.0, 145), [374.0, 378.0, 386.0, 393.25, 382.75]]
    i = pd.bdate_range("2026-05-01", periods=len(c), name="Date")
    o = np.r_[c[0], c[:-1]]
    x = gostergeler(pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.004, "Low": np.minimum(o, c) * 0.996,
                                  "Close": c, "Volume": 1_000_000.0}, index=i))
    g = O.grafik_okuma_v3(x, None, True, onceki={1: bolge})
    assert g["kirilim_tur"] == "direnc_donusu" and not g["alim_sinyali"] and g["kod"] == "kirilim_asagi"
    assert "Destek kırıldı" not in g["ne_yapmali"] and "Dirençten dönüş" in g["ne_yapmali"]
    assert "394,34" in g["ne_yapmali"]
    assert not any(b == "Sahte kırılım" for b, _ in g["senaryolar"])
    assert O.KONUM_CUMLE["direnc_donusu"] and "Destek" not in O.KONUM_CUMLE["direnc_donusu"]


def test_uzun_vade_etiketleri():
    n = 30
    base = {"Close": [120.0] * n, "SMA20": [115.0] * n, "SMA50": [110.0] * n, "SMA200": [100.0] * n}
    assert O.uzun_vade_v3(pd.DataFrame(base)) == "yukarı"
    assert O.uzun_vade_v3(pd.DataFrame(dict(base, SMA20=[105.0] * n))) == "yukarı ama bozuluyor"
    assert O.uzun_vade_v3(pd.DataFrame(dict(base, Close=[95.0] * n))) == "aşağı"


def test_yuvarlak_adim():
    assert O.yuvarlak_adim(317.5) == 50 and O.yuvarlak_adim(138.8) == 50 and O.yuvarlak_adim(1.29) == pytest.approx(0.5)


def test_v3_kurallari_ve_v2_degismedi():
    x = gostergeler(sabit_ohlcv())
    for t in range(300, len(x), 60):
        d = x.iloc[:t + 1]
        g = O.grafik_okuma_v3(d)
        p = g["plan"]
        if g["alim"]:
            assert g["alim"]["puan"] >= O.V3_GUCLU
            assert min(p["fiyat"], g["alim"]["ust"]) - p["stop"] >= O.V2_STOP_MIN_ATR * p["atr"] - 0.02 * p["atr"]
        if p["hedef1"] is not None:
            assert p["hedef1"] >= p["fiyat"] + p["atr"] - 0.02 * p["atr"]
        if g["alim_sinyali"]:
            assert not g["kirilim"] and not g["sert_mum"] and g["risk_odul"] >= O.V3_RR_MIN
        # v2 yuvarlak sayı görmez (RAPOR_25 tekrarlanabilir kalsın)
        assert not any("yuvarlak" in k for m in O.okuma_seviyeleri_v2(d)[0] for k in m["kaynak"])


def test_v3_gelecegi_gormuyor():
    ham = sabit_ohlcv()
    tam = gostergeler(ham)
    for t in (330, 420):
        a = O.grafik_okuma_v3(tam.iloc[:t + 1])
        b = O.grafik_okuma_v3(gostergeler(ham.iloc[:t + 1]))
        assert a["kod"] == b["kod"] and a["kirilim"] == b["kirilim"]
        for k, v in a["plan"].items():
            if isinstance(v, float):
                assert v == pytest.approx(b["plan"][k], rel=1e-6, abs=1e-9)


def test_olcum_okumalari_gelecegi_gormuyor_ve_panelle_ayni():
    """Ölçümdeki önbellekli kırılım ile panelin kendi hesapladığı aynı; sonradan gelen günler eskiyi değiştirmez."""
    from olcum.grafik_okuma_v3_testi import gunluk_okumalar
    x = gostergeler(sabit_ohlcv())
    tam = gunluk_okumalar(x.iloc[:300])
    kes = gunluk_okumalar(x.iloc[:290])
    pd.testing.assert_frame_equal(tam.iloc[:len(kes)], kes)
    from seviyeler import trend_cizgileri
    for t in (270, 299):
        d = x.iloc[:t + 1]
        g = O.grafik_okuma_v3(d, trend_cizgileri(d))          # panel: onceki kendisi hesaplar
        r = tam.loc[x.index[t]]
        assert g["kod"] == r["kod"] and bool(g["kirilim"]) == r["kirilim"]


def test_harita_v3_tuprs(tuprs):
    _, g = tuprs
    h = O.harita_v3(g, gecti=False)
    adlar = [a for a, _, _ in h["satirlar"]]
    assert adlar[0] == "Güçlü destek" and "İlk direnç" in adlar and "Risk / ödül" in adlar
    assert "alım yok" in h["ne"]
    n = O.sert_hareket_notu(g, "TUPRS", etken_var=True)
    assert n and n["renk"] == "neg" and "emtia" in n["metin"] and "%-4,4" in n["metin"].replace("−", "-")


def test_harita_v3_gecmezse_alim_demez():
    g = {"kod": "alim_onayli", "ne_yapmali": "… alım …", "onay_gerekce": ["yeşil mum", "hacim yüksek"], "etiket": "trend alımı",
         "plan": {"stop": 95.0}, "satis": {"alt": 110.0, "ust": 111.0}, "alim": {"alt": 99.0, "ust": 100.0},
         "risk_odul": 1.2, "durak": None, "engel_once": None}
    h = O.harita_v3(g, gecti=False)
    assert "tek başına alım sinyali değil" in h["ne"] and "geçmedi" in h["ne"]
    assert h["rr_uyari"] and "1,5" in h["rr_uyari"]
    assert O.harita_v3(g, gecti=True)["ne"] == "… alım …"


def test_cikarim_kirilimda_alim_demez():
    b = O.bolgeler({"fiyat": 100, "atr": 2, "alim_alt": 97, "alim_ust": 99, "stop": 94, "hedef1": 110, "hedef2": None,
                    "kirilim": 110, "risk_odul": 2.0, "destek_kaynak": [], "direnc_kaynak": [], "engel": None})
    c = O.cikarim({"etiket": "AL", "renk": "poz"}, "yukarı", "yukarı", b, [], "kirilim_asagi")
    assert c["baslik"] != "Alım yapılabilir" and "kırıldı" in c["metin"]
