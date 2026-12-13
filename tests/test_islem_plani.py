"""İşlem planı motoru v2 (islem_plani.py, PLAN.md madde 29): TUPRS vakası, kurallar ve geleceği görmeme."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import islem_plani as P
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

VERI = Path(__file__).resolve().parent / "veri"


@pytest.fixture(scope="module")
def tuprs():
    from seviyeler import trend_cizgileri
    d = gostergeler(pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True))
    tc = trend_cizgileri(d)
    kh = P.plan_hesapla(d, tc, P.KISA, sembol="TUPRS.IS")
    uh = P.plan_hesapla(d, tc, P.UZUN, sembol="TUPRS.IS")
    k = P.kart(kh, d, True, "TUPRS.IS", hesap=100_000)
    u = P.kart(uh, d, True, "TUPRS.IS", hesap=100_000)
    return d, k, u, kh, uh


def _yakin(x, hedef, a):
    return x is not None and abs(x - hedef) <= a


# ---------------------------------------------------------------- TUPRS 11.12.2026 (kapanış 317,50, gün −%4,44)
def test_tuprs_veri(tuprs):
    d = tuprs[0]
    s = d.iloc[-1]
    assert (s["Open"], s["High"], s["Low"], s["Close"]) == (324.0, 325.5, 316.0, 317.5)
    assert P.sert_gun(d) == -1                                     # −%4,44: sert satış günü


def test_tuprs_kisa_vade(tuprs):
    d, k, _, kh, _ = tuprs
    a = k["atr"]
    assert k["yon"] == "aşağı"
    assert k["kirilim"] is not None                                # bant kapanışla aşağı kırıldı → alım yok
    assert k["durum"] not in ("simdi_al", "bekleme_emri", "kirilimda_al")
    assert "alım yeri" not in k["metin"]["ozet"].lower().replace("alım yeri yok", "")
    # tepki alımı (313–314,6 civarı): R/Ö < 2 ya da hedef yok → önerilmez
    t = k["tepki"]
    assert t and _yakin(t["bant"][0], 313.25, a) and (t["rr"] is None or t["rr"] < P.RR_MIN)
    # VİOP açığa satış: 318–320'ye tepki ve dönüş → stop ~323,5, hedef 313,5 → 304, R/Ö ≈ 3
    assert k["durum"] == "aciga_satis" and k["ad"] == "AÇIĞA SATIŞ FIRSATI"
    p = k["plan"]
    assert _yakin(p["bant"][0], 318, a) and _yakin(p["bant"][1], 320, a)
    assert _yakin(p["stop"], 323.5, a) and p["stop"] > p["bant"][1]
    assert _yakin(p["tp1"], 304, a) or _yakin(p["tp1"], 313.5, a)
    assert p["rr"] >= P.RR_MIN and abs(p["rr"] - 3) <= 1
    # ilk direnç 318–320 (kırılan bant tabanı)
    assert kh["direncler"][0]["alt"] - 318 <= a
    assert k["elinde"][0] == "Azalt" and k["lot"] > 0
    assert any("Brent" in u for u in k["uyarilar"])


def test_tuprs_uzun_vade(tuprs):
    d, _, u, _, uh = tuprs
    a = u["atr"]
    assert u["yon"] == "yukarı ama bozuluyor"                     # SMA20 < SMA50 < SMA100, fiyat SMA200 üstünde
    assert d["SMA20"].iloc[-1] < d["SMA50"].iloc[-1] < d["SMA100"].iloc[-1] and d["Close"].iloc[-1] > d["SMA200"].iloc[-1]
    assert u["durum"] == "bekleme_emri" and u["ad"] == "ŞU OLURSA AL"
    p = u["plan"]
    assert _yakin(p["bant"][0], 301.5, a) and _yakin(p["bant"][1], 304, a)       # SMA200 + 300
    assert _yakin(p["stop"], 293, a)
    assert p["rr"] >= P.RR_MIN and abs(p["rr"] - 2.6) <= 0.6
    # TP1: kullanıcının beklediği 333 yalnız 20 günlük ortalama (tek kaynak, güçlü değil); kurala göre ilk güçlü direnç
    # 350 (50 günlük ort. + 350 + tepe). TP1 20 ile 50 günlük ortalama arasında, TP2 ~350 (±1 ATR)
    assert d["SMA20"].iloc[-1] - a <= p["tp1"] <= d["SMA50"].iloc[-1]
    assert _yakin(p["tp2"], 350, a)
    # seviye sırası: fiyat > 313–314,6 zayıf ara durak > alım bandı; ilk direnç 318–320 civarı (±1 ATR)
    assert u["ara_duraklar"] and _yakin(u["ara_durak_bolge"][0]["alt"], 313.0, a) and not u["ara_durak_bolge"][0]["guclu"]
    assert p["bant"][1] < u["ara_durak_bolge"][0]["alt"] < d["Close"].iloc[-1]
    assert uh["direncler"][0]["alt"] - 320 <= a and uh["direncler"][0]["alt"] > d["Close"].iloc[-1]
    assert 0 < u["olasilik"] <= 1 and u["lot"] > 0


def test_tuprs_anlatim(tuprs):
    d, k, u, kh, uh = tuprs
    an = P.analist_anlatimi(d, k, u, kh, uh, baglam="Bağlam: deneme.")
    assert "kırmızı" in an["giris"] and "RSI" in an["giris"] and "kırıldı" in an["giris"]
    for v in ("kisa", "uzun"):
        S = an[v]["senaryolar"]
        assert 3 <= len(S) <= 4
        assert "(öncelikli)" in S[0][0] and S[1][0].startswith("Fırsat") and S[-1][0] == "En kötü durum"
        assert all("Eğer" in s or "yok" in s for _, s in S)
        assert "Ben" in an[v]["ozet"] and "Elinde olanlar için" in an[v]["ozet"]
    assert "tahmin değil" in an["not"] and "Yatırım tavsiyesi değildir" in an["not"]
    assert "323,25" in an["kisa"]["senaryolar"][1][1]                # açığa satış bandı aynı sayılarla


# ---------------------------------------------------------------- genel kurallar
def test_kart_hic_bos_degil_ve_kurallar():
    x = gostergeler(sabit_ohlcv())
    for t in range(260, len(x), 20):
        d = x.iloc[:t + 1]
        for prm in (P.KISA, P.UZUN):
            s = P.plan_hesapla(d, None, prm, sembol="TUPRS.IS")
            k = P.kart(s, d, True, "TUPRS.IS", olasilik=False)
            assert k["durum"] in P.DURUM_AD and k["metin"]["ozet"] and k["fikir"] and k["elinde"][1]
            p = s["plan"]
            if p is None:
                assert k["durum"] == "uzak_dur" and k["neden"]
                continue
            a = s["atr"]
            yon = -1 if k["durum"] == "aciga_satis" else 1
            risk = (p["giris"] - p["stop"]) * yon
            assert prm["stop_min"] * a - 1e-6 <= risk <= prm["stop_max"] * a + 1e-6
            assert p["rr"] >= P.RR_MIN
            assert abs(p["rr"] - (p["tp1"] - p["giris"]) * yon / risk) < 0.01
            if k["durum"] in ("simdi_al", "bekleme_emri", "kirilimda_al"):
                assert not s["kirilim"]                              # kırılımda alım yok
            if prm["ad"] == "kisa":
                assert prm["tp_min"] * a - 1e-6 <= (p["tp1"] - p["giris"]) * yon <= prm["tp_max"] * a + 1e-6


def test_guclu_tanimi():
    a = 1.0
    ad = [(100.0, "x", "pivot", "dip", 1), (100.1, "y", "pivot", "dip", 2), (100.2, "z", "pivot", "tepe", 3),
          (110.0, "SMA50", "SMA50", None, None), (110.1, "350", "yuvarlak", None, None),
          (120.0, "a", "pivot", "dip", 4), (120.05, "a", "pivot", "dip", 4), (130.0, "SMA20", "SMA20", None, None)]
    b = P.bolgeler(ad, a)
    g = {round(m["alt"]): m["guclu"] for m in b}
    assert g == {100: True, 110: True, 120: False, 130: False}       # 3 temas / 2 kaynak güçlü; aynı dip iki kez sayılmaz


def test_sert_gun_ve_durulma():
    i = pd.bdate_range("2024-01-01", periods=40)
    c = np.full(40, 100.0)
    x = pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c, "Volume": 1000.0}, index=i)
    x = gostergeler(x)
    x.iloc[-3, x.columns.get_loc("Close")] = 95.0                    # −%5: sert satış
    x.iloc[-3, x.columns.get_loc("Low")] = 94.0
    assert P.sert_gun(x, -3) == -1
    # sonraki iki gün yeni dip yapıyor ve aralık geniş → durulmadı
    for k, lo in ((-2, 92.0), (-1, 90.0)):
        x.iloc[k, x.columns.get_loc("Low")] = lo
        x.iloc[k, x.columns.get_loc("High")] = 101.0
        x.iloc[k, x.columns.get_loc("Close")] = 95.0
    s = P.sert_durum(x)
    assert s["yon"] == -1 and s["gun_once"] == 2 and not s["duruldu"]
    x.iloc[-1, x.columns.get_loc("Low")] = 93.0                       # yeni dip yok → durulma
    assert P.sert_durum(x)["duruldu"]


def test_kirilim():
    i = pd.bdate_range("2024-01-01", periods=10)
    d = pd.DataFrame({"Close": [105, 104, 103, 101, 99.0]}, index=i[:5])
    assert P.kirilim(d, {1: (100.0, 102.0)}) == (100.0, 102.0, 0)
    d2 = pd.DataFrame({"Close": [105, 104, 101, 99, 103.0]}, index=i[:5])      # geri alındı
    assert P.kirilim(d2, {2: (100.0, 102.0)}) is None


def test_lot_ve_rr():
    assert P.lot(100.0, 95.0, 100_000, 0.01) == 200 and P.lot(100.0, 104.0, 100_000, 0.005) == 125
    assert P._rr(100, 95, 112) == 2.4 and P._rr(100, 104, 92, -1) == 2.0


def test_gelecegi_gormuyor():
    ham = sabit_ohlcv()
    tam = gostergeler(ham)
    for t in (300, 420):
        for prm in (P.KISA, P.UZUN):
            a = P.plan_hesapla(tam.iloc[:t + 1], None, prm, onceki={})
            b = P.plan_hesapla(gostergeler(ham.iloc[:t + 1]), None, prm, onceki={})
            assert a["durum"] == b["durum"] and a["yon"] == b["yon"]
            assert (a["plan"] is None) == (b["plan"] is None)
            if a["plan"]:
                assert all(np.isclose(a["plan"][k], b["plan"][k]) for k in ("giris", "stop", "tp1"))


def test_grafik_cizgileri(tuprs):
    _, k, u, _, _ = tuprs
    ck = P.grafik_cizgileri(k)
    assert [e for _, e, _ in ck][:4] == ["SATIŞ BANDI", "", "ZARAR KES", "TP1"]
    cu = P.grafik_cizgileri(u)
    assert {e for _, e, _ in cu} >= {"ALIM BANDI", "ZARAR KES", "TP1", "TP2"}


# ---------------------------------------------------------------- ölçüm betiği (olcum/islem_plani_testi.py)
def test_olcum_planlari_gelecegi_gormuyor():
    from olcum.islem_plani_testi import gunluk_planlar
    x = gostergeler(sabit_ohlcv())
    tam, kes = gunluk_planlar(x.iloc[:300]), gunluk_planlar(x.iloc[:285])
    for v in ("kisa", "uzun"):
        pd.testing.assert_frame_equal(tam[v].iloc[:len(kes[v])], kes[v])


def test_olcum_tetik_gunleri():
    from olcum.islem_plani_testi import tetik_gunleri
    i = pd.date_range("2024-01-01", periods=30, freq="B")
    x = pd.DataFrame({"Low": 100.0, "High": 102.0, "Close": 101.0, "Volume": 1000.0}, index=i)
    x.iloc[5, x.columns.get_loc("Low")] = 95.0                       # bekleme bandına iniş
    x.iloc[25, x.columns.get_loc("Close")] = 110.0                   # hacimli kırılım
    x.iloc[25, x.columns.get_loc("Volume")] = 2000.0
    x.iloc[12, x.columns.get_loc("High")] = 106.0                    # açığa satış bandına tepki
    kart = pd.DataFrame({"durum": ["bekleme_emri", "kirilimda_al", "bekleme_emri", "aciga_satis"],
                         "giris": [96.0, 105.0, 50.0, 105.0], "b_alt": [94.0, np.nan, 40.0, 105.0],
                         "b_ust": [96.0, np.nan, 50.0, 107.0]}, index=[i[2], i[20], i[2], i[9]])
    sg = np.zeros(30, int)
    assert list(tetik_gunleri(x, kart, sg, 5)) == [5, 25, -1, 12]
    sg[5] = -1                                                        # tetik günü sert satış günü → sayılmaz
    assert list(tetik_gunleri(x, kart, sg, 5))[0] == -1


def test_olcum_uzun_cikis_haftalik_kapanis():
    from olcum.islem_plani_testi import simule_uzun
    i = pd.bdate_range("2024-01-01", periods=30)                      # 01.01.2024 pazartesi
    x = pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.0}, index=i)
    x.iloc[3, x.columns.get_loc("Close")] = 94.0                      # perşembe stop altında kapanış: çıkış yok
    x.iloc[3, x.columns.get_loc("Low")] = 93.0
    x.iloc[4, x.columns.get_loc("Close")] = 94.5                      # cuma (hafta sonu) stop altında → çıkış
    r = simule_uzun(x, [0], [95.0], [120.0], 20, maliyet=0.0)
    assert r["sonuc"].iloc[0] == "stop" and r["gun"].iloc[0] == 4 and np.isclose(r["getiri"].iloc[0], -0.055)
    x.iloc[7, x.columns.get_loc("High")] = 121.0                      # hedef önce gelirse hedef
    r = simule_uzun(x, [5], [95.0], [120.0], 20, maliyet=0.0)
    assert r["sonuc"].iloc[0] == "hedef" and np.isclose(r["getiri"].iloc[0], 0.20)


# ---------------------------------------------------------------- canlı defter (islem_defteri.py)
def test_canli_defter_yaz_ve_puanla(tmp_path):
    import islem_defteri as ID
    ham = sabit_ohlcv(n=420)
    x = gostergeler(ham)
    f = tmp_path / "d.csv"
    n = 0
    for t in range(300, 400, 3):
        n += ID.yaz(ID.kayit("TUPRS.IS", x.iloc[:t + 1]), f, bas=pd.Timestamp("2000-01-01"))
    assert n > 0 and ID.yaz(ID.kayit("TUPRS.IS", x.iloc[:301]), f, bas=pd.Timestamp("2000-01-01")) == 0   # tekrar yazılmaz
    df = pd.read_csv(f, encoding="utf-8-sig")
    assert set(df["vade"]) == {"kisa", "uzun"} and len(df) == n
    endeks = pd.Series(np.linspace(100, 110, len(ham)), index=ham.index)
    k = ID.puanla({"TUPRS.IS": ham}, {"TUPRS.IS": endeks}, f)
    assert k["kayit"] == n
    for v in ("kisa", "uzun"):
        z = k[v]
        assert z["n"] + z["bekleyen"] + z["tetiksiz"] == int((df[df.vade == v].durum.isin(ID.OLCULEN)).sum())
        assert z["gecti"] is None or z["n"] >= ID.MIN_N
    assert "İşlem planı v2 defteri" in ID.karne_cumlesi(k)
    # kayıt yalnızca o güne kadarki veriyle: kesilmiş veriyle aynı satırlar
    assert ID.kayit("X", x.iloc[:351]) == ID.kayit("X", gostergeler(ham.iloc[:351]))
