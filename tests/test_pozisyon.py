"""26.12.2026, kullanıcı onayı ("İkisini de yap"): Teknik'teki adet açık işlemleri görür, kayıp freni hisse sayfasındadır. Karar ve fiyatlar değişmez."""
import copy
import math

import pandas as pd
import pytest

import arama
from kurum import cumle, islem_plani, pozisyon, yorum
from kurum.pazar import fiyat_adimi, net_getiri
from risk import gunluk as GN
from test_kurum_tutarlilik import coz, seri

KOLON = "tarih,sembol,yon,giris,stop,hedef,adet,cikis_tarihi,cikis,hata_etiketi,not"


def gunluk(tmp_path, *satir):
    p = tmp_path / "g.csv"
    p.write_text("\n".join([KOLON, *satir]), encoding="utf-8")
    return GN.oku(p)


def ac(sembol="X", giris=10.0, stop=9.0, lot=100.0, yon=1):
    return dict(sembol=sembol, giris=giris, stop=stop, lot=lot, yon=yon)


@pytest.fixture(scope="module")
def planli():
    l = [coz(seri(t, tohum=k), guc=80.) for t in ("yukselen", "oynak") for k in range(1, 9)]
    l = [a for a in l if a["gecerli"] and any(p["lot"] for p in a["anlam"]["planlar"])]
    assert len(l) >= 4
    return l


def kopya(a, sembol="THYAO.IS"):
    b = copy.deepcopy(a)
    b["sembol"] = sembol
    return b


def kayip(p, lot):
    """Bağımsız hesap: en geç girişten alıp stopta satınca masraf dahil kayıp."""
    g, zk = p["giris_ust"], p["stop"]
    return lot * ((g + fiyat_adimi(g)) * 1.0015 - (zk - fiyat_adimi(zk)) * .9985)


# ---------------------------------------------------------------- günlüğü okuma
def test_turkce_tarih_ve_virgullu_fiyat_dogru_okunur(tmp_path):
    """05.12.2026 pandas'ta 12 Mayıs oluyordu, "10,5" ise hiç okunmuyordu: fren ve açık işlem sessizce atlanırdı."""
    g = gunluk(tmp_path, '01.12.2026,THYAO,long,"10,5","9,5",,100,05.12.2026,"9,5",,', '01.12.2026,AKBNK,long,"1.250,50",1200,,10,,,,', "2026-12-01,TUPRS,short,10,11,,5,2026-12-04,12,,")
    assert g["cikis_tarih"].tolist()[0] == "2026-12-05" and g["cikis_tarih"].tolist()[2] == "2026-12-04"
    assert g["giris"].tolist() == [10.5, 1250.5, 10.0] and GN.r_carpani(g).iloc[0] == pytest.approx(-1)
    assert GN.acik_islemler(g) == [ac("AKBNK", 1250.5, 1200.0, 10.0)]
    assert GN.koruma(g, "2026-12-05")["bugun_R"] == pytest.approx(-1)


def test_acik_islemde_eksik_alan_none_olur(tmp_path):
    g = gunluk(tmp_path, "01.12.2026,THYAO,long,300,,,10,,,,", ",,,,,,,,,,")
    assert GN.acik_islemler(g) == [ac("THYAO", 300.0, None, 10.0)]
    assert GN.acik_islemler(None) == [] and GN.acik_islemler(pd.DataFrame(columns=GN.KOLON)) == []


# ---------------------------------------------------------------- fren
def test_fren_asamalari(tmp_path):
    z = lambda gun, cikis: f"01.11.2026,X,long,10,9,,1,{gun},{cikis},,"
    uc = gunluk(tmp_path, z("03.12.2026", 9.5), z("04.12.2026", 9.5), z("05.12.2026", 9.5))
    assert GN.fren(uc, "2026-12-05")["durum"] == "dur" and "3 işlemin üst üste" in GN.fren(uc, "2026-12-05")["neden"]
    assert GN.fren(uc, "2026-12-07")["durum"] == "yarim"                          # kural: o gün dur, sonraki işlemde yarım
    assert GN.fren(gunluk(tmp_path, z("03.12.2026", 9.5), z("04.12.2026", 9.5), z("05.12.2026", 9.5), z("08.12.2026", 11)), "2026-12-09")["durum"] is None
    iki = gunluk(tmp_path, z("05.12.2026", 9), z("05.12.2026", 9))
    f = GN.fren(iki, "2026-12-05")
    assert f["durum"] == "dur" and "−2,0R" in f["neden"] and "bugün" in f["neden"]
    f = GN.fren(iki, "2026-12-08")
    assert f["durum"] == "yarim" and "05.12.2026" in f["neden"]
    assert GN.fren(gunluk(tmp_path, z("04.12.2026", 9.5), z("05.12.2026", 9.5)), "2026-12-05")["durum"] is None
    assert GN.fren(None)["durum"] is None and GN.fren(pd.DataFrame(columns=GN.KOLON))["durum"] is None


