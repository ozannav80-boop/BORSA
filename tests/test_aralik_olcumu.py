"""Kısa trade aralığının ölçümü (olcum/aralik_testi.py, PLAN.md 63): geleceği görmez, emir ve çıkış kuralı ön kayıttaki gibidir."""
import numpy as np
import pytest

from kurum import pazar
from kurum import teknik as T
from olcum import aralik_testi as A
from test_kurum_tutarlilik import seri

Q = dict(ust=100., alt=98., hedef=105.)


def test_aralik_gelecegi_gormez_ve_kartla_aynidir():
    from test_kurum_tutarlilik import coz
    T.SURUM, n = 2, 0
    for tur in ("yatay", "oynak", "yukselen"):
        for tohum in range(1, 5):
            d = seri(tur, tohum=tohum)
            x = T.hazirla(d)
            pazar.ayarla("bist")
            for i in (len(d) - 60, len(d) - 1):
                assert A.aralik(x, i) == A.aralik(T.hazirla(d.iloc[:i + 1]), i)
            a = coz(d)
            k, q = a["anlam"]["aralik"], A.aralik(x, len(d) - 1)
            if k and not k["dar"]:
                n += 1
                assert q == dict(ust=k["alis"]["ust"], alt=k["alis"]["alt"], hedef=k["satis"]["alt"])
            else:
                assert q is None
    assert n >= 3


def test_emir_ust_kenardan_dolar_altinda_acilista_iptal():
    o, l, c = np.array([102, 102, 101, 101.]), np.array([101, 101, 99.5, 99.]), np.array([102, 101.5, 100.5, 100.])
    assert A.dolum(o, l, c, 0, Q) == (2, 100.)
    assert A.dolum(np.array([102, 99., 1, 1]), np.array([101, 98.5, 1, 1]), c, 0, Q) == (1, 99.)
    assert A.dolum(np.array([102, 97., 1, 1]), l, c, 0, Q) is None


def test_cikis_hedef_bozulma_ve_sure():
    n = 14
    o, h, c = np.full(n, 101.), np.full(n, 102.), np.full(n, 101.)
    assert A.cikis(o, h, c, 1, 105., 98.) == (10, 101.)                          # 10. işlem günü kapanışı
    h2 = h.copy(); h2[1] = 106.
    assert A.cikis(o, h2, c, 1, 105., 98.) == (10, 101.)                         # alındığı gün satış sayılmaz
    h2[4] = 106.
    assert A.cikis(o, h2, c, 1, 105., 98.) == (4, 105.)
    c2, o2 = c.copy(), o.copy(); c2[3], o2[4] = 97., 96.
    assert A.cikis(o2, h, c2, 1, 105., 98.) == (4, 96.)                          # altında kapanış, ertesi açılış
    assert A.cikis(o, h, c, 5, 105., 98.) is None


def test_hukum_on_kayittaki_sarttir():
    d = lambda **k: {q: {**dict(n=40, ort=.01, alt=.002, kontrol=.0, fazla=.01), **k} for q in A.KT.DN}
    assert A.hukum(d(), True) == "GEÇTİ" and A.hukum(d(alt=-.001), True) == "ZAYIF GEÇTİ" and A.hukum(d(n=29), True) == "KARAR VERİLEMEZ"
    assert {A.hukum(d(**k), True) for k in (dict(ort=-.001), dict(kontrol=.0095), dict(fazla=-.001))} == {"GEÇMEDİ"} and A.hukum(d(fazla=None), False) == "GEÇTİ"


def test_ekrandaki_gecmis_cumlesi_olcumden_okunur(monkeypatch):
    from kurum import kisa_trade, kutu, olasilik
    r = lambda h, *o: dict(hukum=h, donem={str(i): dict(isabet=.42 + .03 * i, ort=v) for i, v in enumerate(o)})
    monkeypatch.setattr(olasilik, "_aralik_dosyasi", lambda: dict(bist=r("GEÇMEDİ", -.0091, -.0061, -.0105), abd=r("GEÇMEDİ", -.0011, -.0012), emtia=r("GEÇMEDİ", .001, .002), kripto=r("GEÇTİ", .01, .02)))
    assert "4–5 tanesinde" in kutu.aralik_gecmisi("bist") and "%−0,6 ile %−1,0 arası" in kutu.aralik_gecmisi("bist").replace("−1,1", "−1,0") and "izleme listesidir" in kisa_trade.notu()
    assert "işlem başına %−0,1)" in kutu.aralik_gecmisi("abd") and "belirgin iyi değildi" in kutu.aralik_gecmisi("ons", "GC=F") and kutu.aralik_gecmisi("kripto").endswith("kârdı.")
    assert kutu.aralik_gecmisi("ons", "SI=F") == kutu.aralik_gecmisi("gram", "GRAM-ALTIN") == kutu.aralik_gecmisi("kur", "USDTRY=X") == ""          # ölçülmeyen yerde "sınanmadı" yazar


def test_kayitli_sonuc_dort_pazari_da_icerir():
    import json
    j = json.loads(A.CIKTI.read_text(encoding="utf-8"))
    assert set(j) == {"bist", "abd", "emtia", "kripto"} and all(A.hukum(v["donem"], k in ("bist", "abd")) == v["hukum"] for k, v in j.items())
