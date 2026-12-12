"""İşlem planı, net karar, sade anlatım ve plan defteri testleri (ağ yok)."""
import numpy as np
import pandas as pd

import anlatim
import defter
import plan
from gostergeler import atr, gostergeler
from seviyeler import seviye_serisi
from yardimci import sabit_ohlcv


def test_fiyat_adimi():
    assert plan.fiyat_adimi(15) == 0.01
    assert plan.fiyat_adimi(137.3) == 0.10
    assert plan.fiyat_adimi(314) == 0.25
    assert plan.fiyat_adimi(3000) == 2.5
    assert plan.fiyat_adimi(314, bist=False) == 0.01


def test_plan_sayilari_tutarli():
    d = sabit_ohlcv(n=600)
    p = plan.islem_plani(d, "X.IS")
    assert p is not None
    if p.get("alim_ust") is not None:
        assert p["stop"] < p["alim_alt"] <= p["alim_ust"] < p["hedef1"] <= p["hedef2"]
        assert abs(p["risk_odul"] - (p["hedef1"] - p["alim_ust"]) / (p["alim_ust"] - p["stop"])) < 0.01
        assert p["alim_alt"] < p["fiyat"] or p["durum_kod"] == "bolgede"
        adim = p["adim"]
        for k in ("alim_alt", "alim_ust", "stop", "hedef1"):
            assert abs(p[k] / adim - round(p[k] / adim)) < 1e-6   # BIST fiyat adımına yuvarlı


def test_canli_plan_gecmis_testle_ayni_kural():
    """Canlı plan (son gün) ile geçmiş testin o gün kullandığı sayılar aynı kuraldan gelir: gelecek veri kullanılmaz."""
    d = sabit_ohlcv(n=600)
    sv = seviye_serisi(d)
    A = atr(d).to_numpy(float)
    for t in (350, 450, 599):
        p = plan.islem_plani(d.iloc[:t + 1], "")
        k = plan._kural(float(d["Close"].iloc[t]), A[t], sv["S1"].iloc[t], sv["R1"].iloc[t])
        if k is None:
            assert p is None or p.get("alim_ust") is None
            continue
        giris, stop, _ = k
        assert abs(p["alim_ust"] - giris) <= p["adim"] + 1e-9
        assert abs(p["stop"] - stop) <= p["adim"] + 1e-9


def test_karne_gelecegi_gormez():
    """Test penceresinin sonundan sonraki fiyatlar bozulsa da, o tarihe kadar biten işlemler değişmez."""
    d = sabit_ohlcv(n=700)
    k1 = plan.plan_karnesi(d.iloc[:600], test_gun=300)
    d2 = d.copy()
    d2.iloc[600:, :4] = d2.iloc[600:, :4] * 3
    k2 = plan.plan_karnesi(d2.iloc[:600], test_gun=300)
    assert k1 == k2


def test_simule_temkinli():
    o = np.array([100, 100, 100, 100.0])
    h = np.array([101, 101, 111, 101.0])
    l_ = np.array([99, 99, 89, 99.0])
    c = np.array([100, 100, 100, 100.0])
    assert plan._simule(o, h, l_, c, 1, 100, 90, 110)[2] == "stop"      # aynı gün ikisi de: zarar
    h2 = np.array([101, 101, 111, 101.0])
    l2 = np.array([99, 99, 95, 99.0])
    j, f_, s = plan._simule(o, h2, l2, c, 1, 100, 90, 110)
    assert s == "hedef" and f_ == 110 and j == 2


def _p(**k):
    base = dict(fiyat=100.0, alim_alt=95.0, alim_ust=96.0, stop=92.0, hedef1=106.0, hedef2=112.0, risk_odul=2.5,
                durum_kod="yakin", kirilim=106.0, kirilim_stop=103.0, kirilim_hedef=112.0)
    base.update(k)
    return base


def test_net_karar_kurallari():
    assert anlatim.net_karar(_p(fiyat=95.5, durum_kod="bolgede"), True, "yükselen")["etiket"] == "AL"
    assert anlatim.net_karar(_p(), True, "yükselen")["etiket"] == "LİMİT EMİRLE AL"
    assert anlatim.net_karar(_p(risk_odul=1.2), True, "yükselen")["etiket"] == "BEKLE"
    assert anlatim.net_karar(_p(), None, "düşen")["etiket"] == "UZAK DUR"
    assert anlatim.net_karar(_p(), True, "düşen")["etiket"] == "LİMİT EMİRLE AL"
    assert anlatim.net_karar(None, None, "yatay")["etiket"] == "BEKLE"
    assert "92.00" in anlatim.net_karar(_p(), True, "yatay")["elinde"]


def test_adet_hesabi():
    a = anlatim.adet_hesabi(100000, 1, 100, 95)
    assert a["adet"] == 200 and abs(a["kayip"] - 1000) < 1e-9
    a = anlatim.adet_hesabi(1000, 5, 100, 99)      # sermaye sınırı
    assert a["sinirli"] and a["adet"] == 10
    assert anlatim.adet_hesabi(1000, 1, 100, 101) is None


def test_teknik_maddeler_ve_not():
    d = gostergeler(sabit_ohlcv(n=600))
    m = anlatim.teknik_maddeler(d, 0.05, "TRY")
    assert len(m) >= 8
    assert all(x["durum"] in (anlatim.OLUMLU, anlatim.OLUMSUZ, anlatim.NOTR) and x["yorum"] and x["ne"] for x in m)
    trend, ac = anlatim.trend_durumu(d)
    assert trend in ("yükselen", "düşen", "yatay")
    notlar = anlatim.analist_notu("X", _p(stop_yuzde=-0.04, hedef1_yuzde=0.1, destek_kaynak_ad=["tepe/dip"]),
                                  {"etiket": "AL"}, "karne", ac, m, None, [("ORTA", "Cari oran düşük")], "TRY")
    assert len(notlar) >= 5 and any("destek" in n_ for n_ in notlar)


