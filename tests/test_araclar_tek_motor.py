"""Araçlar (VİOP, Risk, Tarayıcı) hisse sayfasındaki Teknik'le aynı motoru okur; önceki motorun planı ekrana dönemez (24.12.2026, kullanıcı isteği)."""
import ast
import json
from pathlib import Path

import pandas as pd
import pytest

import hisse_analiz as ha
from kurum import liste, temel_veri
from test_kurum_tutarlilik import coz, seri

KOK = Path(__file__).resolve().parents[1]
KAYNAK = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")


def govde(ad: str) -> str:
    n = next(z for z in ast.parse(KAYNAK).body if isinstance(z, ast.FunctionDef) and z.name == ad)
    return ast.get_source_segment(KAYNAK, n)


@pytest.mark.parametrize("ad", ["viop_goster", "risk_goster", "bist50_tarayici"])
def test_araclar_onceki_motoru_cagirmaz(ad):
    g = govde(ad)
    for yasak in ("islem_plani_onbellek", "_kisa_kart", "tam_tarama", "karar_dili", "aciga_satis", "SHORT"):
        assert yasak not in g, f"{ad} önceki motoru çağırıyor: {yasak}"
    assert ("b50_tara_dugmesi" if ad == "bist50_tarayici" else "kurum_nesne") in g
    assert "_kl.hesapla(canli_oku=True)" in govde("b50_tara_dugmesi")


def test_uzak_durda_araclara_plan_gitmez():
    n = 0
    for t in ("dusen", "yukselen"):
        for tohum in range(1, 7):
            a = coz(seri(t, tohum=tohum), guc=20.)
            if a["karar"]["karar"] == "UZAK DUR":
                n += 1
                assert a["anlam"]["planlar"] == []
    assert n >= 3 and 'a["anlam"]["planlar"]' in govde("_teknik_karari")


def test_tarama_dosyaya_yazmaz(tmp_path, monkeypatch):
    """Düğme listeyi yalnız ekranda yeniler; dosyayı akşam görevi yazar."""
    a = coz(seri("yukselen", tohum=1), guc=80.)
    monkeypatch.setattr(liste, "DOSYA", tmp_path / "x.json")
    d = liste.derle([a])
    assert d["kararlar"] and not (tmp_path / "x.json").exists()
    liste.yaz([a], tmp_path / "y.json")
    assert json.loads((tmp_path / "y.json").read_text(encoding="utf-8"))["kararlar"] == json.loads(json.dumps(d["kararlar"]))
    assert liste.derle([]) == {}


def _tablo(satir: dict, gunler) -> pd.DataFrame:
    return pd.DataFrame(satir, index=pd.to_datetime(gunler)).T


CEYREK = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def test_favok_faaliyet_kari_arti_amortisman():
    """Yahoo'nun hazır rakamı TCELL marjını %17 gösteriyordu, şirketin açıkladığı %41,9."""
    y = _tablo({"Operating Income": [30.], "Reconciled Depreciation": [62.], "Total Revenue": [218.]}, ["2024-12-31"])
    q = _tablo({"Operating Income": [10., 11, 12, 13], "Reconciled Depreciation": [20., 20, 20, 20], "Total Revenue": [70., 72, 74, 76]}, CEYREK)
    f = temel_veri.favok_hesapla(q, y)
    assert f == dict(favok=126., gelir=292., kaynak="son dört çeyrek")
    eksik = temel_veri.favok_hesapla(q.drop(columns=q.columns[1]), y, son12_gelir=300.)        # aradan çeyrek eksik: marj × son 12 ay satışı
    assert eksik["favok"] == pytest.approx((30 + 32 + 33) / 220 * 300) and "3 çeyreğin" in eksik["kaynak"]
    assert temel_veri.favok_hesapla(None, y)["favok"] == 92. and temel_veri.favok_hesapla(None, None) is None
    birikimli = _tablo({"Operating Income": [30., 5, 10, 15], "Reconciled Depreciation": [62., 15, 30, 45], "Total Revenue": [218., 50, 110, 170]}, ["2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30"])
    assert temel_veri.favok_hesapla(birikimli, y)["kaynak"] == "2024 yılı"                     # birikimli tablo toplanmaz


def test_firma_degeri_yalniz_ayni_parada():
    q = _tablo({"Operating Income": [1.] * 4, "Reconciled Depreciation": [1.] * 4, "Total Revenue": [10.] * 4}, CEYREK)
    b = _tablo({"Total Debt": [30.], "Cash And Cash Equivalents": [10.]}, CEYREK[-1:])
    for para, fd in (("TRY", 120.), (None, 120.), ("USD", None)):
        o = dict(para="TRY", tablo_para=para, piyasa_degeri=100., favok=99., favok_marj=.9, borc=1., nakit=1., fd=5., fd_favok=5., gelir=40.)
        temel_veri.tablodan(o, q, None, b)
        assert o["favok"] == 8. and o["borc"] == 30. and o["fd"] == fd and o["fd_favok"] == (fd and fd / 8) and o["favok_ozet"] == 99.


def test_temel_arac_para_birimlerini_karistirmaz():
    """THYAO 24.12.2026: fiyat TL, tablo USD; "nakit akışı değeri 3,55 TL, fiyata göre %-99" yazıyordu."""
    g = ["2025-12-31", "2024-12-31"]
    v = dict(fin=_tablo({"Total Revenue": [24., 22], "Operating Income": [2.3, 2], "Reconciled Depreciation": [2.4, 2], "EBITDA": [6., 6], "Net Income": [3., 3]}, g),
             bs=_tablo({"Total Debt": [17.8, 14], "Cash And Cash Equivalents": [2., 2], "Net Debt": [.6, 1]}, g), cf=None,
             info=dict(currency="TRY", financialCurrency="USD", marketCap=467., totalRevenue=27.7, priceToBook=20., enterpriseToEbitda=229., totalDebt=20., totalCash=6.))
    m = ha.temel(v)
    assert m["ev_ebitda"] is None and m["pb"] is None and "USD" in ha.para_notu(v["info"])
    assert m["nd_ebitda"] == pytest.approx(15.8 / 4.7)                                         # yazılan borç ile oran aynı tanımdan (kiralama dahil)
    ayni = ha.temel({**v, "info": {**v["info"], "financialCurrency": "TRY"}})
    assert ayni["ev_ebitda"] == pytest.approx((467 + 20 - 6) / (4.7 / 24 * 27.7)) and ayni["pb"] == 20. and ha.para_notu({**v["info"], "financialCurrency": "TRY"}) is None
    assert "para_uyusmaz" in govde("a2_dcf_girdi") and "para_uyusmaz" in govde("degerleme_goster") and "para_uyusmaz" in govde("a2_peer_deger")


def test_turkce_kucuk_harf():
    d: dict = {}
    exec(govde("_kucuk"), d)
    assert d["_kucuk"]("ŞİMDİ ALINABİLİR") == "şimdi alınabilir" and "_ip.DURUM_AD[d].lower()" not in KAYNAK
