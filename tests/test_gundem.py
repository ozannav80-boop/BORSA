"""Takvim, bilanço beklentisi ve portföyün sade özeti (28.12.2026, kullanıcı isteği). Ağsız."""
import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from bilanco import denetim, takvim as T
from kurum import etki, gundem as G
from risk import portfoy_ozet as P

B = date(2026, 12, 28)


@pytest.fixture
def dosya(tmp_path, monkeypatch):
    f = tmp_path / "takvim.json"
    monkeypatch.setattr(T, "DOSYA", f)
    f.write_text(json.dumps(dict(cekim="x", kaynak="x", ppk=["2027-01-21", "2027-03-18"], fed=["2027-01-27"], faiz=[["2026-01-23", 37.0], ["2026-10-23", 36.0]], tufe=[])), encoding="utf-8")
    T._oku.cache_clear()
    yield f
    T._oku.cache_clear()


def test_resmi_sayfalar_cozulur():
    assert T.coz_ppk("<table><tr><th>Karar</th></tr><tr><td><p>21 Ocak 2027</p></td><td>28 Ocak 2027</td><td>11 &#350;ubat 2027</td></tr><tr><td> 18 Mart 2027</td></tr><tr><td></td><td>4 Haziran 2027</td></tr></table>") == ["2027-01-21", "2027-03-18"]
    assert T.coz_faiz("<td>23.01.2026</td><td>-</td><td>37.00</td><td>23.10.2026</td><td>-</td><td>36,00</td>") == [["2026-01-23", 37.0], ["2026-10-23", 36.0]]
    fed = "<h4>2027 FOMC Meetings</h4> January <b>26-27</b> March 16-17* October 26-27 Monetary Policy Strategy Meeting November 16-17* Note: A two-day meeting is scheduled for January 25-26, 2028. Last Update: x <h4>2026 FOMC Meetings</h4> April/May 30-1 December 8-9*"
    assert T.coz_fed(fed) == ["2026-05-01", "2026-12-09", "2027-01-27", "2027-03-17", "2027-11-17"]                      # karar alınmayan strateji toplantısı ve dipnottaki tarih sayılmaz
    z = dict(gTarih="2026-12-03T10:00:00", donemi="Kasım 2026", adi="Tüketici Fiyat Endeksi (TÜFE)", sorumluKisaAd="TÜİK")
    assert T.coz_tufe({"a": [z, {**z, "adi": "Yİ-ÜFE"}], "b": []}) == [["2026-12-03", "Kasım 2026"]]


def test_enflasyon_gunu_resmi_yoksa_tahmini_yazilir(dosya):
    """Kural 2026'nın on iki resmî gününün on birini verdi; kalan gün (5 Haziran, bayram) kuralla bulunamaz, bu yüzden 'tahminî' yazılır."""
    resmi = {1: 5, 2: 3, 3: 3, 4: 3, 5: 4, 7: 3, 8: 3, 9: 3, 10: 5, 11: 3, 12: 3}
    assert all(T.is_gunu(date(2026, a, 3)).day == g for a, g in resmi.items())
    q = [z for z in T.olaylar(B, 10) if z["tur"] == "tufe"][0]
    assert q["tarih"] == date(2027, 1, 4) and not q["kesin"] and q["ad"] == "Aralık ayı enflasyonu"
    d = json.loads(dosya.read_text(encoding="utf-8"))
    dosya.write_text(json.dumps({**d, "tufe": [["2027-01-05", "Aralık 2026"]], "x": "y" * 9}), encoding="utf-8")
    T._oku.cache_clear()
    q = [z for z in T.olaylar(B, 10) if z["tur"] == "tufe"][0]
    assert q["tarih"] == date(2027, 1, 5) and q["kesin"]


def test_kaynak_gelmezse_eldeki_tarihler_durur(dosya):
    once = json.loads(dosya.read_text(encoding="utf-8"))

    def patlar(u):
        raise OSError(u)
    assert "eskisi duruyor" in T.tazele(B, patlar) and json.loads(dosya.read_text(encoding="utf-8")) == once
    bos = lambda u: '{"yayindaOlanlarList":[],"yayindaOlmayanlarList":[]}' if "tuik" in u else "<html>bakım</html>"
    T.tazele(B, bos)
    T._oku.cache_clear()
    d = json.loads(dosya.read_text(encoding="utf-8"))
    assert (d["ppk"], d["fed"], d["faiz"]) == (once["ppk"], once["fed"], once["faiz"])
    kisa = lambda u: "<td>23.10.2026</td><td>-</td><td>36.00</td>" if "Repo" in u else bos(u)
    T.tazele(B, kisa)
    assert json.loads(dosya.read_text(encoding="utf-8"))["faiz"] == once["faiz"]                                           # kısalmış tablo üstüne yazılmaz