def test_fren_metni():
    assert pozisyon.fren_metni(None) == "" == pozisyon.fren_metni({"durum": None, "neden": None})
    d, y = (pozisyon.fren_metni({"durum": q, "neden": "son 3 işlemin üst üste zararla kapandı"}) for q in ("dur", "yarim"))
    assert d.startswith("Son 3") and "bugün yeni işlem yok" in d and "bugün yeni işlem yok" not in y and "yarıya" in y


# ---------------------------------------------------------------- adet
def test_acik_islem_yoksa_hicbir_sey_degismez(planli):
    for a in planli:
        b = pozisyon.uygula(kopya(a), [], {"durum": None})
        for p, q in zip(a["anlam"]["planlar"], b["anlam"]["planlar"]):
            assert p == q and pozisyon.lot_eki(q) == ""
        assert "açık işlem yok" in pozisyon.ozet(b) and "Kayıp freni kapalı" in pozisyon.ozet(b)


def test_toplam_risk_yuzde_dordu_asmaz(planli):
    kucuk = 0
    for a in planli:
        for acik in (0, 2500, 3400, 3900, 4000, 9000):
            b = pozisyon.uygula(kopya(a), [ac("X1", 10., 9., float(acik))] if acik else [], None, lambda s: s + ".IS")
            for p, q in zip(a["anlam"]["planlar"], b["anlam"]["planlar"]):
                assert {k: v for k, v in p.items() if k not in ("lot", "en_cok_kayip")} == {k: v for k, v in q.items() if k not in ("lot", "en_cok_kayip", "lot_tam", "lot_neden")}
                k = kayip(q, q["lot"])
                assert q["en_cok_kayip"] == pytest.approx(k, abs=.01) and q["lot"] <= p["lot"]
                assert k <= max(0, 4000 - acik) + .01 and q["lot"] == min(p["lot"], math.floor(max(0, 4000 - acik) / kayip(q, 1) + 1e-9))
                if q["lot"] < p["lot"]:
                    kucuk += 1
                    assert "%4" in pozisyon.lot_eki(q)
            assert (a["karar"], a["senaryo"]["asagi"]) == (b["karar"], b["senaryo"]["asagi"])
    assert kucuk >= 5


def test_sektor_siniri_ve_ayni_hisse(planli):
    a = planli[0]
    iki = [ac("PGSUS"), ac("tavhl")]                                               # kullanıcı kodu .IS'siz ve küçük harfle yazabilir
    b = pozisyon.uygula(kopya(a), iki, None, arama.coz)
    assert all(p["lot"] == 0 and "aynı sektörde (Havacılık/Ulaşım)" in pozisyon.lot_eki(p) for p in b["anlam"]["planlar"] if p.get("lot_tam"))
    assert any(p.get("lot_tam") for p in b["anlam"]["planlar"])
    assert pozisyon.uygula(kopya(a), iki[:1], None, arama.coz)["anlam"]["planlar"][0]["lot"] == a["anlam"]["planlar"][0]["lot"]
    dolu = pozisyon.uygula(kopya(a), [ac("THYAO", 100., 99.9, 200.)], None, arama.coz)          # 20.000 TL: tek hisse sınırı dolu
    assert all(p["lot"] == 0 and "bu varlıkta zaten" in p["lot_neden"] for p in dolu["anlam"]["planlar"] if p.get("lot_tam"))


def test_fren_adedi_keser(planli):
    for a in planli:
        dur, yarim = (pozisyon.uygula(kopya(a), [], {"durum": d, "neden": "x"}) for d in ("dur", "yarim"))
        for p, d, q in zip(a["anlam"]["planlar"], dur["anlam"]["planlar"], yarim["anlam"]["planlar"]):
            if p["lot"]:
                assert d["lot"] == 0 and "kayıp freni" in pozisyon.lot_eki(d)
                assert kayip(q, q["lot"]) <= 500.01 and q["lot"] == min(p["lot"], math.floor(500 / kayip(q, 1) + 1e-9))


