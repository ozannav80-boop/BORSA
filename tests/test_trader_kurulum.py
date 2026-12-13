"""TRADER sekmesi (trader_kurulum.py, PLAN.md 30): her kurulum için tetiklenmeli / tetiklenmemeli sentetik vakalar,
geleceği görme testi, işlem yönetimi, lot hesabı, analist çağrısı takibi ve TUPRS vakası (11.12.2026)."""
from pathlib import Path

import numpy as np
import pandas as pd

import trader_kurulum as T
from yardimci import sabit_ohlcv

VERI = Path(__file__).resolve().parent / "veri"


def _df(kapanis, acilis=None, pay=0.3, hacim=None, bas="2020-01-02"):
    c = np.asarray(kapanis, float)
    o = np.r_[c[0], c[:-1]] if acilis is None else np.asarray(acilis, float)
    h, l = np.maximum(o, c) + pay, np.minimum(o, c) - pay
    v = np.full(len(c), 1e6) if hacim is None else np.asarray(hacim, float)
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": v},
                        index=pd.bdate_range(bas, periods=len(c), name="Date"))


def _hr(destek=(), direnc=(), a=1.0, c=100.0):
    z = lambda alt, ust: {"alt": alt, "ust": ust, "guclu": True, "kaynak": ["test"], "tur": {"pivot"}}
    return {"destekler": [z(*m) for m in destek], "direncler": [z(*m) for m in direnc], "atr": a, "fiyat": c}


# ------------------------------------------------------------------ K1
def _k1(hacim_kat=2.5, trend=True):
    yuk = 100 + 0.5 * np.arange(300) if trend else 100 + 0.05 * np.arange(300)
    c = list(yuk)
    o = list(np.r_[yuk[0], yuk[:-1]])
    for _ in range(5):                       # 5 kırmızı mumla geri çekilme
        o.append(c[-1]); c.append(c[-1] - 2.0)
    o.append(c[-1] - 0.1); c.append(c[-1] + 1.6 + 0.8)   # yeşil, önceki günün yükseğinin üstünde
    v = np.full(len(c), 1e6); v[-1] = hacim_kat * 1e6
    return _df(c, o, hacim=v)


def test_k1_tetiklenir():
    d = T.hazirla(_k1())
    t = len(d) - 1
    l = float(d["Low"].iloc[t])
    assert bool(d["K1_ON"].iloc[t])
    k = T.kurulumlar_t(d, t, _hr(destek=[(l - 0.2, l + 0.1)], a=float(d["ATR"].iloc[t])))
    assert [z["kod"] for z in k] == ["K1"]
    z = k[0]
    a = float(d["ATR"].iloc[t])
    assert abs(z["stop"] - (l - 0.2 - 0.5 * a)) < 1e-9
    assert abs(z["tp1"] - float(d["High"].iloc[-20:].max())) < 1e-9
    assert z["rr"] >= 2


def test_k1_hacimsiz_ya_da_trendsiz_tetiklenmez():
    for df in (_k1(hacim_kat=1.0), _k1(trend=False)):
        d = T.hazirla(df)
        t = len(d) - 1
        l = float(d["Low"].iloc[t])
        assert T.kurulumlar_t(d, t, _hr(destek=[(l - 0.2, l + 0.1)])) == []


def test_k1_destek_uzaksa_tetiklenmez():
    d = T.hazirla(_k1())
    t = len(d) - 1
    l, a = float(d["Low"].iloc[t]), float(d["ATR"].iloc[t])
    assert T.kurulumlar_t(d, t, _hr(destek=[(l - 3 * a, l - 2 * a)])) == []


def test_k1_risk_odul_yetersizse_gosterilmez():
    d = T.hazirla(_k1())
    t = len(d) - 1
    l, a = float(d["Low"].iloc[t]), float(d["ATR"].iloc[t])
    assert T.kurulumlar_t(d, t, _hr(destek=[(l - 0.2, l + 0.1)]))[0]["rr"] >= 2
    # aynı mum, destek bölgesi daha aşağıdan başlıyor: zarar kes uzaklaşıyor, R/Ö < 2 → gösterilmez
    assert T.kurulumlar_t(d, t, _hr(destek=[(l - 0.45 * a, l + 0.1)])) == []


