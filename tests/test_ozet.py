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
    assert c["baslik"] == "İşlem yok, bekle" and c["karar"] == O.KARAR_YOK
    assert "kısa vadede aşağı" in c["metin"] and "%13,6 üstünde" in c["metin"] and "kanıtlı bir alım sinyali yok" in c["metin"]


def test_cikarim_ayni_yon_ve_bolgede():
    b = O.bolgeler(_plan(fiyat=278.0))
    c = O.cikarim({"etiket": "AL", "renk": "poz"}, "yukarı", "yukarı", b, [{"renk": "poz", "metin": "x"}])
    assert c["baslik"] == "Alım yapılabilir" and "Kısa ve uzun vadede yön yukarı" in c["metin"]
    assert "Fiyat alım bölgesinde" in c["metin"] and "destekliyor" in c["metin"]


def test_cikarim_sat():
    c = O.cikarim({"etiket": "SAT", "renk": "neg"}, "aşağı", "aşağı", O.bolgeler(None), [])
    assert c["baslik"] == "Satış sinyali" and "satış yönünde" in c["metin"]


def test_yuzde_bicimi():
    assert O._y(0.075) == "%7,5" and O._y(-0.115) == "%−11,5"
    assert O._f(317.5) == "317,50" and O._f(12345.0) == "12.345"


def test_trader_karari_celiskide_islem_yok():
    b = O.bolgeler(_plan())
    k, neden = O.trader_karari({"etiket": "BEKLE", "kosullu": True}, "aşağı", "yukarı", b)
    assert k == O.KARAR_YOK and "çelişiyor" in neden
    assert O.trader_karari({"etiket": "BEKLE"}, "yukarı", "yukarı", O.bolgeler(_plan(risk_odul=1.2)))[0] == O.KARAR_YOK
    assert O.trader_karari({"etiket": "SAT"}, "yukarı", "yukarı", b)[0] == O.KARAR_YOK
    assert O.trader_karari({"etiket": "BEKLE"}, "yukarı", "yukarı", O.bolgeler(None))[0] == O.KARAR_YOK


def test_trader_karari_onay_ve_islem_var():
    b = O.bolgeler(_plan())
    assert O.trader_karari({"etiket": "BEKLE", "kosullu": True}, "yukarı", "yukarı", b)[0] == O.KARAR_ONAY
    assert O.trader_karari({"etiket": "AL", "kosullu": False}, "yukarı", "yukarı", O.bolgeler(_plan(fiyat=278)))[0] == O.KARAR_VAR
    assert O.trader_karari({"etiket": "AL", "kosullu": True}, "yukarı", "yukarı", b)[0] == O.KARAR_ONAY


def test_trader_raporu_sayilari_plandan_alir():
    r = O.trader_raporu({"etiket": "BEKLE", "kosullu": True}, "aşağı", "yukarı", O.bolgeler(_plan()),
                        ta={"olumlu": ["ortalamalar"], "olumsuz": ["yapı"]}, et={"ozet": "Petrol baskısı."})
    assert r["karar"] == O.KARAR_YOK
    plan = dict(r["plan"])
    assert "276,25–279,50" in plan["Giriş ve onay"] and "264,00" in plan["Zarar kes"]
    assert "324,50" in plan["Hedefler"] and "358,75" in plan["Hedefler"] and "1:2,0" in plan["Risk / ödül"]
    assert any("birbirini götürdüğü" in g for g in r["gurultu"])
    assert "[EKSIK VERİ] rejim" in dict(r["gorunum"])["Rejim ve ana yapı"]
    assert "Petrol baskısı." in dict(r["gorunum"])["Dış etken"]
    assert "kovalamak" in r["tuzak"] and "Çelişki" in r["kural"]


def test_trader_raporu_plan_yoksa_eksik_veri():
    r = O.trader_raporu({"etiket": "BEKLE"}, "yatay", "yatay", O.bolgeler(None))
    assert r["karar"] == O.KARAR_YOK and "[EKSIK VERİ]" in r["plan"][0][1]


def test_trader_raporu_etken_notu_ozetle_ayni():
    r = O.trader_raporu({"etiket": "BEKLE"}, "aşağı", "yukarı", O.bolgeler(_plan()), et={"satirlar": [PETROL], "ozet": "yok"},
                        kod="TUPRS")
    assert "Brent petrol son 1 ayda %11,5 düştü" in dict(r["gorunum"])["Dış etken"]


def _ohlc(kapanis):
    c = np.asarray(kapanis, float)
    d = pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c}, index=pd.bdate_range("2026-01-01", periods=len(c)))
    d["ATR"] = 2.0
    for k in (20, 50, 200):
        d[f"SMA{k}"] = d["Close"].rolling(k, min_periods=1).mean()
    return d


