"""Sıralama aracındaki erken satış paragrafı: JSON'daki sonuca göre doğru hüküm, Türkçe sayı biçimi."""
import json
import re
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent.parent


def _fonksiyonlar():
    src = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8")
    parca = re.search(r"def _yz.*?\n\n\ndef erken_satis_goster", src, re.S).group(0).rsplit("def erken_satis_goster", 1)[0]
    g = {"np": np}
    exec(parca, g)
    return g["erken_satis_metni"]


def _ornek(gecti):
    z = {"fark": -0.0103, "fark_alt": -0.02, "fark_ust": -0.0007, "dusus_tut": -0.19, "dusus_erken": -0.151,
         "satis_orani": 0.57, "kalan_ort": 0.017}
    return {"gecti": gecti, "evren": {"A": {"ozet": {"dogrulama": z}}, "B": {"ozet": {"dogrulama": z, "son_sinav": z}}}}


def test_gecmedi_metni():
    f = _fonksiyonlar()
    m = f(_ornek(False))
    assert "Ölçüldü: hayır" in m and "ay sonuna kadar tutulur" in m and "%-1,03" in m and "%-19,0 → %-15,1" in m
    assert f(None) is None


def test_gecti_metni():
    m = _fonksiyonlar()(_ornek(True))
    assert "iyileştirdi" in m and "hayır" not in m


def test_gercek_sonuc_dosyasi():
    f = KOK / "olcum" / "sonuclar" / "erken_satis.json"
    if f.exists():
        es = json.loads(f.read_text(encoding="utf-8"))
        assert _fonksiyonlar()(es)
