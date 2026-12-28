"""BIST 50 tarayıcı (PLAN.md madde 35): eksik veri, tek hissenin hata vermesi, hiç uygun çıkmaması, kırmızı piyasa ışığı,
bitmemiş mum, Decimal hesaplar, işlem sonucu, canlı defter ve resmî liste."""
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import tarayici as TR
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

KOK = Path(__file__).resolve().parent.parent
YESIL = {"durum": "yesil", "sma200": 100.0}
KIRMIZI = {"durum": "kirmizi", "sma200": 13224.66}


def _d(seed=0, n=400):
    return gostergeler(sabit_ohlcv(n=n, seed=seed))


def _kart(durum, giris=None, stop=None, tp1=None, bant=None, neden=""):
    plan = None if giris is None else {"giris": giris, "stop": stop, "tp1": tp1, "bant": bant or (giris, giris)}
    return {"durum": durum, "plan": plan, "neden": neden}


# ---------------------------------------------------------------- Decimal
def test_decimal_yuvarlama_ve_risk_odul():
    assert TR.adima_yuvarla(45.617) == Decimal("45.62")
    assert TR.adima_yuvarla(313.13) == Decimal("313.25")         # 250–500 arası adım 0,25
    assert TR.adima_yuvarla(1234.4) == Decimal("1234")
    rr = TR.risk_odul(Decimal("100"), Decimal("98"), Decimal("104"))
    assert isinstance(rr, Decimal) and rr == Decimal("2.00")
    assert TR.risk_odul(100, 100, 104) is None                    # zarar kes girişten aşağıda değil
    assert TR.risk_odul(100, None, 104) is None                   # zarar kes yok
    assert TR.risk_odul(100, 98, 99) is None                      # hedef girişin altında


def test_net_getiri_maliyetle_ayni():
    from olcum.maliyet import net_getiri as eski
    for g, c in ((45.62, 47.10), (313.25, 300.0), (12.34, 12.34), (1500.0, 1600.0)):
        n = TR.net_getiri(g, c)
        assert isinstance(n, Decimal)
        assert abs(float(n) - float(eski(g, c))) < 1e-12
    assert TR.net_getiri(100, 100) < 0                            # aynı fiyattan al-sat: maliyet kadar zarar


# ---------------------------------------------------------------- bitmemiş mum
def test_bitmemis_mum_atilir():
    x = sabit_ohlcv(n=30, baslangic="2026-11-05")
    bugun = x.index[-1]
    ogle = datetime(bugun.year, bugun.month, bugun.day, 15, 0)
    aksam = datetime(bugun.year, bugun.month, bugun.day, 18, 45)
    assert TR.kapanmamisi_at(x, "THYAO.IS", ogle).index[-1] < bugun
    assert TR.kapanmamisi_at(x, "THYAO.IS", aksam).index[-1] == bugun
    ertesi = datetime(bugun.year, bugun.month, bugun.day, 10, 0) + pd.Timedelta(days=1)
    assert TR.kapanmamisi_at(x, "THYAO.IS", ertesi).index[-1] == bugun      # dünkü mum kesin


def _sahte_indirici(veri, patlayan=()):
    """yf.download yerine: istenen sembollerin MultiIndex tablosu; 'patlayan' parçalar istisna fırlatır."""
    def indir(liste):
        if any(s in patlayan for s in liste):
            raise RuntimeError("ağ hatası")
        parca = {s: veri[s] for s in liste if s in veri}
        if not parca:
            return pd.DataFrame()
        return pd.concat(parca, axis=1)
    return indir


