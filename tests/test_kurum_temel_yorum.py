"""Temel yorumunun kendi içinde çelişmediği, kayıtlı bütün şirketlerde denetlenir (ağsız)."""
import copy

import pytest

from kurum import temel, temel_yorum as Y


@pytest.fixture(scope="module")
def hepsi():
    out = []
    for d in (temel.oku_dosya(), temel.oku_abd()):
        for s in d["hisseler"]:
            a = temel.analiz(s, dosya=d)
            if a:
                out.append((s, a, Y.kisa(a), {b["baslik"]: b["metin"] for b in Y.bolumler(a)}))
    if len(out) < 100:
        pytest.skip("temel veri dosyası eksik")
    return out


def test_buyume_donemi_dogru_yazilir(hepsi):
    """Yahoo büyümesi son çeyreğindir (TUPRS: 474/286 milyar = %66); 'bir yılda' denmez."""
    n = 0
    for s, a, k, b in hepsi:
        t = b.get("Büyüme", "")
        assert "bir yılda" not in t, s
        n += "çeyre" in t
        d = {r["kod"]: r["deger"] for r in a["satirlar"]}
        if (d["net_marj"] or 0) < 0 and (d["kar_buyume"] or 0) > 0:
            assert "toplamı zarar" in t, s
    assert n > 100


def test_rahat_borc_en_zayif_yansa_nedeni_yazar(hepsi):
    n = 0
    for s, a, k, b in hepsi:
        t = b.get("Borç", "")
        if "zayıf yanı borç" in k and ("rahat" in t or "borç baskısı yok" in t):
            n += 1
            assert "Emsalinin gerisinde kaldığı yer" in t, s
    assert n


def test_kaynagin_celisen_kar_buyumesi_kullanilmaz():
    d = copy.deepcopy(temel.oku_dosya())
    h = d["hisseler"]["TUPRS.IS"]
    h["kar_buyume"], h["ceyrek_kar"] = .5, [10.0, 80.0]
    a = temel.analiz("TUPRS.IS", dosya=d)
    assert next(r for r in a["satirlar"] if r["kod"] == "kar_buyume")["deger"] is None and any("tutmuyor" in u for u in a["uyari"])
    h["ceyrek_kar"] = [15.0, 10.0]
    assert next(r for r in temel.analiz("TUPRS.IS", dosya=d)["satirlar"] if r["kod"] == "kar_buyume")["deger"] == .5


def test_serbest_nakit_ceyreklerden():
    """Yahoo'nun özet alanı 16 şirkette ters işaretliydi; dört çeyrek toplanır, tablo birikimliyse yıllık tablo kullanılır."""
    from datetime import date

    from kurum.temel_veri import serbest_nakit
    g = [date(2025, 12, 31), date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]
    yil = {"2025-12-31": {"serbest": 74.0}}
    assert serbest_nakit(list(zip(g, (22.5, 14.2, -5.1, 11.8))), yil) == (pytest.approx(43.4), "son dört çeyrek")
    assert serbest_nakit(list(zip(g, (74.0, -7.7, -10.8, -20.0))), yil) == (74.0, "2025 yılı")                # aralık çeyreği = bütün yıl: birikimli
    assert serbest_nakit([(date(2025, 9, 30), -0.7), (g[0], 10.7), (g[1], -7.7), (g[2], -10.8), (g[3], -20.0)], {"2025-12-31": {"serbest": 10.7}}) == (pytest.approx(-8.6), "son 12 ay")      # ASELS
    assert serbest_nakit(list(zip(g[1:], (1.0, 2.0, 3.0))), yil) == (74.0, "2025 yılı") and serbest_nakit([], {}) == (None, None)


def test_nakit_uyarisi_rakamla_ayni(hepsi):
    n = 0
    for s, a, _, b in hepsi:
        eksi = any(u.startswith("Serbest nakit akışı eksi") for u in a["uyari"])
        if not a["finansal"] and a["ham"].get("nakit_akisi") is not None:
            n += eksi
            assert eksi == (a["ham"]["nakit_akisi"] < 0), s
    assert n >= 5


def test_bozuk_carpanlar_kullanilmaz(hepsi):
    """FROTO beklenen F/K 0,3 ve '100/100 ucuz', YKBNK F/K 527 görünüyordu (bölünmeden önceki hisse başı kâr)."""
    t = dict(piyasa_degeri=1000.0, gelir=1000.0, net_marj=.1, tablo_para="TRY", para="TRY")                   # gerçek F/K 10
    assert temel.carpanlar({**t, "fk": 10.0, "ileri_fk": 7.0}) == (10.0, 7.0)
    assert temel.carpanlar({**t, "fk": 10.0, "ileri_fk": .34}) == (10.0, None) and temel.carpanlar({**t, "fk": 10.0, "ileri_fk": 540.0}) == (10.0, None)
    assert temel.carpanlar({**t, "fk": 527.0, "ileri_fk": 3.3}) == (None, 3.3)
    assert temel.carpanlar({**t, "net_marj": .0025, "fk": 400.0, "ileri_fk": 180.0}) == (400.0, 180.0)
    for s, a, _, b in hepsi:
        d = {r["kod"]: r["deger"] for r in a["satirlar"]}
        assert d["ileri_fk"] is None or d["ileri_fk"] >= 1.5, s
        assert a["hedef"] is None or 1 / 3 < a["hedef"]["ort"] / a["fiyat"] < 3, s


def test_zarar_eden_sirket_kisa_yorumda_soylenir(hepsi):
    z = [(s, k) for s, a, k, _ in hepsi if next(r["deger"] for r in a["satirlar"] if r["kod"] == "net_marj") is not None and next(r["deger"] for r in a["satirlar"] if r["kod"] == "net_marj") < 0]
    assert len(z) >= 3 and all("zarar yazdı" in k for _, k in z), [s for s, k in z if "zarar yazdı" not in k]


def test_abd_okumasinda_bulunanlar(hepsi):
    n = 0
    for s, a, k, b in hepsi:
        assert "%0 üstünde" not in k and "%0 altında" not in k, s
        roe = next(r["deger"] for r in a["satirlar"] if r["kod"] == "roe")
        if roe is not None and roe > .8:
            n += 1
            assert "özkaynağı kârına göre çok küçük" in b["Para kazanma gücü"], s
        if s in ("F", "GM", "DE"):
            assert any("finansman koluna" in u for u in a["uyari"])
    assert n
