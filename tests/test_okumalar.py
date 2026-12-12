"""Kalan panel okumalarının ölçümü (RAPOR_15): panelle aynı durum, geleceği görmeme, duruma giriş günü."""
import numpy as np
import pandas as pd

import kurumsal_rapor as K
import trader as T
from gostergeler import gostergeler
from olcum import okumalar_testi as O
from yardimci import sabit_ohlcv

KESIMLER = (260, 301, 377, 420, 455, 500)


def _x():
    return gostergeler(sabit_ohlcv())


def test_deger_alani_panelle_ayni():
    x = _x()
    val, vah = O.deger_alani_serisi(x)
    for k in KESIMLER:
        pr = T.hacim_profili(x.iloc[:k].tail(250))
        assert np.isclose(pr["val"], val[k - 1]) and np.isclose(pr["vah"], vah[k - 1]), k


def test_hacim_durumlari_panelle_ayni():
    """Panelin hacim cümlesi (birikim / dağıtım / OBV uyumsuzluğu) ile ölçümün o günkü durumu aynı."""
    x = _x()
    c, v = x["Close"], x["Volume"]
    dc = c.diff()
    oran = v.where(dc > 0, 0).rolling(19).sum() / v.where(dc < 0, 0).rolling(19).sum().clip(lower=1e-9)
    fd, od = c / c.shift(20) - 1, x["OBV"] - x["OBV"].shift(20)
    for k in range(260, len(x), 7):
        metin = T.hacim(x.iloc[:k])["metin"]
        i = k - 1
        assert ("birikim diye" in metin) == bool(oran.iloc[i] >= 1.3), k
        assert ("dağıtım diye" in metin) == bool(oran.iloc[i] <= 0.77), k
        assert ("pozitif hacim uyumsuzluğu" in metin) == bool(fd.iloc[i] < -0.01 and od.iloc[i] > 0), k
        assert ("eşlik etmiyor" in metin) == bool(fd.iloc[i] > 0.01 and od.iloc[i] < 0), k


def test_rejim_panelle_ayni():
    x = _x()
    rj, sq, _ = O.rejim_serisi(x)
    for k in range(260, len(x), 5):
        m = K.olcumler(x.iloc[:k])
        assert K.rejim(m)[0] == rj.iloc[k - 1], k
        assert m["squeeze"] == bool(sq.iloc[k - 1]), k


def test_gelecegi_gormuyor():
    x = _x()
    ec = x["Close"]
    tam = O.olay_serileri(x, ec)
    for k in (300, 450):
        kes = O.olay_serileri(x.iloc[:k], ec.iloc[:k])
        assert tam.iloc[:k].equals(kes), k


def test_giris_gunu():
    """Durum üç gün sürerse olay yalnızca ilk gün sayılır."""
    idx = pd.bdate_range("2024-01-01", periods=60)
    c = np.r_[np.full(30, 100.0), np.linspace(100, 110, 30)]
    v = np.r_[np.full(30, 1e6), np.full(30, 3e6)]
    x = gostergeler(pd.DataFrame({"Open": c, "High": c + 0.5, "Low": c - 0.5, "Close": c, "Volume": v}, index=idx))
    ol = O.olay_serileri(x, x["Close"])
    gun = np.flatnonzero(ol["b1_birikim"].to_numpy())
    assert len(gun) == 1 and gun[0] == 31          # c[30] hâlâ 100: ilk yükselen gün 31


def test_okuma_notu(tmp_path):
    import json
    dn3 = ("gelistirme", "dogrulama", "son_sinav")
    z = {dn: {"10": {"fazla": -0.005}} for dn in dn3}
    f = tmp_path / "o.json"
    f.write_text(json.dumps({"a": {"gecti": False, **z}, "b": {"gecti": True, "zayif": True, **z},
                             "c": {"gecti": True, "zayif": False, **z}}), encoding="utf-8")
    assert "tutmadı" in T.okuma_notu("a", f) and "-%0,50" in T.okuma_notu("a", f)
    assert "etkisi küçük" in T.okuma_notu("b", f)
    assert "Testte tuttu" in T.okuma_notu("c", f)
    assert T.okuma_notu("yok", f) == "" and T.okuma_notu("a", tmp_path / "yok.json") == ""
