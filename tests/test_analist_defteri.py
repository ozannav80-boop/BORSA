import pandas as pd
import pytest

import analiz_motoru as M
from olcum import analist_defteri as D
from olcum import kisa_vade_defteri as KVD


def _d(mumlar, bas="2026-01-05"):
    x = pd.DataFrame(mumlar, columns=["Open", "High", "Low", "Close"], index=pd.bdate_range(bas, periods=len(mumlar))).astype(float)
    x["Volume"] = 1.0
    return x


def _r(gun="2026-01-05", **k):
    return dict(dict(veri_gunu=gun, sembol="AAA.IS", fiyat="100", durum="plan", giris="95", zarar_kes="90", hedef="110", surum=D.SURUM), **k)


ILK, DUZ = (100, 101, 99, 100), (100, 101, 99, 100)


def test_hedef_zarar_ve_giris_gunu():
    gir = (97, 98, 94, 96)
    z = D.sonuc(_r(), _d([ILK, gir, (100, 111, 99, 110)]))
    assert z["durum"] == "hedef" and 2.5 < z["R"] < 3 and z["bitis"] == pd.Timestamp("2026-01-07")
    assert D.sonuc(_r(), _d([ILK, gir, (96, 111, 89, 100)]))["durum"] == "zarar_kes"        # aynı gün ikisi: zarar kes
    assert D.sonuc(_r(), _d([ILK, (97, 111, 94, 96)]))["durum"] == "acik"                   # giriş gününde hedef sayılmaz
    b = D.sonuc(_r(), _d([ILK, gir, (85, 86, 84, 85)]))
    assert b["durum"] == "zarar_kes" and b["R"] < -1.9                                      # boşlukta açılıştan çıkılır
    assert D.sonuc(_r(), _d([ILK, (88, 92, 87, 91)]))["durum"] == "gecersiz"


def test_bekleme_ve_sure():
    assert D.sonuc(_r(), _d([ILK] + [DUZ] * 9))["durum"] == "bekliyor"
    assert D.sonuc(_r(), _d([ILK] + [DUZ] * 10))["durum"] == "girilmedi"
    ic = (96, 98, 94, 97)
    assert D.sonuc(_r(), _d([ILK] + [ic] * 9))["durum"] == "acik"
    z = D.sonuc(_r(), _d([ILK] + [ic] * 10))
    assert z["durum"] == "sure" and z["net"] == pytest.approx(97 / 95 - 1, abs=0.01)


def test_bedelsiz_sonrasi_ayni_sonuc():
    d = _d([ILK, (97, 98, 94, 96), (100, 111, 99, 110)]) * 10
    r = _r(fiyat="1000", giris="950", zarar_kes="900", hedef="1100")
    a, b = D.sonuc(r, d), D.sonuc(r, d / 2)
    assert a["durum"] == b["durum"] == "hedef" and a["R"] == pytest.approx(b["R"], abs=0.1)


def test_karne_bagimsiz_sayim_ve_hukum():
    d = _d([ILK, DUZ, (97, 98, 94, 96), (100, 111, 99, 110)] + [DUZ] * 3)
    rows = [_r(f"2026-01-0{g}") for g in (5, 6, 7)] + [_r("2026-01-08", fiyat="110")]
    k = D.karne_hesapla(rows, {"AAA.IS": d}, d)
    assert k["sonuclanan"] == 1 and k["sayim"]["cakisan"] == 2 and k["sayim"]["bekliyor"] == 1
    assert k["hukum"] is None and "en az 30" in k["metin"]                                  # az veriyle hüküm yok


def test_defter_yalniz_ekler(tmp_path):
    f = tmp_path / "d.csv"
    r = {k: "" for k in D.ALAN} | _r()
    assert D.yaz([r], f) == 1
    once = f.read_bytes()
    assert D.yaz([r], f) == 0 and f.read_bytes() == once
    assert D.yaz([dict(r, veri_gunu="2026-01-06")], f) == 1 and f.read_bytes().startswith(once)


