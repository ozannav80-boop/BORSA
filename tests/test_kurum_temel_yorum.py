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