def test_veri_indir_hata_ve_bitmemis_mum():
    x = sabit_ohlcv(n=300, baslangic="2025-11-03")
    bugun = x.index[-1]
    veri = {"AAA.IS": x, "BBB.IS": x * 1.1, "CCC.IS": x * 0.9}
    ogle = datetime(bugun.year, bugun.month, bugun.day, 14, 0)
    v, h = TR.veri_indir(["AAA.IS", "BBB.IS", "YOK.IS", "CCC.IS", "PAT.IS"], ogle, parca=2,
                         indirici=_sahte_indirici(veri, patlayan={"PAT.IS"}))
    assert set(v) == {"AAA.IS", "BBB.IS", "CCC.IS"}
    assert h == {"YOK.IS": "veri alınamadı", "PAT.IS": "veri alınamadı"}
    assert all(z.index[-1] < bugun for z in v.values())         # gün bitmeden oluşan mum yok


# ---------------------------------------------------------------- tek hisse
def test_uygun_ve_sari_piyasa():
    d = _d()
    k = _kart("simdi_al", 100.0, 98.0, 104.0)
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=k, kurulum=[])
    assert r["sonuc"] == TR.UYGUN and r["kaynak"] == "kisa" and r["rr"] == Decimal("2.00")
    assert isinstance(r["giris"], Decimal) and isinstance(r["stop"], Decimal)
    r = TR.hisse_tara(d, "AAA.IS", {"durum": "sari", "sma200": 1.0}, kart=k, kurulum=[])
    assert r["sonuc"] == TR.UYGUN and "yarım boyut" in r["neden"]


def test_kirmizi_piyasada_uygun_denmez():
    d = _d()
    r = TR.hisse_tara(d, "AAA.IS", KIRMIZI, kart=_kart("simdi_al", 100.0, 98.0, 104.0), kurulum=[])
    assert r["sonuc"] == TR.BEKLE and "BIST100" in r["kosul"] and "13.224,66" in r["kosul"]
    r = TR.hisse_tara(d, "AAA.IS", {"durum": None}, kart=_kart("simdi_al", 100.0, 98.0, 104.0), kurulum=[])
    assert r["sonuc"] == TR.BEKLE                                 # piyasa bilinmiyorsa da UYGUN değil


def test_risk_odul_dusuk_ya_da_zarar_kes_yok_uygun_degil():
    d = _d()
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=_kart("simdi_al", 100.0, 98.0, 102.8), kurulum=[])   # R/Ö 1,4
    assert r["sonuc"] == TR.UZAK and "1,5" in r["neden"]
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=_kart("simdi_al", 100.0, None, 104.0), kurulum=[])
    assert r["sonuc"] == TR.UZAK
    c = float(d["Close"].iloc[-1])
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=_kart("uzak_dur", neden="Zayıf risk/ödül. Ek."),
                      kurulum=[{"kod": "K2", "stop": c * 0.97, "tp1": c * 1.04}])                    # R/Ö ≈ 1,33
    assert r["sonuc"] == TR.UZAK and r["neden"] == "Zayıf risk/ödül."


def test_kurulum_adayi_ve_en_yuksek_risk_odul():
    d = _d()
    c = float(d["Close"].iloc[-1])
    ks = [{"kod": "K3", "stop": c * 0.98, "tp1": c * 1.05}, {"kod": "K1", "stop": c * 0.98, "tp1": c * 1.08}]
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=_kart("uzak_dur"), kurulum=ks)
    assert r["sonuc"] == TR.UYGUN and r["kaynak"] == "K1" and r["rr"] >= Decimal("3.5")
    assert r["giris"] == TR.adima_yuvarla(c)


def test_aciga_satis_alim_listesine_karismaz():
    r = TR.hisse_tara(_d(), "AAA.IS", YESIL, kart=_kart("aciga_satis", 100.0, 102.0, 96.0), kurulum=[])
    assert r["sonuc"] == TR.UZAK and "alım şartı yok" in r["neden"]
    r = TR.hisse_tara(_d(), "AAA.IS", YESIL, kart=dict(_kart("aciga_satis", 100.0, 102.0, 96.0), yon="aşağı"), kurulum=[])
    assert "eğilim aşağı" in r["neden"]
    r = TR.hisse_tara(_d(), "AAA.IS", YESIL, kart=dict(_kart("aciga_satis", 100.0, 102.0, 96.0), yon="yatay",
                                                       kirilim=(90.0, 92.0)), kurulum=[])
    assert "aşağı" not in r["neden"] and "eğilim yatay" in r["neden"]       # PLAN.md 40: çelişki yok


