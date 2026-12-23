"""Uzun vade ve aylık sıralama bölümü (22.12.2026, kullanıcı onayı): Teknik ile aynı ölçek, alım yeri vermez; eski Özet kapalı ama eksiksiz."""
import re
from pathlib import Path

import pytest

from kurum import kiyas, uzun
from kurum.bicim import f
from kurum.cumle import sayi
from test_kurum_tutarlilik import coz, seri

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def analizler():
    return [coz(seri(t, tohum=n), guc=g) for t in ("yukselen", "dusen", "yatay", "oynak") for n in range(1, 6) for g in (20., 80.)]


def test_ham_fiyattan_ayni_ve_teknikle_celismez(analizler):
    n, evre = 0, set()
    for a in analizler:
        m = " ".join(uzun.satirlar(a))
        assert not [q for q in a.get("cumle_hatasi", []) if "hafta" in q["cumle"] or "bir yılın" in q["cumle"]]
        if not m:
            continue
        n += 1
        x, u = a["x"], uzun.oku(a)
        evre.add(u["evre"])
        hf = x["Close"].groupby(x.index.to_period("W-FRI")).last()
        hf = hf if x.index[-1].weekday() == 4 else hf.iloc[:-1]
        assert u["ort"] == pytest.approx(hf.iloc[-30:].mean()) and u["kapanis"] == pytest.approx(hf.iloc[-1])
        z, dp = (sayi(q) for q in re.search(r"zirvesi ([\d.,]+) .*dibi ([\d.,]+) ", m).groups())
        assert z == pytest.approx(x["High"].tail(252).max(), rel=.003) and dp == pytest.approx(x["Low"].tail(252).min(), rel=.003)
        assert not re.search(r"alım yeri|\bal\b|stop|hedef|yükseliş güçlenir", m)          # karar ve plan yalnız Teknik'te
        if u["evre"] == 2 and a["karar"]["karar"] == "UZAK DUR":
            assert "Teknik esastır" in m
    assert n >= 20 and {2, 4} <= evre


def test_aylik_sira_bugun_sayfasiyla_ayni_ve_kaniti_yazar():
    import bugun as B
    import pandas as pd
    g = dict(liste=["KCHOL.IS", "TUPRS.IS"], tarih=pd.Timestamp("2026-12-22"), kesin=False, degisim=pd.Timestamp("2026-12-31"))
    var, yok = uzun.sira_metni("TUPRS.IS", g), uzun.sira_metni("AKBNK.IS", g)
    assert "2. sıra" in var[0] and "şimdi işlem yapma" in var[0] and B.ILK5_KANIT in var[1] and "listesinde değil" in yok[0] and "KCHOL, TUPRS" in yok[0]
    assert uzun.sira_metni("TUPRS.IS", None) == []


def test_eski_ozet_yok_ve_yeni_ekran_acikta():
    m = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    g = m[m.index('if daha == "Özet":'):m.index('elif daha == "Temel":')]
    assert "eski_ozet" not in m and g.index("if yeni_motor:") < g.index("kurum_teknik(") < g.index("flas_haberler(") < g.index("ozet_ekrani(") and g.count("ozet_ekrani(") == 1      # yalnız dövizde ve endekste: yeni motor orayı kapsamıyor
    e = (KOK / "kurum" / "ekran.py").read_text(encoding="utf-8")
    assert "uzun.satirlar(a)" in e and "uzun.sira_metni(" in e
    import inspect
    assert "eski motor" not in inspect.getsource(kiyas).lower() and f(1.5) == "1,50"