# ------------------------------------------------------------------ K2
def _k2(hacim_kat=2.5, daralma=True):
    c = list(100 + 0.5 * np.arange(280))
    son = c[-1]
    genlik = (3, 2, 1) if daralma else (1, 2, 3)
    vol = []
    for g, hv in zip(genlik, (1.5e6, 1.0e6, 0.6e6)):
        for i in range(5):
            c.append(son + (g if i % 2 == 0 else -g)); vol.append(hv)
    v = np.r_[np.full(280, 1e6), vol, [hacim_kat * 1e6]]
    c.append(son + 4.5)
    return _df(c, hacim=v)


def test_k2_tetiklenir_ve_hedef_2R():
    d = T.hazirla(_k2())
    t = len(d) - 1
    assert bool(d["K2_BANT"].iloc[t]) and bool(d["K2_ON"].iloc[t])
    k = T.kurulumlar_t(d, t, _hr())
    assert [z["kod"] for z in k] == ["K2"]
    z = k[0]
    assert abs((z["tp1"] - z["giris"]) - 2 * (z["giris"] - z["stop"])) < 1e-9
    assert z["giris"] - z["stop"] <= 2 * z["atr"] + 1e-9


def test_k2_genisleyen_bant_ya_da_hacimsiz_kirilim_tetiklenmez():
    for df in (_k2(daralma=False), _k2(hacim_kat=1.3)):
        d = T.hazirla(df)
        t = len(d) - 1
        assert T.kurulumlar_t(d, t, _hr()) == []


# ------------------------------------------------------------------ K3
def _k3(geri=True):
    c = list(100 + 0.5 * np.arange(250))
    taban = c[-1]
    c += [taban + (1 if i % 2 == 0 else -1) for i in range(70)]       # 70 gün yatay: direnç ≈ taban + 1,3
    c += [taban + 3, taban + 5, taban + 7, taban + 9, taban + 6]       # kırılım ve yükseliş, sonra geri çekilme
    o = list(np.r_[c[0], c[:-1]])
    if geri:
        o.append(taban + 1.4); c.append(taban + 2.2)                   # direncin hemen üstünde yeşil mum
    else:
        o.append(taban + 6.2); c.append(taban + 7.0)                   # direnci test etmeden yeşil mum
    return _df(c, o)


def test_k3_tetiklenir():
    d = T.hazirla(_k3())
    t = len(d) - 1
    k = T.kurulumlar_t(d, t, _hr())
    assert [z["kod"] for z in k] == ["K3"]
    z = k[0]
    D = z["seviye"][0]
    assert abs(z["stop"] - (D - 0.7 * z["atr"])) < 1e-9
    assert z["tp1"] > z["giris"]


def test_k3_seviyeye_gelmezse_tetiklenmez():
    d = T.hazirla(_k3(geri=False))
    assert T.kurulumlar_t(d, len(d) - 1, _hr()) == []


# ------------------------------------------------------------------ K4
def _k4(hacim_kat=2.5, ertesi=False):
    c = [100 + 1.5 * np.sin(i / 3) for i in range(320)]
    o = list(np.r_[c[0], c[:-1]])
    v = np.full(320, 1e6)
    S = min(np.minimum(o, c)[-60:]) - 0.3
    if ertesi:
        o.append(c[-1]); c.append(S - 0.2); v = np.r_[v, 1e6]           # dibin altında kapanış
        o.append(S - 0.1); c.append(S + 1.2); v = np.r_[v, hacim_kat * 1e6]
        return _df(c, o, hacim=v), S
    df = _df(c + [S + 1.0], o + [S + 0.3], hacim=np.r_[v, hacim_kat * 1e6])
    df.iloc[-1, df.columns.get_loc("Low")] = S - 0.8                   # gün içinde dibin altına sarkma
    return df, S