def test_bekle_kosullari():
    d = _d()
    c = float(d["Close"].iloc[-1])
    k = _kart("bekleme_emri", c * 0.97, c * 0.95, c * 1.02, bant=(c * 0.965, c * 0.97))
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=k, kurulum=[])
    assert r["sonuc"] == TR.BEKLE and "bandına gelip" in r["kosul"] and r["uzaklik_atr"] > 0
    k = _kart("kirilimda_al", c * 1.01, c * 0.99, c * 1.05)
    r = TR.hisse_tara(d, "AAA.IS", YESIL, kart=k, kurulum=[])
    assert r["sonuc"] == TR.BEKLE and "üstünde hacimli kapanış" in r["kosul"]


# ---------------------------------------------------------------- bütün liste
def _sahte_tara(sonuclar):
    def f(d, s, piy, **_):
        z = sonuclar.get(s, TR.UZAK)
        if z == "patla":
            raise ValueError("bozuk veri")
        c = float(d["Close"].iloc[-1])
        out = {"sembol": s, "tarih": d.index[-1], "fiyat": c, "atr": 1.0, "sonuc": z, "kaynak": None, "giris": None,
               "stop": None, "tp1": None, "rr": None, "neden": "x", "kosul": "", "uzaklik_atr": None, "kisa_durum": None,
               "piyasa": piy.get("durum")}
        if z == TR.UYGUN:
            out.update(kaynak="kisa", giris=Decimal("100"), stop=Decimal("98"), tp1=Decimal("104"), rr=Decimal("2.00"))
        return out
    return f


def test_tek_hissenin_hatasi_ve_eksik_veri_taramayi_durdurmaz(monkeypatch):
    monkeypatch.setattr(TR, "hisse_tara", _sahte_tara({"BBB.IS": "patla", "CCC.IS": TR.UYGUN}))
    x = sabit_ohlcv(n=400)
    veri = {"AAA.IS": x, "BBB.IS": x, "CCC.IS": x, "KSA.IS": x.tail(100), "ESK.IS": x.iloc[:-3]}
    r = TR.tara(veri, sabit_ohlcv(n=400, seed=5), ["AAA.IS", "BBB.IS", "CCC.IS", "YOK.IS", "KSA.IS", "ESK.IS"],
                hatalar={"YOK.IS": "veri alınamadı"})
    assert r["hatalar"]["BBB.IS"] == "hesaplanamadı"
    assert r["hatalar"]["YOK.IS"] == "veri alınamadı"
    assert r["hatalar"]["KSA.IS"].startswith("veri yetersiz")
    assert "güncel değil" in r["hatalar"]["ESK.IS"]
    assert [z["sembol"] for z in r["uygun"]] == ["CCC.IS"] and len(r["uzak"]) == 1
    assert r["ozet"] == "6 hisseden 1'i uygun, beklemede olan yok."


def test_hic_uygun_cikmazsa(monkeypatch):
    monkeypatch.setattr(TR, "hisse_tara", _sahte_tara({}))
    x = sabit_ohlcv(n=400)
    r = TR.tara({"AAA.IS": x, "BBB.IS": x}, sabit_ohlcv(n=400, seed=5), ["AAA.IS", "BBB.IS"])
    assert r["uygun"] == [] and r["uygun_yok"] == "Bugün uygun hisse yok, beklemek de bir karardır."
    assert r["ozet"] == "2 hisseden hiçbiri uygun değil, beklemede olan yok."


