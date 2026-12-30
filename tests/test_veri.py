"""veri.py testleri (ağ yok: yfinance taklit edilir)."""
import pandas as pd
import pytest

import veri
from yardimci import sabit_ohlcv


class SahteTicker:
    def __init__(self, sembol):
        self.sembol = sembol

    def history(self, period=None, auto_adjust=None, **_):
        assert period == "max" and auto_adjust is True
        if self.sembol == "YOK":
            raise RuntimeError("bağlantı yok")
        return sabit_ohlcv(seed=len(self.sembol))


@pytest.fixture
def sahte_yf(monkeypatch):
    monkeypatch.setattr(veri.yf, "Ticker", SahteTicker)
    monkeypatch.setattr(veri.ha, "veri_topla", lambda s: {"info": {"currency": "USD"}, "hist": None,
                                                         "fin": "F", "bs": "B", "cf": "C"})
    for fn in (veri.yukle, veri.yukle_varlik, veri.benchmark_yukle):
        fn.clear()
    yield
    for fn in (veri.yukle, veri.yukle_varlik, veri.benchmark_yukle):
        fn.clear()


def test_yukle_bicimi(sahte_yf):
    hist, v = veri.yukle("AAPL")
    assert list(hist.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert v["fin"] == "F"


def test_fiyatsiz_son_satir_atilir():
    d = sabit_ohlcv(n=50)
    d.iloc[-1, d.columns.get_indexer(["Open", "High", "Low", "Close"])] = float("nan")
    t = veri.fiyatsiz_satirlari_at(d)
    assert len(t) == 49 and t["Close"].notna().all()
    assert veri.fiyatsiz_satirlari_at(None) is None


def test_yukle_hata_yutulur(sahte_yf):
    hist, _ = veri.yukle("YOK")
    assert hist is None
    assert veri.benchmark_yukle("YOK") is None


def test_yukle_varlik_hisse_disi_bilanco_yok(sahte_yf):
    _, v = veri.yukle_varlik("BTC-USD")
    assert v == {"info": {"currency": "USD"}, "fin": None, "bs": None, "cf": None}
    _, v = veri.yukle_varlik("AAPL")
    assert v["fin"] == "F"


def test_yukle_varlik_sentetik_gram(sahte_yf):
    hist, v = veri.yukle_varlik("GRAM-ALTIN")
    assert v["info"]["currency"] == "TRY"
    assert (hist["Volume"] == 0).all() and not hist.isna().any().any()


def test_sentetik_gram_hesabi():
    idx = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"])
    ons = pd.DataFrame({"Open": [2000.0] * 3, "High": [2000.0] * 3, "Low": [2000.0] * 3,
                        "Close": [2000.0, 2100.0, 2200.0]}, index=idx)
    kur = pd.DataFrame({"Close": [30.0, 31.0]}, index=idx[:2])   # 3. gün kur eksik → önceki kur
    g = veri.sentetik_gram(ons, kur)
    assert g["Close"].tolist() == pytest.approx([2000 * 30 / 31.1035, 2100 * 31 / 31.1035, 2200 * 31 / 31.1035])


def test_varlik_turu():
    assert veri.varlik_turu("GRAM-ALTIN") == "emtia"
    assert veri.varlik_turu("EURTRY=X") == "doviz"
    assert veri.varlik_turu("XU100.IS") == "endeks"
    assert veri.varlik_turu("ETH-USD") == "kripto"
    assert veri.varlik_turu("THYAO.IS") == "hisse"


def test_veri_kontrol_bist_sicrama_ve_cift_tarih():
    d = sabit_ohlcv(n=300)
    d.iloc[200, d.columns.get_loc("Close")] *= 1.15
    d = pd.concat([d, d.iloc[[-1]]])
    mesajlar = veri.veri_kontrol(d, "THYAO.IS")
    metin = " ".join(m for _, m in mesajlar)
    assert "olağan dışı fiyat sıçraması" in metin
    assert "çift kayıt" in metin
    assert "bayat" in metin   # sabit veri 2023'te bitiyor


def test_veri_kontrol_bos():
    assert veri.veri_kontrol(sabit_ohlcv().iloc[:0], "AAPL") == [("KRİTİK", "Veri yok.")]


def test_vadeli_kontrat_degisirken_iki_fiyat_ayri_soylenir():
    """27.12.2026: Brent'te üstteki fiyat yeni vadeden, grafik eski vadedendi."""
    from datetime import date
    h = pd.DataFrame({"Close": [90.65, 90.80]}, index=pd.to_datetime(["2026-12-23", "2026-12-24"]))
    c = dict(gun=date(2026, 12, 24), Close=87.94, onceki=88.22)
    assert veri.vade_farki(h, c, "BZ=F") == (87.94, 90.80) and veri.vade_farki(h, {**c, "Close": 90.75}, "BZ=F") is None
    assert veri.vade_farki(h, {**c, "gun": date(2026, 12, 28), "onceki": 87.94, "Close": 88.5}, "BZ=F") == (88.5, 90.80)
    assert veri.vade_farki(h, {**c, "gun": date(2026, 12, 28), "onceki": 90.80, "Close": 85.}, "BZ=F") is None      # gerçek düşüş vade farkı sanılmaz
    assert veri.vade_farki(h, c, "THYAO.IS") is None and veri.vade_farki(h, None, "BZ=F") is None and veri.vade_farki(h.iloc[:0], c, "BZ=F") is None


def test_bankada_sanayi_uyarilari_yazilmaz():
    """27.12.2026: GARAN'da kredi büyümesi "[KRİTİK] serbest nakit akışı negatif" diye görünüyordu."""
    import hisse_analiz as ha
    m = dict(ni=10., fcf=-5., rev_g=.4, ocf_ni=.1, nd_ebitda=6., gm_d=-.1, inv_g=1., rec_g=.8, cur_ratio=.5)
    t = dict(sma200=100., fiyat=120., high52=130.)
    assert len(ha.bayraklar(m, t)) >= 5 and [s for s, _ in ha.bayraklar(m, t, finans=True)] == ["DÜŞÜK"]
    assert ha.bayraklar({**m, "ni": -1.}, t, finans=True)[0][0] == "KRİTİK"                # zarar bankada da kritiktir


def test_canli_ekle():
    """Günlük tablo son günü geç verse de anlık veriden tamamlanır; ölçek uyuşmazsa dokunulmaz."""
    from datetime import date
    i = pd.DatetimeIndex(["2026-12-17", "2026-12-18"], tz="Europe/Istanbul")
    h = pd.DataFrame(dict(Open=[1.0, 2], High=[1.0, 2], Low=[1.0, 2], Close=[328.25, 347.5], Volume=[1.0, 2]), index=i)
    c = dict(gun=date(2026, 12, 21), Open=349.75, High=354.25, Low=346.75, Close=351.0, Volume=9.0, saat="18:09", onceki=347.5)
    x = veri.canli_ekle(h, c)
    assert len(x) == 3 and x["Close"].iloc[-1] == 351.0 and len(h) == 2 and x.index.tz is not None
    y = veri.canli_ekle(x, {**c, "Close": 352.0})
    assert len(y) == 3 and y["Close"].iloc[-1] == 352.0
    assert len(veri.canli_ekle(h, {**c, "onceki": 173.75})) == 2                 # bölünme ya da eksik gün
    assert veri.canli_ekle(h, None) is h and len(veri.canli_ekle(h, {**c, "gun": date(2026, 12, 16)})) == 2


def test_bolunme_duzelt():
    h = sabit_ohlcv()[["Open", "High", "Low", "Close", "Volume"]].astype(float)
    assert veri.bolunme_duzelt(h) is h or veri.bolunme_duzelt(h).equals(h)
    b = h.copy()
    b.iloc[:-50, :4] *= 3.0
    b.iloc[:-50, 4] /= 3.0
    d = veri.bolunme_duzelt(b)
    assert (d["Close"].iloc[:-50] / h["Close"].iloc[:-50] - 1).abs().max() < .11 and d["Close"].iloc[-1] == h["Close"].iloc[-1]


def test_canli_gun_acilistan_once_son_gunu_verir(monkeypatch):
    """22.12.2026 09:49: '1 günlük dakika' isteği boş geldi, günlük tabloda da 21.12 yoktu; uygulama 18.12'ye geri düşüyordu."""
    ix = pd.DatetimeIndex([*pd.date_range("2026-12-18 10:00", periods=3, freq="min", tz="Europe/Istanbul"), *pd.date_range("2026-12-21 10:00", periods=3, freq="min", tz="Europe/Istanbul")])
    tam = pd.DataFrame(dict(Open=[1., 1, 1, 348, 349, 350], High=[1., 1, 1, 349, 354, 351], Low=[1., 1, 1, 347, 348, 349], Close=[1., 1, 1, 349, 350, 350], Volume=[9, 9, 9, 100, 200, 300]), index=ix)

    class T:
        def __init__(self, s):
            self.history_metadata = {}

        def history(self, interval, auto_adjust, period=None, start=None, end=None):
            self.history_metadata = dict(regularMarketTime=pd.Timestamp("2026-12-21 18:09", tz="Europe/Istanbul"), regularMarketPrice=351.0, regularMarketDayHigh=354.25,
                                         regularMarketDayLow=346.75, regularMarketVolume=700, previousClose=351.0, chartPreviousClose=351.0 if period else 347.5)
            return tam.iloc[:0] if period else tam[(tam.index >= pd.Timestamp(start, tz=tam.index.tz)) & (tam.index < pd.Timestamp(end, tz=tam.index.tz))]
    monkeypatch.setattr(veri.yf, "Ticker", T)
    c = veri.canli_gun.__wrapped__("X.IS")
    assert str(c["gun"]) == "2026-12-21" and (c["Open"], c["High"], c["Low"], c["Close"], c["Volume"], c["onceki"]) == (348.0, 354.25, 346.75, 351.0, 700.0, 347.5)


def _gunluk(gunler, kap):
    ix = pd.DatetimeIndex(gunler, tz="Europe/Istanbul")
    return pd.DataFrame(dict(Open=kap, High=[k + 1 for k in kap], Low=[k - 1 for k in kap], Close=kap, Volume=100.0), index=ix)


def test_aradaki_kayip_gun_doldurulur(monkeypatch):
    """22.12.2026 10:15: günlük tabloda 18.12'den sonra 22.12 geliyordu; TUPRS kararı iki gün eski kapanışa göre veriliyordu."""
    d = dict(gun=pd.Timestamp("2026-12-21").date(), Open=349.75, High=350.5, Low=346.75, Close=350.0, Volume=16.0, onceki=347.5, gunler=[pd.Timestamp("2026-12-18").date(), pd.Timestamp("2026-12-21").date()])
    monkeypatch.setattr(veri, "onceki_gun", lambda s, g: d)
    c = dict(gun=pd.Timestamp("2026-12-22").date(), Open=349.5, High=350.0, Low=348.0, Close=348.75, Volume=2.0, saat="10:15", onceki=351.0, sembol="TUPRS.IS")
    for h in (_gunluk(["2026-12-17", "2026-12-18"], [328.25, 347.5]), _gunluk(["2026-12-17", "2026-12-18", "2026-12-22"], [328.25, 347.5, 349.0])):
        x = veri.canli_ekle(h, c)
        assert [str(t)[:10] for t in x.index[-3:]] == ["2026-12-18", "2026-12-21", "2026-12-22"] and x["Close"].tolist()[-2:] == [351.0, 348.75]
        assert x["High"].iloc[-2] == 351.0 and x["Open"].iloc[-2] == 349.75                      # resmî kapanış dakikanın dışındaysa mum onu kapsar
    monkeypatch.setattr(veri, "onceki_gun", lambda s, g: {**d, "onceki": 200.0})               # fiyat ölçeği farklı: dokunulmaz
    assert "2026-12-21" not in [str(t)[:10] for t in veri.canli_ekle(_gunluk(["2026-12-17", "2026-12-18"], [328.25, 347.5]), c).index]
    monkeypatch.setattr(veri, "onceki_gun", lambda s, g: {**d, "gun": pd.Timestamp("2026-12-18").date()})      # tatil: arada işlem günü yok
    assert len(veri.canli_ekle(_gunluk(["2026-12-17", "2026-12-18"], [328.25, 350.0]), c)) == 3


def test_bosluk_yalniz_gerekince(monkeypatch):
    s = lambda t: pd.Timestamp(t, tz="Europe/Istanbul")
    h = _gunluk(["2026-12-18", "2026-12-21"], [10.0, 10.1])
    assert not veri.bosluk_var(h, s("2026-12-22 09:50")) and veri.bosluk_var(h, s("2026-12-22 19:05")) and veri.bosluk_var(h.iloc[:1], s("2026-12-22 09:50"))
    assert not veri.bosluk_var(_gunluk(["2026-12-17", "2026-12-18"], [1.0, 1.0]), s("2026-12-21 09:00")) and veri.bosluk_var(_gunluk(["2026-12-18", "2026-12-22"], [1.0, 1.0]), s("2026-12-22 12:00"))
    assert not veri.bosluk_var(_gunluk(["2026-12-17", "2026-12-18"], [1.0, 1.0]), s("2026-12-19 21:00"))       # cumartesi akşamı
    monkeypatch.setattr(veri, "canli_gun", lambda x: (_ for _ in ()).throw(AssertionError("çağrılmamalı")))
    t = {"A.IS": h, "AAPL": h.iloc[:1]}
    assert veri.bosluk_doldur(t, s("2026-12-22 09:50")) is t


def test_tasan_hacim_duzeltilir(monkeypatch):
    """SASA 21.12.2026: günlük 36.249.848, saatlik toplam 1.066 milyon; gerçek 36,2 milyon + 2^30 = 1.110 milyon."""
    T = 2 ** 30
    assert veri.hacim_tasma(36249848.0, 1065945995 * .82 / .96) == 36249848.0 + T and veri.hacim_tasma(7e8, 6e8) == 7e8 and veri.hacim_tasma(5e8, 0) == 5e8
    for v in (1.2e9, 3.4e9, 5.6e9, 7.7e9):                                          # birden çok kez taşan
        assert veri.hacim_tasma(v % T, v * .82) == pytest.approx(v)
    h = _gunluk(["2026-12-17", "2026-12-18", "2026-12-21"], [1.3, 1.28, 1.3])
    h["Volume"] = [7e8, 8e8, 36249848.0]
    monkeypatch.setattr(veri, "_saatlik_hacim", lambda s: {"2026-12-18": 6.5e8, "2026-12-21": 9.1e8})
    x = veri.hacim_duzelt(h, "SASA.IS")
    assert x["Volume"].tolist() == [7e8, 8e8, 36249848.0 + T] and h["Volume"].iloc[-1] == 36249848.0
    monkeypatch.setattr(veri, "_saatlik_hacim", lambda s: (_ for _ in ()).throw(AssertionError("çağrılmamalı")))
    k = h.assign(Volume=1e6)
    assert veri.hacim_duzelt(k, "TUPRS.IS") is k and veri.hacim_duzelt(h, "AAPL") is h


def test_yarim_islenmis_sermaye_artirimi(monkeypatch):
    """CANTE 26.01.2026: günlük tabloda %-15,9, saatlikte %+0,5 → önceki fiyatlar 0,837 ile çarpılır. Düşüş iki kaynakta da varsa (BUCIM) dokunulmaz."""
    h = _gunluk(["2026-01-22", "2026-01-23", "2026-01-26", "2026-01-27"], [2.10, 2.08, 1.75, 1.80])
    g = lambda *v: {"hacim": {}, "kapanis": dict(zip(("2026-01-22", "2026-01-23", "2026-01-26", "2026-01-27"), v))}
    monkeypatch.setattr(veri, "_saatlik_gun", lambda s: g(2.10, 2.08, 2.09, 2.14))
    x = veri.kaynak_duzelt(h, "CANTE.IS")
    assert x["Close"].iloc[1] == pytest.approx(2.08 * (1.75 / 2.08) / (2.09 / 2.08)) and x["Close"].iloc[2:].tolist() == [1.75, 1.80] and abs(x["Close"].pct_change().iloc[2]) < .01
    monkeypatch.setattr(veri, "_saatlik_gun", lambda s: g(2.10, 2.08, 1.74, 1.80))
    assert veri.kucuk_bolunmeler(h, "BUCIM.IS") == [] and veri.kaynak_duzelt(h, "BUCIM.IS") is h
    monkeypatch.setattr(veri, "_saatlik_gun", lambda s: 1 / 0)
    assert veri.kaynak_duzelt(h, "X.IS") is h                                    # saatlik gelmezse tablo aynen kalır


def test_endeksin_onceki_kapanisi_gunluk_tablodan(monkeypatch):
    """30.12.2026: Yahoo'nun chartPreviousClose'u BIST 100'de 28.12'de kalmıştı; ana sayfa %+0,36 yerine "%+4,29, sert yükseldi" yazdı. Hisselerde alan doğruydu, onlara dokunulmaz."""
    h = _gunluk(["2026-12-28", "2026-12-29", "2026-12-30"], [11043.3, 11475.9, 11516.85])

    class T:
        def __init__(self, s):
            pass

        def history(self, **k):
            return h
    monkeypatch.setattr(veri.yf, "Ticker", T)
    monkeypatch.setattr(veri, "_endeks_oncekisi", veri._endeks_oncekisi.__wrapped__)
    assert veri._onceki_kapanis("XU100.IS", "2026-12-30", 11043.3) == 11475.9 and veri._onceki_kapanis("BIMAS.IS", "2026-12-30", 409.) == 409.
    h = h.drop(h.index[1])                                                       # tabloda dünkü gün eksik: dakikalık son fiyat
    monkeypatch.setattr(veri, "onceki_gun", lambda s, g: dict(gun=pd.Timestamp("2026-12-29").date(), Close=11461.2))
    assert veri._onceki_kapanis("XU100.IS", "2026-12-30", 11043.3) == 11461.2
    h = h.iloc[:0]                                                               # tablo gelmedi: Yahoo'nun yazdığı kalır
    assert veri._onceki_kapanis("XU100.IS", "2026-12-30", 11043.3) == 11043.3 and veri._onceki_kapanis("XU100.IS", "2026-12-30", None) is None