def test_k4_ayni_gun_ve_ertesi_gun_tetiklenir():
    for ertesi in (False, True):
        df, S = _k4(ertesi=ertesi)
        d = T.hazirla(df)
        t = len(d) - 1
        assert bool(d["K4_ON"].iloc[t]), ertesi
        k = T.kurulumlar_t(d, t, _hr(direnc=[(float(d["Close"].iloc[t]) + 6, float(d["Close"].iloc[t]) + 6.5)]))
        assert [z["kod"] for z in k] == ["K4"]
        igne = float(d["K4_IGNE"].iloc[t])
        assert abs(k[0]["stop"] - (igne - 0.3 * k[0]["atr"])) < 1e-9


def test_k4_hacimsiz_ya_da_direncsiz_tetiklenmez():
    df, _ = _k4(hacim_kat=1.0)
    d = T.hazirla(df)
    assert T.kurulumlar_t(d, len(d) - 1, _hr(direnc=[(110, 111)])) == []
    df, _ = _k4()
    d = T.hazirla(df)
    assert T.kurulumlar_t(d, len(d) - 1, _hr()) == []          # güçlü direnç yok → TP1 yok


# ------------------------------------------------------------------ geleceği görme
def test_seriler_gelecegi_gormuyor():
    x = sabit_ohlcv(700)
    tam, kes = T.hazirla(x), T.hazirla(x.iloc[:500])
    for k in ("TREND", "V_OK", "K1_ON", "K2_ON", "K2_BANT", "K3_ILK", "K3_D", "K4_ON", "K4_S", "SMA10", "VORT"):
        a, b = tam[k].iloc[:500].to_numpy(), kes[k].to_numpy()
        assert ((a == b) | (pd.isna(a) & pd.isna(b))).all(), k


def test_kurulumlar_gelecegi_gormuyor():
    x = sabit_ohlcv(700, seed=3)
    tam, kes = T.hazirla(x), T.hazirla(x.iloc[:520])
    for t in range(300, 520):
        a = [(z["kod"], round(z["stop"], 8), round(z["tp1"], 8)) for z in T.kurulumlar_t(tam, t)]
        b = [(z["kod"], round(z["stop"], 8), round(z["tp1"], 8)) for z in T.kurulumlar_t(kes, t)]
        assert a == b, t


def test_kurulumlar_gelecegi_gormuyor_gercek_veri():
    x = pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True)
    kes = 650
    tam, kd = T.hazirla(x), T.hazirla(x.iloc[:kes])
    on = np.zeros(kes, bool)
    for k in T.KOD:
        on |= tam[f"{k}_ON"].iloc[:kes].fillna(False).to_numpy(bool)
    gunler = [t for t in np.where(on)[0] if t >= 260]
    assert len(gunler) > 20
    for t in gunler:
        a = [(z["kod"], round(z["stop"], 8), round(z["tp1"], 8), z["tp2"]) for z in T.kurulumlar_t(tam, int(t))]
        b = [(z["kod"], round(z["stop"], 8), round(z["tp1"], 8), z["tp2"]) for z in T.kurulumlar_t(kd, int(t))]
        assert a == b, t


def test_piyasa_filtresi():
    up = pd.DataFrame({"Close": 100 + np.arange(300.0)}, index=pd.bdate_range("2020-01-01", periods=300))
    assert T.piyasa_serisi(up).iloc[-1] == "yesil"
    dn = pd.DataFrame({"Close": 400 - np.arange(300.0)}, index=up.index)
    assert T.piyasa_serisi(dn).iloc[-1] == "kirmizi"
    # 200 günlük üstünde ama 50 günlük altında → sarı
    c = np.r_[100 + np.arange(250.0), 349 - 3 * np.arange(1, 21)]
    sr = pd.DataFrame({"Close": c}, index=pd.bdate_range("2020-01-01", periods=len(c)))
    assert T.piyasa_serisi(sr).iloc[-1] == "sari"
    assert T.piyasa_isigi(sr.assign(Open=c, High=c, Low=c))["risk"] == 0.005


# ------------------------------------------------------------------ işlem yönetimi
def _yon(o, h, l, c, s10=None):
    n = len(c)
    d = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c}, index=pd.bdate_range("2021-01-01", periods=n))
    d["SMA10"] = s10 if s10 is not None else np.full(n, 0.0)
    return d