def test_baska_para_kisa_pozisyon_ve_eksik_stop(planli):
    b = pozisyon.uygula(kopya(planli[0]), [ac("AAPL", 200., 100., 1000.), ac("GARAN", 10., None, 100.), ac("SISE", 10., 11., 100., -1), ac("ASELS", 10., 11., 500.)], None, arama.coz)
    z = b["pozisyon"]
    assert z["risk"] == pytest.approx(100) and z["diger"] == 1 and z["eksik"] == 1 and len(z["acik"]) == 3     # kâra çekilmiş stop 0, açığa satış ters yönden
    m = pozisyon.ozet(b)
    assert "3 açık işlemin var" in m and "gerçek riskin daha büyük" in m and "Başka para birimindeki 1" in m


# ---------------------------------------------------------------- metinler
def test_metinler_sinirli_adedi_yazar_ve_denetci_yanlisi_yakalar(planli):
    yakalanan = 0
    for a in planli:
        for acik, fren in (([], None), ([ac("X1.IS", 10., 9., 3500.)], None), ([], {"durum": "dur", "neden": "x"})):
            b = pozisyon.uygula(kopya(a), acik, fren)
            m = " ".join(q for _, l in islem_plani.adimlar(b) for q in l) + " " + " ".join(q["metin"] for q in yorum.ayrinti(b))
            assert not b.get("cumle_hatasi"), b.get("cumle_hatasi")
            for p in b["anlam"]["planlar"]:
                if p.get("lot_neden"):
                    assert p["lot_neden"] in m
            if fren:
                assert "En çok" not in m and " en çok 0" not in m
        # sınırsız adet, açık işlem doluyken yazılırsa denetçi atar
        p = next(q for q in a["anlam"]["planlar"] if q["lot"])
        if p["en_cok_kayip"] > 520:
            eski = next(q for q in " ".join(q for _, l in islem_plani.adimlar(kopya(a)) for q in l).split("**") if "En çok" in q)
            assert not [k for k in cumle.hatalar(eski, a) if k[0] == "plan adedi"]
            assert [k for k in cumle.hatalar(eski, pozisyon.uygula(kopya(a), [ac("X1.IS", 10., 9., 3500.)], None)) if k[0] == "plan adedi"]
            yakalanan += 1
    assert yakalanan >= 1


def test_kriptoda_kesirli_ve_dogru_dilde():
    from datetime import timedelta
    from kurum import motor, pazar
    d = seri("yukselen", tohum=1)
    d.index = pd.date_range(end="2026-12-21", periods=len(d))
    try:
        a = motor.analiz(d, None, None, {}, "BTC-USD", simdi=d.index[-1].to_pydatetime() + timedelta(days=1, hours=9), bist=False)
        assert a["gecerli"]
        b = pozisyon.uygula(copy.deepcopy(a), [ac("ETH-USD", 10., 9., 3700.), ac("THYAO", 10., 9., 9999.)], None, arama.coz)
        for p, q in zip(pozisyon._planlar(a), pozisyon._planlar(b)):
            assert q["en_cok_kayip"] <= 300.01 and (q["lot"] < p["lot"] or p["en_cok_kayip"] <= 300.01)
            assert " lot" not in pazar.uyarla(pozisyon.lot_eki(q))
        assert "dolar" in pozisyon.ozet(b) and " TL" not in pozisyon.ozet(b) and "Başka para birimindeki 1" in pozisyon.ozet(b)
    finally:
        pazar.ayarla("bist")


# ---------------------------------------------------------------- ekran bağlantısı
def test_kisisel_veri_ortak_onbellege_girmez():
    """_analiz bütün ziyaretçilere ortaktır: günlük ona parametre olarak verilemez, sonucu da değiştirilmeden sonra kopyaya uygulanır."""
    import ast
    from pathlib import Path
    kok = Path(__file__).resolve().parents[1]
    e = (kok / "kurum" / "ekran.py").read_text(encoding="utf-8")
    f = {n.name: ast.get_source_segment(e, n) for n in ast.parse(e).body if isinstance(n, ast.FunctionDef)}
    assert "hesap" not in f["_analiz"] and "pozisyon" not in f["_analiz"] and "kisisel(" in f["nesne"] and "kisisel(a, hesap)" in f["teknik_ekrani"]
    assert f["teknik_ekrani"].index("fren_metni") < f["teknik_ekrani"].index("st.badge")
    p = (kok / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    g = {n.name: n for n in ast.parse(p).body if isinstance(n, ast.FunctionDef)}
    assert not g["kisisel_hesap"].decorator_list and "_kisisel_hesap" in ast.get_source_segment(p, g["gunluk_goster"])
    assert "hesap=" in ast.get_source_segment(p, g["kurum_teknik"])