def test_hissenin_kendi_gunu_kalabalikta_kaybolmaz(dosya):
    l = G.olaylar("ISCTR.IS", B, date(2027, 2, 4))
    assert len(l) <= G.EN_COK and [q for q in l if q["tur"] == "bilanco"] and l == sorted(l, key=lambda q: (q["tarih"], q["ad"]))
    m = " ".join(G.satirlar(l, B))
    assert "Bilanço günü (tahminî)" in m and "beklenti" not in m.split("Bilanço günü")[1] and "1 Ocak Cuma (4 gün sonra)" in m
    k = G.yakin(l, B)
    assert k == "" == G.yakin([], B)                                             # genel günler kartta yinelenmez: aşağıdaki kutuda ve ana sayfada (29.12.2026)
    m = " ".join(G.satirlar(l, B))
    assert "Borsa İstanbul kapalı (yılbaşı)" in m and "(tahminî)" in m and m.count("Faiz beklentisini değiştirir") <= 1
    assert G.yakin([dict(tarih=B, ad="Bilanço günü", saat=None, kesin=False, tur="bilanco", neden="x")], B).startswith("**Yaklaşan gün:** ")
    assert not [q for q in G.olaylar("ISCTR.IS", B, date(2026, 11, 5)) if q["tur"] == "bilanco"]                            # geçmiş gün yazılmaz
    assert {q["tur"] for q in G.olaylar("AAPL", B)} == {"fed"} and "tatil" not in {q["tur"] for q in G.olaylar("GRAM-ALTIN", B)}
    assert T.ne_zaman(B, B) == "bugün" and T.ne_zaman(date(2026, 12, 29), B) == "yarın" and G.serit(B).count("·") == 2


def test_surpriz_sozu_anlamsiz_yuzde_yazmaz():
    assert [G.surpriz_soz(*q) for q in ((-.05, -.43), (-.8, .5), (.07, .07), (.21, .97), (10, 9), (4.14, 1.93))] == ["beklentiden kötü", "beklentiden iyi", "beklentiye yakın", "beklentinin iki katından çok üstünde", "beklentinin %10 altında", "beklentinin %53 altında"]
    t = G.beklenti_tablosu([dict(tarih="2026-08-04 03:00", beklenen=.57, gerceklesen=.39), dict(tarih="2026-11-05 22:00", beklenen=.68, gerceklesen=.42)])
    assert [q["Açıklandı"] for q in t] == ["05.11.2026", "04.08.2026"] and t[0]["Gelen"] == "0,42"


def test_etken_notu_politika_faizini_yazar(dosya):
    q = etki.hesapla("ISCTR.IS", None, pd.Series(dtype=float), None, lambda t: None)
    m = etki.satirlar(q)[0]
    assert "Merkez Bankası faizi" in m and "Şu an %36; 23.10.2026 tarihinde %37 iken indi." in m and "Sıradaki karar" in m
    assert etki.FAIZ not in etki.kodlar("ISCTR.IS") and etki.faiz_soz(B).endswith("Sıradaki karar 21.01.2027.")


def test_takvim_dosyasi_ve_denetimi():
    f = denetim.Path(__file__).resolve().parent.parent / "olcum" / "sonuclar" / "takvim.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    assert denetim.dosya_denetle(f) == [] and d["ppk"][0] == "2027-01-21" and "2027-10-27" not in d["fed"] and d["faiz"][-1][1] > 0


# ---------------------------------------------------------------- portföy
def _x(s, pay, **k):
    return dict(sembol=s, agirlik=pay, kripto=False, **k)


def _risk(sem, pay, c, var=.03, beta=1.1):
    return dict(kol=sem, w=dict(zip(sem, pay)), rc=dict(zip(sem, pay)), corr=pd.DataFrame(c, sem, sem), var95=var, mdd=-.25, beta_p=beta)


def test_portfoy_ozeti_yigilmayi_ve_kaybi_soyler():
    l = [_x("ISCTR.IS", 45), _x("GARAN.IS", 25), _x("TUPRS.IS", 30)]
    r = _risk(["ISCTR.IS", "GARAN.IS", "TUPRS.IS"], [.45, .25, .30], [[1, .8, .2], [.8, 1, .2], [.2, .2, 1]])
    bas, m = P.ozet(l, r, 100_000, "TRY")
    t = " ".join(m)
    assert bas == "Paran tek yere yığılmış" and "%70 kadarı Banka grubunda (ISCTR, GARAN)" in t and "ISCTR ile GARAN" in t and "TUPRS ile" not in t
    assert "%3,0 (3.000 TL)" in t and "%11 (11.000 TL)" in t and "%9,0 erir (9.000 TL)" in t
    r["rc"]["TUPRS.IS"] = .5
    assert "**Riski en çok taşıyan:** TUPRS" in " ".join(P.ozet(l, r, 100_000, "TRY")[1])


def test_portfoy_ozeti_uc_durumlar():
    assert P.ozet([], None, 0, "TRY") == ("", []) and P.ozet([_x("ISCTR.IS", 100)], None, 1000, "TRY")[0] == "Tek hisseye bağlısın"
    s = ["ISCTR.IS", "TUPRS.IS", "ASELS.IS", "BIMAS.IS", "AAPL"]
    bas, m = P.ozet([_x(q, 20) for q in s], _risk(s, [.2] * 5, np.eye(5)), 5000, "USD")
    assert bas == "Dağılım dengeli görünüyor" and "hiçbir ikili" in m[0] and "USD" in " ".join(m) and "nan" not in " ".join(m)
    assert [g for g, _, _ in P.sektor_payi([_x("XYZAA.IS", 50), _x("QWERT.IS", 50)])] == ["XYZAA", "QWERT"]                 # sektörü bilinmeyenler bir sektör sayılmaz
    assert (P.grup("BTC-USD"), P.grup("GC=F"), P.grup("AAPL"), P.grup("GARAN.IS")) == ("Kripto", "Altın ve emtia", "ABD hisseleri", "Banka")
