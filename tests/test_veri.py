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