def test_kirmizi_piyasa_isigi_gercek_akista(monkeypatch):
    """XU100 200 günlük ortalamanın altında → piyasa_isigi kırmızı → şartı oluşan hisse bile UYGUN değil."""
    n = 400
    idx = pd.bdate_range("2025-01-02", periods=n)
    xc = np.linspace(14000, 10000, n)
    xu = pd.DataFrame({"Open": xc, "High": xc * 1.01, "Low": xc * 0.99, "Close": xc, "Volume": 1e9}, index=idx)
    monkeypatch.setattr(TR, "_kisa_kart", lambda d, s: _kart("simdi_al", float(d["Close"].iloc[-1]),
                                                            float(d["Close"].iloc[-1]) * 0.98,
                                                            float(d["Close"].iloc[-1]) * 1.05))
    monkeypatch.setattr(TR, "_kurulumlar", lambda d, hd=None, t=None: [])
    x = sabit_ohlcv(n=n, baslangic="2025-01-02")
    r = TR.tara({"AAA.IS": x}, xu, ["AAA.IS"])
    assert r["piyasa"]["durum"] == "kirmizi"
    assert r["uygun"] == [] and len(r["bekle"]) == 1 and r["bekle"][0]["kosul"].startswith("BIST100")
    xu2 = xu.copy()
    xu2["Close"] = np.linspace(10000, 14000, n)
    xu2["Open"] = xu2["Close"]
    r2 = TR.tara({"AAA.IS": x}, xu2, ["AAA.IS"])
    assert r2["piyasa"]["durum"] == "yesil" and len(r2["uygun"]) == 1


def test_ozet_cumlesi_ekleri():
    assert TR.ozet_cumlesi(50, 2, 11) == "50 hisseden 2'si uygun, 11'i beklemede."
    assert [TR._sira_ek(n) for n in (1, 3, 6, 9, 10, 14, 20, 40, 50)] == \
        ["1'i", "3'ü", "6'sı", "9'u", "10'u", "14'ü", "20'si", "40'ı", "50'si"]


# ---------------------------------------------------------------- işlem sonucu
def _ohlc(satirlar, bas="2026-01-05"):
    idx = pd.bdate_range(bas, periods=len(satirlar))
    return pd.DataFrame(satirlar, columns=["Open", "High", "Low", "Close"], index=idx)


def test_islem_sonucu_kurallari():
    t0 = (100, 101, 99, 100)
    # zarar kes gün içinde
    x = _ohlc([t0, (100, 101, 97, 98), t0, t0, t0, t0])
    z = TR.islem_sonucu(x, 0, 98.5, 104)
    assert z["sonuc"] == "stop" and z["cikis"] == Decimal("98.5") and z["gun"] == 1
    # hedef
    x = _ohlc([t0, (100, 101, 99, 100), (101, 105, 100, 104), t0, t0, t0])
    z = TR.islem_sonucu(x, 0, 98, 104)
    assert z["sonuc"] == "tp1" and z["cikis"] == Decimal("104") and z["gun"] == 2
    # aynı gün ikisi → zarar kes
    x = _ohlc([t0, (100, 105, 97, 100), t0, t0, t0, t0])
    assert TR.islem_sonucu(x, 0, 98, 104)["sonuc"] == "stop"
    # ikinci gün açılış zarar kesin altında → açılıştan
    x = _ohlc([t0, t0, (96, 97, 95, 96), t0, t0, t0])
    z = TR.islem_sonucu(x, 0, 98, 104)
    assert z["sonuc"] == "stop" and z["cikis"] == Decimal("96")
    # süre doldu
    x = _ohlc([t0] * 5 + [(100, 101, 99, 100.5)])
    z = TR.islem_sonucu(x, 0, 98, 104)
    assert z["sonuc"] == "sure" and z["gun"] == 5 and z["cikis"] == Decimal("100.5")
    # açılış zarar kesin altında → açılmaz; veri yetmez → bekliyor
    x = _ohlc([t0, (97, 99, 96, 98), t0, t0, t0, t0])
    assert TR.islem_sonucu(x, 0, 98, 104)["durum"] == "acilmadi"
    assert TR.islem_sonucu(_ohlc([t0] * 4), 0, 98, 104)["durum"] == "bekliyor"


