"""Olasılık ekranı: geçmeyen model/kurallar yalnız HARİTA etiketiyle; İŞLEM YOK nedenleri; risk metni."""
import numpy as np

from olasilik import canli as C
from olasilik_ekran import harita_satirlari, risk_metni


def _kart(onayli=False, aralik_onayli=True, p=0.3):
    return {"onayli": onayli, "p": p, "taban": 0.34, "benzer_oran": 0.31, "hedef": 110.0, "stop": 90.0,
            "aralik": (95.0, 108.0), "aralik_onayli": aralik_onayli,
            "senaryo": ["110,00 TL üstünde kapanış", "90,00 TL altında kapanış"]}


def test_gecmeyen_olasilik_harita_etiketli():
    L = C.kart_metni(_kart(onayli=False))
    assert L[0].startswith("[HARİTA]") and "%30" in L[0] and "taban %34" in L[0]
    assert L[1].startswith("[ONAYLI]") and "95,00 TL – 108,00 TL" in L[1]
    assert all(s.startswith("[HARİTA]") for s in L[2:])          # senaryolar her zaman harita
    L2 = C.kart_metni(_kart(onayli=False, aralik_onayli=False))
    assert all(s.startswith("[HARİTA]") for s in L2)
    assert not any("al" == w.lower() or "sat" == w.lower() for s in L2 for w in s.split())


def test_fazla_aralik_satiri():
    k = _kart(onayli=False, aralik_onayli=False)
    k.update(fazla_aralik=(-0.052, 0.061), fazla_onayli=True)
    L = C.kart_metni(k)
    assert "[ONAYLI] 5 günde BIST100'e göre %80 olası fark aralığı: %−5,2 ile %+6,1 arası" in L
    assert L[-1].startswith("[HARİTA]")


def test_hata_karti():
    assert C.kart_metni({"hata": "x"}) == ["x"]
    assert "hata" in C.kart("A.IS", None, None, None)


def test_harita_satirlari():
    h = {"kurallar": {"H1": {"ad": "Kural 1", "karar": "GEÇMEDİ", "donem": {"dogrulama": {"n": 40, "ort_fazla": -0.0123}}},
                      "H2": {"ad": "Kural 2", "karar": "GEÇTİ", "donem": {}}}}
    s = harita_satirlari(h, aktif={"Kural 1"})
    assert len(s) == 1 and s[0][1] is True
    assert "geçmedi" in s[0][0] and "%−1,23" in s[0][0]
    assert harita_satirlari(None) == []


def test_risk_metni():
    assert risk_metni({"engel": "Toplam açık risk sınırı (%4) dolu"}).startswith("Yeni işlem yok")
    t = risk_metni({"engel": None, "lot": 50, "pozisyon_tl": 5000.0, "risk_tl": 500.0, "risk_orani": 0.005, "notlar": []})
    assert "50 lot" in t and "5.000,00 TL" in t and "%0,50" in t