def test_yonetim_stop():
    d = _yon([100, 100, 99, 97], [101, 101, 100, 98], [99, 99, 94, 96], [100, 100, 96, 97])
    r = T.islem_yonet(d, 0, stop=95, tp1=110, son=3)
    assert r["durum"] == "kapandi" and r["sonuc"] == "stop" and r["gun"] == 2
    assert abs(r["getiri"] - (95 / 100 - 1 - 0.003)) < 1e-12
    assert abs(r["R"] - r["getiri"] / 0.05) < 1e-12


def test_yonetim_bosluklu_acilis_stop_altinda():
    d = _yon([100, 100, 90], [101, 101, 92], [99, 99, 89], [100, 100, 91])
    r = T.islem_yonet(d, 0, stop=95, tp1=110)
    assert r["sonuc"] == "stop" and abs(r["getiri"] - (0.90 - 1 - 0.003)) < 1e-12


def test_yonetim_tp1_sonra_basabas():
    d = _yon([100, 100, 105, 103], [101, 101, 111, 104], [99, 99, 104, 99], [100, 100, 108, 100])
    r = T.islem_yonet(d, 0, stop=95, tp1=110)
    assert r["sonuc"] == "tp1+basabas"
    assert abs(r["getiri"] - (0.5 * 0.10 + 0.5 * 0 - 0.003)) < 1e-12


def test_yonetim_tp1_sonra_ortalama_alti():
    s10 = [0, 0, 0, 0, 107]
    d = _yon([100, 100, 105, 108, 108], [101, 101, 111, 109, 109], [99, 99, 104, 107, 105], [100, 100, 108, 108, 106], s10)
    r = T.islem_yonet(d, 0, stop=95, tp1=110)
    assert r["sonuc"] == "tp1+ort10" and r["gun"] == 4
    assert abs(r["getiri"] - (0.5 * 0.10 + 0.5 * 0.06 - 0.003)) < 1e-12


def test_yonetim_tp2():
    d = _yon([100, 100, 105, 112], [101, 101, 111, 116], [99, 99, 104, 111], [100, 100, 108, 113])
    r = T.islem_yonet(d, 0, stop=95, tp1=110, tp2=115)
    assert r["sonuc"] == "tp1+tp2" and abs(r["getiri"] - (0.5 * 0.10 + 0.5 * 0.15 - 0.003)) < 1e-12


def test_yonetim_ayni_gun_stop_ve_tp1_stop_sayilir():
    d = _yon([100, 100, 100], [101, 101, 111], [99, 99, 94], [100, 100, 100])
    assert T.islem_yonet(d, 0, stop=95, tp1=110)["sonuc"] == "stop"


def test_yonetim_sure_ve_acik():
    n = 25
    c = np.full(n, 100.0); c[21] = 102
    d = _yon(c, c + 1, c - 1, c)
    r = T.islem_yonet(d, 0, stop=95, tp1=110, sure=20)
    assert r["sonuc"] == "sure" and r["gun"] == 20 and abs(r["getiri"] - (100 / 100 - 1 - 0.003)) < 1e-12
    assert T.islem_yonet(d, 10, stop=95, tp1=110, sure=20)["durum"] == "acik"
    assert T.islem_yonet(d, 0, stop=101, tp1=110)["durum"] == "acilmadi"


# ------------------------------------------------------------------ lot
def test_lot_hesabi():
    assert T.lot_hesapla(100, 95, 100_000, 0.01) == (200, "")              # 1000 TL risk / 5 TL
    lot, notu = T.lot_hesapla(100, 99, 100_000, 0.01)                       # 1000 lot = 100.000 TL > 1/5
    assert lot == 200 and "beşte" in notu
    assert T.lot_hesapla(100, 95, 100_000, 0.005)[0] == 100                 # sarı piyasa: yarım risk
    assert T.lot_hesapla(100, 101, 100_000, 0.01)[0] == 0


# ------------------------------------------------------------------ karne ve analist çağrısı
def test_karne_az_islem():
    df = pd.DataFrame({"giris_tarih": pd.to_datetime(["2026-01-02", "2026-02-02"]),
                       "cikis_tarih": pd.to_datetime(["2026-01-10", "2026-02-10"]),
                       "getiri": [0.05, -0.02], "R": [1.5, -1.0]})
    k = T.karne(df)
    assert k["n"] == 2 and k["az"] and k["kazanma"] == 0.5 and abs(k["ort_R"] - 0.25) < 1e-12


