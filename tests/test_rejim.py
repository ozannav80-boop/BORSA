"""Rejime göre bölünmüş ölçüm (RAPOR_16): panelle aynı piyasa rejimi, geleceği görmeme, karar kuralı."""
import numpy as np
import pandas as pd

import kurumsal_rapor as K
from olcum import rejim_testi as R
from yardimci import sabit_ohlcv


def test_piyasa_rejimi_panelle_ayni():
    e = sabit_ohlcv()
    pr = R.piyasa_rejimi(e)
    ad = {"yükseliş": "yukselis", "düşüş": "dusus", "karışık": "karisik"}
    for k in range(220, len(e), 9):
        assert ad[K.endeks_baglami(e["Close"].iloc[:k], e.iloc[:k])["rejim"]] == pr.iloc[k - 1], k


def test_piyasa_gelecegi_gormuyor_ve_gun_eslemesi():
    e = sabit_ohlcv()
    tam, kes = R.piyasa_rejimi(e), R.piyasa_rejimi(e.iloc[:400])
    assert tam.iloc[:400].equals(kes)
    gunler = pd.DatetimeIndex([e.index[300], e.index[300] + pd.Timedelta(hours=12), e.index[301]])
    g = R.piyasa_gunlere(tam, gunler)
    assert g.iloc[0] == tam.iloc[300] and g.iloc[1] == tam.iloc[300] and g.iloc[2] == tam.iloc[301]


def test_hisse_grubu():
    assert R.hisse_grubu("Trend (aşağı)") == "trend" and R.hisse_grubu("Sıkışmadan genişlemeye geçiş") == "dar"
    assert R.hisse_grubu("Yatay / geçiş") == "yatay" and R.hisse_grubu("Yüksek volatilite") == "oynak"
    assert R.hisse_grubu(None) is None


def test_karar_kurali():
    def z(f, d, n=(40, 20, 20)):
        return {dn: {"n": nn, "fazla": ff, "diger": dd} for dn, nn, ff, dd in zip(R.DON, n, f, d)}
    assert R.karar_uyari(z((-0.01, -0.02, -0.01), (0.0, 0.0, -0.005))) == "guclu"
    assert R.karar_uyari(z((-0.01, -0.02, -0.01), (0.0, -0.03, -0.005))) == "fark_yok"
    assert R.karar_uyari(z((0.0, 0.01, 0.002), (-0.01, -0.01, -0.01))) == "tutmuyor"
    assert R.karar_uyari(z((-0.01, -0.02, -0.01), (0.0, 0.0, 0.0), n=(40, 20, 9))) == "yetersiz"
    assert np.isfinite(R.MIN_N["son_sinav"])


def test_rejim_ozeti(tmp_path):
    import json
    import trader as T
    dn3 = R.DON
    g = lambda k, f=-0.01, d=0.0: {"karar": k, "zayif": False, **{dn: {"fazla": f, "diger": d} for dn in dn3}}  # noqa: E731
    ist = {"uyari": {"geritest_asagi": {"hisse": {"trend": g("fark_yok")}, "piyasa": {"yukselis": g("guclu")}},
                     "tuzak_yukari": {"hisse": {}, "piyasa": {"dusus": g("tutmuyor", 0.01)}}},
           "siralama": {"yukselis": g("daha_iyi", 0.03, 0.01), "dusus": g("fark_yok"), "_toplam": {}}}
    f = tmp_path / "r.json"
    f.write_text(json.dumps(ist), encoding="utf-8")
    r = T.rejim_ozeti(f)
    assert "geri test piyasa yükselişteyken" in r["uyari"] and "tutmadı: başarısız yukarı kırılım" in r["uyari"]
    assert "daha iyiydi: piyasa yükselişteyken" in r["siralama"] and "+%3,00" in r["siralama"]
    ist["uyari"]["geritest_asagi"]["piyasa"]["yukselis"]["son_sinav"]["diger"] = -0.0099
    f.write_text(json.dumps(ist), encoding="utf-8")
    assert "son 12 ayda diğer rejimlerle fark yok" in T.rejim_ozeti(f)["uyari"]
    assert T.rejim_ozeti(tmp_path / "yok.json") == {}