def test_yakin_plan_en_yakin_dibi_secer():
    # 100'e kadar düş, 120'ye çık, 110'da dip yap, 118'e çık, şimdi 112: en yakın destek 110 dibi (eski 100 dibi değil)
    yol = list(np.linspace(130, 100, 20)) + list(np.linspace(100, 120, 20)) + list(np.linspace(120, 110, 10)) \
        + list(np.linspace(110, 118, 10)) + list(np.linspace(118, 112, 6))
    p = O.yakin_plan(_ohlc(yol), bist=False)
    assert 108 <= p["alim_alt"] <= 110 and p["alim_ust"] <= 112
    assert p["stop"] < p["alim_alt"] and p["hedef1"] > 113
    assert p["risk_odul"] is not None and p["risk_odul"] > 0


def test_yakin_plan_gelecegi_gormuyor():
    yol = list(np.linspace(130, 100, 30)) + list(np.linspace(100, 125, 30)) + list(np.linspace(125, 105, 30))
    d = _ohlc(yol)
    assert O.yakin_plan(d.iloc[:70], bist=False) == O.yakin_plan(_ohlc(yol[:70]), bist=False)


def _ohlc_tam(kapanis):
    d = _ohlc(kapanis)
    d["SMA100"] = d["Close"].rolling(100, min_periods=1).mean()
    std = d["Close"].rolling(20, min_periods=2).std()
    d["BBu"], d["BBl"] = d["SMA20"] + 2 * std, d["SMA20"] - 2 * std
    d["RSI"] = 55.0
    d["MACDh"] = np.linspace(-1, 1, len(d))
    return d


def test_grafik_okuma_alim_altta_satis_ustte():
    yol = list(np.linspace(130, 100, 20)) + list(np.linspace(100, 120, 20)) + list(np.linspace(120, 110, 10)) \
        + list(np.linspace(110, 118, 10)) + list(np.linspace(118, 112, 6))
    o = O.grafik_okuma(_ohlc_tam(yol), bist=False)
    p, c = o["plan"], yol[-1]
    assert p["alim_alt"] <= c and p["stop"] < p["alim_alt"]
    assert p["hedef1"] > c
    assert [e for e, _ in o["senaryolar"]] == ["Yukarı", "Kırılım", "Aşağı"]
    assert o["mom_yon"] == "alıcı"


def test_grafik_okuma_trend_cizgisi_direnc():
    yol = list(np.linspace(100, 110, 60))
    o = O.grafik_okuma(_ohlc_tam(yol), trend=[{"bugun": 113.0, "yon": -1, "kirildi": False}], bist=False)
    assert any("trend" in k for m in [o["satis"], o["satis2"]] if m for k in m["kaynak"])


def test_grafik_okuma_gelecegi_gormuyor():
    yol = list(np.linspace(130, 100, 30)) + list(np.linspace(100, 125, 30)) + list(np.linspace(125, 105, 30))
    a = O.grafik_okuma(_ohlc_tam(yol).iloc[:70], bist=False)["plan"]
    b = O.grafik_okuma(_ohlc_tam(yol[:70]), bist=False)["plan"]
    assert {k: a[k] for k in ("alim_alt", "alim_ust", "stop", "hedef1")} == {k: b[k] for k in ("alim_alt", "alim_ust", "stop", "hedef1")}


def test_cikarim_grafik_okumasiyla_celismez():
    b = O.bolgeler({"fiyat": 100, "atr": 2, "alim_alt": 98, "alim_ust": 99.5, "stop": 96, "hedef1": 101, "hedef2": None,
                    "kirilim": 101, "risk_odul": 0.3, "destek_kaynak": [], "direnc_kaynak": [], "engel": 101})
    c = O.cikarim({"etiket": "BEKLE", "renk": "ai"}, "aşağı", "yukarı", b, [], "satis_yakin")
    assert "satış yerine yakın" in c["metin"] and "alım bölgesine" not in c["metin"]


def test_momentum_kisa_gosterge_adi_yok():
    t = O.momentum_kisa("kararsız", "Kararsız: RSI 48, MACD çubukları büyüyor")
    assert "RSI" not in t and "MACD" not in t
    assert "şişkin" in O.momentum_kisa("alıcı", "... RSI 70 üstü: ...")


def test_grafik_cizgi_ele():
    import yatirim_paneli as YP
    c = [{"p": 100, "t": "ALIM"}, {"p": 99, "t": ""}, {"p": 110, "t": "SATIŞ"}, {"p": 110.3, "t": "PİVOT"}, {"p": 115, "t": "POC"}]
    k = YP.cizgi_ele(c, atr=2)
    assert [x["t"] for x in k] == ["ALIM", "", "SATIŞ", "POC"]