# ---------------------------------------------------------------- canlı defter
def test_defter_yaz_ve_puanla(tmp_path):
    dosya = tmp_path / "tarayici_defteri.csv"
    n = 20
    idx = pd.bdate_range("2026-12-14", periods=n)
    yuk = pd.DataFrame({"Open": np.linspace(100, 110, n), "High": np.linspace(101, 111, n),
                        "Low": np.linspace(99.5, 109.5, n), "Close": np.linspace(100.2, 110.2, n)}, index=idx)
    duz = pd.DataFrame({"Open": 50.0, "High": 50.5, "Low": 49.5, "Close": 50.0}, index=idx)
    xu = pd.DataFrame({"Open": 10000.0, "High": 10050.0, "Low": 9950.0, "Close": 10000.0}, index=idx)
    tarama = {"tarih": idx[1], "piyasa": {"durum": "yesil"},
              "uygun": [{"sembol": "AAA.IS", "sonuc": TR.UYGUN, "kaynak": "K1", "giris": Decimal("100.5"),
                         "stop": Decimal("98"), "tp1": Decimal("103"), "rr": Decimal("1.00"), "fiyat": 100.5, "neden": "x"}],
              "bekle": [], "uzak": [{"sembol": "BBB.IS", "sonuc": TR.UZAK, "kaynak": None, "giris": None, "stop": None,
                                      "tp1": None, "rr": None, "fiyat": 50.0, "neden": "y"}],
              "hatalar": {"CCC.IS": "veri alınamadı"}}
    sat = TR.defter_satirlari(tarama)
    assert len(sat) == 3 and {s["sonuc"] for s in sat} == {TR.UYGUN, TR.UZAK, TR.VERI_YOK}
    assert TR.deftere_yaz(sat, dosya) == 3
    assert TR.deftere_yaz(sat, dosya) == 0                        # aynı gün iki kez yazılmaz
    eski = [dict(s, veri_gunu="2026-12-01") for s in sat]
    assert TR.deftere_yaz(eski, dosya) == 0                       # canlı başlangıçtan önceki gün yazılmaz
    p = TR.puanla({"AAA.IS": yuk, "BBB.IS": duz}, xu, dosya, n_min=1)
    assert p["uygun"] == 1 and p["kapanan"] == 1
    isl = p["islemler"][0]
    assert isl["sonuc"] == "tp1" and isinstance(isl["net"], Decimal) and isl["net"] > 0
    assert p["rastgele_95"] is not None and p["gecti"] is not None
    # 5 iş günü dolmadıysa puanlanmaz
    p2 = TR.puanla({"AAA.IS": yuk.iloc[:5], "BBB.IS": duz.iloc[:5]}, xu, dosya, n_min=1)
    assert p2["kapanan"] == 0 and p2["bekleyen"] == 1 and p2["gecti"] is None


# ---------------------------------------------------------------- liste
ORNEK = ("BILESEN KODU;BULTEN_ADI;ENDEKS KODU;ENDEKS ADI;ENDEKS INGILIZCE ADI;TARIH(GG/AA/YYYY)\r\n"
         "CONSTITUENT CODE;CONSTITUENT NAME;INDEX CODE;INDEX NAME IN TURKISH;INDEX NAME IN ENGLISH;DATE(DD/MM/YYYY)\r\n"
         "AKBNK.E;AKBANK;XU100;BIST 100;BIST 100;16/12/2026\r\n"
         "AKBNK.E;AKBANK;XU050;BIST 50;BIST 50;16/12/2026\r\n"
         "THYAO.E;TURK HAVA YOLLARI;XU050;BIST 50;BIST 50;16/12/2026\r\n")