def _k(n, ort):
    return {"n": n, "yil": 5, "hedef_orani": .5, "stop_orani": .5, "ortalama": ort, "ort_sure": 7, "taban": .01}


def test_karne_yorumu():
    s, iyi = anlatim.karne_yorumu(_k(150, .02), evren=0.0)
    assert iyi is True and "150 kez" in s
    _, iyi = anlatim.karne_yorumu(_k(150, .005), evren=0.0)
    assert iyi is False
    _, iyi = anlatim.karne_yorumu(_k(5, .02), evren=0.0)
    assert iyi is None


def test_karne_buzulme():
    """Küçük örnekli hisse karnesi evren ortalamasına doğru çekilir (n=50, k=100: 1/3 hisse, 2/3 evren)."""
    s, iyi = anlatim.karne_yorumu(_k(50, .02), evren=0.0)
    assert iyi is False and "dengelenmiş" in s          # 0,02/3 ≈ 0,0067 < taban 0,01
    _, iyi = anlatim.karne_yorumu(_k(50, .04), evren=0.0)
    assert iyi is True                                    # 0,04/3 ≈ 0,0133 > 0,01


def _mk(kisa="BEKLE", uzun="BEKLE"):
    return {"kisa": {"sinyal": kisa}, "uzun": {"sinyal": uzun}}


def test_tek_kaynak_motor_bekle_iken_al_yok():
    """Aşama 5.4: motor AL demiyorsa ve plan kuralı kanıtlı değilse üst etiket AL olamaz."""
    al = anlatim.net_karar(_p(fiyat=95.5, durum_kod="bolgede"), True, "yükselen")
    kanitsiz = {"plan": {"kanitli": False}}
    r = anlatim.motorla_uzlastir(al, _mk(), True, kanitsiz)
    assert r["etiket"] == "BEKLE" and r["kosullu"]
    assert anlatim.motorla_uzlastir(al, None, True, kanitsiz)["etiket"] == "BEKLE"
    # motor AL derse plan uygulanabilir
    assert anlatim.motorla_uzlastir(al, _mk(uzun="AL"), True, kanitsiz)["etiket"] == "AL"
    # plan kanıtlıysa ve hisse karnesi kötü değilse plan etiketi kalır; karne kötüyse kalmaz
    kanitli = {"plan": {"kanitli": True}}
    assert anlatim.motorla_uzlastir(al, _mk(), True, kanitli)["etiket"] == "AL"
    assert anlatim.motorla_uzlastir(al, _mk(), False, kanitli)["etiket"] == "BEKLE"
    # motor SAT: etiket SAT; asla yükseltmez
    assert anlatim.motorla_uzlastir(al, _mk(kisa="SAT"), True, kanitli)["etiket"] == "SAT"
    bekle = anlatim.net_karar(_p(risk_odul=1.2), True, "yükselen")
    assert anlatim.motorla_uzlastir(bekle, _mk(uzun="AL"), True, kanitli)["etiket"] == "BEKLE"


def test_defter_plan_kolonlari_ve_puan(tmp_path):
    f = tmp_path / "d.csv"
    eski_kolon = defter.KOLON[:15]
    pd.DataFrame([{k: "" for k in eski_kolon} | {"sembol": "Y", "veri_gunu": "2024-01-01", "kisa_sinyal": "BEKLE"}]).to_csv(
        f, index=False, encoding="utf-8-sig")
    idx = pd.bdate_range("2025-01-01", periods=30)
    hist = pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.0, "Volume": 1}, index=idx)
    hist.iloc[3, hist.columns.get_loc("Low")] = 95.5      # 4. gün alım emri dolar
    hist.iloc[6, hist.columns.get_loc("High")] = 106.5    # 7. gün hedef
    k = {"tarih": "2025-01-01", "kisa": {"sinyal": "BEKLE"}, "uzun": {"sinyal": "BEKLE"}}
    assert defter.deftere_yaz("X", k, 100.0, f, plan={"alim_ust": 96.0, "stop": 92.0, "hedef1": 106.0}, etiket="LİMİT EMİRLE AL") == 1
    df = defter.oku(f)
    assert list(df.columns) == defter.KOLON and len(df) == 2           # eski kayıt korundu
    z = defter.plan_puanla(hist, "X", f)
    assert z["n"] == 1 and z["hedef"] == 1 and z["ortalama"] > 0.09
    assert "1 işlem" in defter.plan_karne_satiri(z)


def test_haftalik_dip_teyitli_ve_girisin_altinda():
    # 30 hafta: 10. haftada belirgin bir dip, sonra yükseliş; son (yarım) haftada çok daha derin bir düşük
    gun = pd.bdate_range("2024-01-01", periods=150)
    low = np.full(150, 100.0)
    low[45:50] = 80.0                     # 10. hafta: dip
    low[-2:] = 50.0                       # bitmemiş son hafta (Salı): kullanılmamalı
    d = pd.DataFrame({"Open": low + 2, "High": low + 5, "Low": low, "Close": low + 3, "Volume": 1e6}, index=gun)
    d = d.iloc[:-1] if gun[-1].weekday() >= 4 else d
    hd = plan.haftalik_dip(d, giris=95.0, a=2.0)
    assert hd == 80.0
    assert plan.haftalik_dip(d, giris=79.0, a=2.0) is None      # girişin altında dip yok