def test_analist_cagrisi_once_hedef():
    x = _df([100, 101, 99, 104, 111, 112], pay=0.5, bas="2026-03-02")
    r = T.cagri_takip({"tarih": "2026-03-02", "giris": 100.5, "stop": 97, "hedef1": 110}, x)
    assert r["durum"] == "kapandı" and r["sonuc"] == "hedef"
    x = _df([100, 101, 99, 95, 111], pay=0.5, bas="2026-03-02")
    assert T.cagri_takip({"tarih": "2026-03-02", "giris": 100.5, "stop": 97, "hedef1": 110}, x)["sonuc"] == "zarar kes"
    assert T.cagri_takip({"tarih": "2026-03-02", "giris": 90, "stop": 97, "hedef1": 110}, x)["durum"] == "hatalı kayıt"


# ------------------------------------------------------------------ TUPRS (11.12.2026)
def test_tuprs_vakasi():
    x = pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True)
    d = T.hazirla(x)
    t = len(d) - 1
    assert abs(float(d["Close"].iloc[t]) - 317.5) < 0.01
    # fiyat 50 günlük ortalamanın altında: trend şartı yok, K1–K3 tetiklenmez; K4 de yok
    assert not bool(d["TREND"].iloc[t])
    assert T.kurulumlar_t(d, t) == []
    iz = T.yarin_izle(d)
    k4 = [z for z in iz if z["kod"] == "K4"]
    assert k4 and abs(k4[0]["tetik"] - 313.25) < 0.01                    # 60 günün dibi, fiyatın 4 TL altında
    assert all(abs(z["tetik"] / 317.5 - 1) < 0.08 for z in iz)            # izleme seviyeleri fiyata yakın


# ------------------------------------------------------------------ ekran metinleri
def test_kart_satiri_ve_etiket():
    k = {"giris": 317.5, "stop": 305.25, "tp1": 345.0, "tp2": None, "rr": 2.24, "rozet": "gecmedi"}
    s = T.kart_satiri(k, 1234)
    assert s == "Giriş 317,50 · Zarar kes 305,25 · TP1 345,00 · TP2 yok (10 günlük ort. ile takip) · R/Ö 1:2,2 · Lot 1.234"
    # geçmeyen ya da kanıtsız kurulum asla "ŞİMDİ AL" değil; kırmızı piyasada hiçbiri
    assert T.baslik_etiketi(k, "yesil")[0] != "ŞİMDİ AL"
    assert T.baslik_etiketi({**k, "rozet": "yok"}, "yesil")[0] != "ŞİMDİ AL"
    assert T.baslik_etiketi({**k, "rozet": "gecti"}, "yesil")[0] == "ŞİMDİ AL"
    assert T.baslik_etiketi({**k, "rozet": "gecti"}, "kirmizi")[0] != "ŞİMDİ AL"


def test_rozet_json_yoksa_kanit_yok():
    assert T.rozet("K1", {})[0] == "yok"
    ist = {"karar": {"K1": "gecmedi"}, "ana": {"K1": {"dogrulama": {"fazla": -0.01, "n": 40}, "son_sinav": {"fazla": -0.02, "n": 31}}}}
    r = T.rozet("K1", ist)
    assert r[0] == "gecmedi" and r[1][0].startswith("Geçmişte tutmadı") and "%−1,00" in r[2]


def test_anlatim_senaryolari():
    d = T.hazirla(_k1())
    t = len(d) - 1
    l = float(d["Low"].iloc[t])
    hr = _hr(destek=[(l - 0.2, l + 0.1)], direnc=[(400, 401)])
    k = T.kurulumlar_t(d, t, hr)[0]
    L = T.anlatim(k, d, hr, {"durum": "sari"})
    assert 5 <= len(L) <= 8
    metin = " ".join(L)
    assert "Ana senaryo" in metin and "İptal" in metin and "Alternatif" in metin and T._f(k["stop"]) in metin
