"""Kanıt şeridi (kanit.py) testleri (ağ yok)."""
import kanit
import trader as T
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

KAYIT = {"gecti": True, "ilk_n": 5,
         "son": {"tarih": "2026-12-10", "liste": [{"sembol": f"H{i}.IS", "puan": 90 - i} for i in range(1, 21)]}}


def test_siralama_satiri():
    s = kanit.siralama_satiri("H3.IS", KAYIT)
    assert s["kanit"] == "tuttu" and s["renk"] == "poz" and "20 hisse içinde 3." in s["durum"]
    s = kanit.siralama_satiri("H12.IS", KAYIT)
    assert s["renk"] == "ai" and "ilk 5'te değil" in s["durum"]
    assert kanit.siralama_satiri("AAPL", KAYIT) is None                    # ABD: sıralama yok
    assert "listesinde yok" in kanit.siralama_satiri("YOK.IS", KAYIT)["durum"]
    s = kanit.siralama_satiri("H1.IS", {**KAYIT, "gecti": False})
    assert s["kanit"] == "tutmadi" and s["renk"] == "ai"                    # geçmeyen kural yeşil olmaz


def test_motor_ve_siralama_duzeni():
    mk = {"kisa": {"sinyal": "BEKLE", "guvenilir": False}, "uzun": {"sinyal": "BEKLE", "guvenilir": False}}
    d = gostergeler(sabit_ohlcv(n=500))
    sat = kanit.kanit_seridi("H2.IS", d, mk, True, KAYIT, ist={})
    kan = [s["kanit"] for s in sat]
    assert kan == sorted(kan, key=lambda k: {"tuttu": 0, "tutmadi": 1, "olculmedi": 2}[k])   # tutanlar önce
    m = next(s for s in sat if s["ad"] == "İstatistik motoru")
    assert m["kanit"] == "tutmadi" and m["renk"] == "ai"


def test_uyari_satiri_yalnizca_kanitli_olaylar():
    d = gostergeler(sabit_ohlcv(n=500))
    assert kanit.uyari_satiri(d, ist={}) is None                            # kanıtlı olay yoksa satır yok
    ist = {k: {"kanitli": False} for k in T.YENI_OLAYLAR}
    ist["geritest_asagi"] = {"kanitli": True, "yon": -1}
    s = kanit.uyari_satiri(d, ist)
    assert s and s["kanit"] == "tuttu" and s["renk"] in ("ai", "neg")
