"""Ay sonu değişim planı ve takip hesapları (degisim.py)."""
import pandas as pd
import pytest

import degisim as D

F = {"A": 100.0, "B": 50.0, "C": 20.0, "D": 10.0, "E": 5.0, "X": 40.0, "Y": 25.0}


def test_ilk_kurulum_esit_ve_nakit_eksiye_dusmez():
    p = D.degisim_plani(100_000, list("ABCDE"), F)
    assert {r["islem"] for r in p["satirlar"]} == {"Al"}
    assert p["kalan_nakit"] >= 0
    deg = [r["sonra_deger"] for r in p["satirlar"]]
    assert max(deg) - min(deg) <= max(F[s] for s in "ABCDE") * 1.01     # en fazla bir adet fark
    assert p["masraf"] == pytest.approx(p["alis"] * D.TEK_YON)
    assert p["alis"] + p["masraf"] + p["kalan_nakit"] == pytest.approx(100_000)
    assert p["kalan_nakit"] < max(F.values()) * (1 + D.TEK_YON)        # artan para dağıtıldı


def test_kalana_dokunulmaz_cikan_satilir():
    mevcut = {"A": 200, "B": 400, "X": 500}
    p = D.degisim_plani(0, ["A", "B", "C"], F, mevcut)
    by = {r["sembol"]: r for r in p["satirlar"]}
    assert by["X"]["islem"] == "Sat" and by["X"]["adet"] == 500
    assert by["A"]["islem"] == "Tut" and by["B"]["islem"] == "Tut"
    assert by["C"]["islem"] == "Al"
    gelir = 500 * 40 * (1 - D.TEK_YON)
    assert by["C"]["tutar"] + by["C"]["masraf"] + p["kalan_nakit"] == pytest.approx(gelir)
    assert p["sonra"] == {"A": 200, "B": 400, "C": by["C"]["adet"]}


def test_esitle_daha_cok_islem():
    mevcut = {"A": 500, "B": 10}
    p0 = D.degisim_plani(10_000, ["A", "B"], F, mevcut)
    p1 = D.degisim_plani(10_000, ["A", "B"], F, mevcut, esitle=True)
    assert p1["masraf"] > p0["masraf"]
    d = {s: a * F[s] for s, a in p1["sonra"].items()}
    assert abs(d["A"] - d["B"]) < 0.05 * p1["toplam"]
    assert p1["kalan_nakit"] >= 0


def test_fiyatsiz_sembol_hata():
    with pytest.raises(ValueError):
        D.degisim_plani(1000, ["A", "Q"], F)


def test_takip_ozeti_ve_endeks_kiyasi():
    df = D.takip_temizle(pd.DataFrame([
        {"tarih": "2027-01-02", "sembol": "thyao", "islem": "al", "adet": 10, "fiyat": 100, "masraf": None},
        {"tarih": "2027-01-10", "sembol": "THYAO", "islem": "Sat", "adet": 4, "fiyat": 110, "masraf": 0},
        {"tarih": "kötü", "sembol": "X", "islem": "Al", "adet": 1, "fiyat": 1, "masraf": 0},
    ]))
    assert len(df) == 2 and df.sembol.iloc[0] == "THYAO.IS"
    assert D.eldekiler(df) == {"THYAO.IS": 6}
    endeks = pd.Series([1000.0, 1100.0, 1200.0], index=pd.to_datetime(["2027-01-02", "2027-01-10", "2027-01-20"]))
    o = D.takip_ozeti(df, {"THYAO.IS": 120.0}, endeks)
    masraf = 10 * 100 * D.TEK_YON
    assert o["kz"] == pytest.approx(440 + 720 - 1000 - masraf)
    # endeks: 1000 TL / 1000 = 1 birim; 440 TL / 1100 = 0,4 birim çekildi; 0,6 × 1200 = 720
    assert o["xu_kz"] == pytest.approx(720 + 440 - 1000)
    assert o["fark"] == pytest.approx(o["kz"] - o["xu_kz"])


def test_kural_kiyasi():
    k = D.kural_kiyasi({"A": 1, "Z": 3}, ["A", "B"])
    assert k == {"uyan": ["A"], "eksik": ["B"], "fazla": ["Z"]}


def test_gecerli_liste_onizleme_ve_kesin():
    kayit = {"ilk_n": 2, "son": {"tarih": "2026-12-11", "liste": [{"sembol": "A"}, {"sembol": "B"}, {"sembol": "C"}]}}
    g = D.gecerli_liste("2026-12-13", kayit, None)
    assert g["liste"] == ["A", "B"] and not g["kesin"] and g["degisim"] == pd.Timestamp("2026-12-31")
    defter = pd.DataFrame({"veri_gunu": ["2026-12-31", "2026-12-31"], "sira": [2, 1], "sembol": ["Y", "X"]})
    g = D.gecerli_liste("2027-01-05", kayit, defter)
    assert g["kesin"] and g["liste"] == ["X", "Y"] and g["degisim"] == pd.Timestamp("2027-01-29")
    # şubatta aralık kaydı artık geçerli değil → önizleme
    assert not D.gecerli_liste("2027-02-10", kayit, defter)["kesin"]
    # kayıt günü bugünden sonraysa kullanılmaz
    assert not D.gecerli_liste("2026-12-20", kayit, defter)["kesin"]