def test_taze_veri_eski_gunlu_hisseyi_almaz(monkeypatch):
    monkeypatch.setattr(M, "bist50", lambda: ["AAA.IS", "BBB.IS", "CCC.IS"])
    monkeypatch.setattr(D, "eski_uyeler", lambda simdi=None: [])

    def cek(s):
        x = _d([ILK] * (4 if s == "BBB.IS" else 5))
        return None if s == "CCC.IS" else x.assign(**{"Adj Close": x["Close"] / 2})
    v = D.taze_veri(pd.Timestamp("2026-02-01 20:00"), cek)
    assert set(v) == {"XU100.IS", "AAA.IS"}
    assert v["AAA.IS"][0]["Close"].iloc[-1] == 100 and v["AAA.IS"][1]["Close"].iloc[-1] == 50


def test_veri_yoksa_hicbir_defter_yazilmaz(tmp_path, monkeypatch):
    monkeypatch.setattr(KVD, "yaz", lambda *a: pytest.fail("yazmamalı"))
    KVD.main([], veri={})
    assert D.calis({}, tmp_path / "d.csv", tmp_path / "k.json", yazdir=lambda *_: None) is None
    assert not list(tmp_path.iterdir())


def test_sayim_ozeti_ve_kanit_metni(tmp_path, monkeypatch):
    import json

    import analist_yorum as Y
    from olcum import analist_sayim as A
    z = A.ozet(["hedef", "zarar_kes", "zarar_kes", "sure", "girilmedi", "gecersiz"])
    assert z == {"n": 4, "hedef": 0.25, "zarar_kes": 0.5, "sure": 0.25}
    f = tmp_path / "s.json"
    monkeypatch.setattr(Y, "SAYIM", f)
    assert Y.tutma() is None                                       # dosya yoksa rakam uydurulmaz
    f.write_text(json.dumps({"ilk": "2025-12-05", "son": "2026-11-23", "plan": z, "rastgele": dict(z, hedef=0.3)}), encoding="utf-8")
    assert "%25 önce hedefe, %50 önce zarar kese" in Y.tutma() and "rastgeleden iyi değil" in Y.tutma()


def test_o_gunku_fiyat_olcegi():
    from olcum.analist_sayim import o_gunku
    h = _d([ILK] * 5)
    x = o_gunku(h, h.assign(**{k: h[k] / 2 for k in ("Open", "High", "Low", "Close")}), h.index[2])
    assert len(x) == 3 and x["Close"].iloc[-1] == 100 and x["High"].iloc[-1] == 101


def test_endeksten_cikan_hissenin_acik_kaydi_karnede_kalir(tmp_path, monkeypatch):
    """Listeden düşen hisse yeni kayıt almaz ama sonucu yine sayılır; yoksa karne olduğundan iyi görünür (28.12.2026)."""
    f = tmp_path / "d.csv"
    f.write_text("kayit,veri_gunu,sembol\nx,2027-01-05,AAA.IS\nx,2026-06-01,ESKI.IS\nx,2027-01-05,BBB.IS\n", encoding="utf-8-sig")
    monkeypatch.setattr(M, "bist50", lambda: [])
    assert D.eski_uyeler("2027-01-20", (f,)) == []                               # liste okunamazsa kimse "çıktı" sayılmaz
    monkeypatch.setattr(M, "bist50", lambda: ["AAA.IS"])
    assert D.eski_uyeler("2027-01-20", (f,)) == ["BBB.IS"]                       # ESKI 60 günden eski, AAA hâlâ üye
    monkeypatch.setattr(D, "eski_uyeler", lambda simdi=None: ["BBB.IS"])
    istenen = []
    D.taze_veri(pd.Timestamp("2027-01-20 20:00"), lambda s: istenen.append(s))
    assert set(istenen) == {"XU100.IS", "AAA.IS", "BBB.IS"}