def test_resmi_liste_ayiklama_ve_eskime():
    a = TR.resmi_liste_ayikla(ORNEK)
    assert a["semboller"] == ["AKBNK.IS", "THYAO.IS"] and a["dosya_tarihi"] == "2026-12-16"
    with pytest.raises(ValueError):
        TR.resmi_liste_ayikla(ORNEK, "XU030")
    assert str(TR._ceyrek_sonu(pd.Timestamp("2026-12-16"))) == "2026-12-31"
    assert str(TR._ceyrek_sonu(pd.Timestamp("2027-01-05"))) == "2027-03-31"
    li = {"gecerlilik_son": "2026-12-31"}
    assert not TR.liste_eski_mi(li, pd.Timestamp("2026-12-31").date())
    assert TR.liste_eski_mi(li, pd.Timestamp("2027-01-02").date())
    assert TR.liste_eski_mi(None)


def test_bist50_json_resmi_kaynaktan():
    li = json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))
    assert li["adet"] == 50 == len(set(li["semboller"]))
    assert all(s.endswith(".IS") for s in li["semboller"])
    assert li["kaynak_url"].startswith("https://www.borsaistanbul.com/") and li["gecerlilik_son"]


def test_eski_31_hisselik_evren_degismedi():
    from olcum.evren import BIST
    assert len(BIST) == 31 and "THYAO.IS" in BIST


# ---------------------------------------------------------------- gerçek vaka
def test_gercek_veri_tuprs():
    """TUPRS 11.12.2026: kısa vade kartı açığa satış (DEVAM.md) → tarayıcıda alım listesine girmez."""
    x = pd.read_csv(KOK / "tests" / "veri" / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True)
    r = TR.hisse_tara(gostergeler(x[["Open", "High", "Low", "Close", "Volume"]]), "TUPRS.IS", YESIL)
    assert r["sonuc"] in (TR.UYGUN, TR.BEKLE, TR.UZAK)
    if r["kisa_durum"] == "aciga_satis":
        assert r["sonuc"] != TR.UYGUN or r["kaynak"] != "kisa"


def _yeni_liste(cikar=3, tarih="2027-01-04"):
    j = json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))
    s = j["semboller"][cikar:] + [f"YEN{k}.IS" for k in range(cikar)]
    return dict(semboller=s, adlar={k: j["adlar"].get(k, "YENI") for k in s}, dosya_tarihi=tarih)


def test_ceyrek_basinda_liste_kendisi_yenilenir(tmp_path):
    """28.12.2026: liste yalnız elle yenileniyordu; ocakta eski listeyle tarama sürerdi."""
    f, b = tmp_path / "bist50.json", pd.Timestamp("2027-01-04").date()
    j = json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))
    j["gecerlilik_son"] = "2026-12-31"                               # test takvimden bağımsız kalsın
    ilk = json.dumps(j, ensure_ascii=False)
    f.write_text(ilk, encoding="utf-8")

    def patlar():
        raise OSError("ağ yok")
    assert TR.liste_tazele(pd.Timestamp("2026-12-31").date(), patlar, f) is None                       # dönem bitmedi: ağa çıkılmaz
    for indir, soz in ((patlar, "yenilenemedi"), (lambda: _yeni_liste(tarih="2026-12-31"), "daha yayımlamadı"), (lambda: _yeni_liste(20), "beklendiği gibi değil"),
                       (lambda: {**_yeni_liste(), "semboller": _yeni_liste()["semboller"][:49]}, "beklendiği gibi değil")):
        assert soz in TR.liste_tazele(b, indir, f) and f.read_text(encoding="utf-8") == ilk            # şüphede eldeki liste değişmez
    m = TR.liste_tazele(b, _yeni_liste, f)
    y = json.loads(f.read_text(encoding="utf-8"))
    assert "yenilendi" in m and "YEN0, YEN1, YEN2" in m and y["gecerlilik_son"] == "2027-03-31" and TR.liste_denetle(y) == [] and not list(tmp_path.glob("*.tmp"))
    assert TR.liste_tazele(b, patlar, f) is None
