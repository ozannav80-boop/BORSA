"""Ana ekran özeti (ozet.py): trend, bölgeler, notlar ve çıkarım."""
import numpy as np
import pandas as pd

import ozet as O


def _seri(egim, n=60):
    c = 100 * np.exp(np.cumsum(np.full(n, egim)))
    d = pd.DataFrame({"Close": c}, index=pd.bdate_range("2026-01-01", periods=n))
    d["SMA20"] = d["Close"].rolling(20).mean()
    return d


def test_kisa_trend_yonleri():
    assert O.kisa_trend(_seri(0.01)) == "yukarı"
    assert O.kisa_trend(_seri(-0.01)) == "aşağı"
    assert O.kisa_trend(_seri(0.01).iloc[:10]) == "belirsiz"


def test_kisa_trend_gelecegi_gormuyor():
    d = _seri(0.01, 80)
    assert O.kisa_trend(d.iloc[:50]) == O.kisa_trend(_seri(0.01, 50))


def _plan(**k):
    p = dict(fiyat=317.5, alim_alt=276.25, alim_ust=279.5, stop=264.0, hedef1=324.5, hedef2=358.75, kirilim=324.75, risk_odul=2.0)
    p.update(k)
    return p


def test_bolgeler():
    b = O.bolgeler(_plan())
    assert b["alim"] == (276.25, 279.5) and b["satis"] == (324.5, 358.75) and b["stop"] == 264.0
    assert abs(b["uzaklik"] - (317.5 / 279.5 - 1)) < 1e-12
    assert O.bolgeler(None)["alim"] is None


PETROL = {"ticker": "BZ=F", "ad": "Brent petrol", "beklenen": 1, "beta": 0.39, "anlamli": True,
          "neden": "petrol artınca stok değeri ve ürün fiyatları artar", "d5": -0.075, "d20": -0.115}


def test_petrol_dususu_olumsuz_not():
    n = O.etken_notlari("TUPRS", {"satirlar": [PETROL]})
    assert len(n) == 1 and n[0]["renk"] == "neg"
    assert "Brent petrol son 1 ayda %11,5 düştü" in n[0]["metin"] and "olumsuz" in n[0]["metin"]


def test_etken_notu_sadece_anlamli_ve_belirgin():
    assert O.etken_notlari("X", {"satirlar": [{**PETROL, "anlamli": False}]}) == []
    assert O.etken_notlari("X", {"satirlar": [{**PETROL, "d20": 0.01, "d5": 0.005}]}) == []
    endeks = {**PETROL, "ticker": "XU100.IS", "ad": "BIST 100"}
    assert O.etken_notlari("X", {"satirlar": [endeks]}) == []      # genel piyasa not sayılmaz
    ters = O.etken_notlari("X", {"satirlar": [{**PETROL, "beta": -0.4, "beklenen": -1}]})
    assert ters[0]["renk"] == "poz"                                  # ters ilişkide düşüş olumlu


def test_notlar_sirasi_ve_siniri():
    sira = {"sira": 4, "liste_n": 31, "ilk_n": 5, "renk": "poz"}
    uy = [{"metin": "Bugün: tuzak", "anahtar": "tuzak_yukari"}]
    n = O.notlar("TUPRS", {"satirlar": [PETROL]}, {"ton": -2}, uy, sira, ["borç yüksek"])
    assert n[0]["metin"].startswith("Bugün: tuzak") and "Brent" in n[1]["metin"]
    assert len(n) == 5 and "4." in n[-1]["metin"]


def test_cikarim_bekle_ve_kosullu():
    b = O.bolgeler(_plan())
    c = O.cikarim({"etiket": "BEKLE", "renk": "ai", "kosullu": True}, "aşağı", "yukarı", b, [])
    assert c["baslik"] == "Bekle"
    assert "kısa vadede aşağı" in c["metin"] and "%13,6 üstünde" in c["metin"] and "kanıtlı bir alım sinyali yok" in c["metin"]


def test_cikarim_ayni_yon_ve_bolgede():
    b = O.bolgeler(_plan(fiyat=278.0))
    c = O.cikarim({"etiket": "AL", "renk": "poz"}, "yukarı", "yukarı", b, [{"renk": "poz", "metin": "x"}])
    assert c["baslik"] == "Alım bölgesinde" and "Kısa ve uzun vadede yön yukarı" in c["metin"]
    assert "Fiyat alım bölgesinde" in c["metin"] and "destekliyor" in c["metin"]


def test_cikarim_sat():
    c = O.cikarim({"etiket": "SAT", "renk": "neg"}, "aşağı", "aşağı", O.bolgeler(None), [])
    assert c["baslik"] == "Satış sinyali" and "satış yönünde" in c["metin"]


def test_yuzde_bicimi():
    assert O._y(0.075) == "%7,5" and O._y(-0.115) == "%−11,5"
    assert O._f(317.5) == "317,50" and O._f(12345.0) == "12.345"
