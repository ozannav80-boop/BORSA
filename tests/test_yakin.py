"""Şarta en yakın hisseler: sayfa ve Telegram aynı satırları okur, planlar Teknik'inkiyle aynıdır, UZAK DUR tabloya giremez."""
import json

import pytest

import bildirim
from kurum import liste, yakin
from test_kurum_tutarlilik import coz, seri


@pytest.fixture(scope="module")
def analizler():
    l = []
    for t in ("yukselen", "yatay", "oynak", "dusen"):
        for n in range(1, 8):
            a = coz(seri(t, tohum=n), guc=80.)
            if a["gecerli"]:
                l.append({**a, "sembol": f"T{len(l):02d}.IS"})
    return l


@pytest.fixture(scope="module")
def d(analizler):
    return liste.derle(analizler)


def test_satirlar_motorun_planiyla_ayni(analizler, d):
    pl = {a["sembol"].removesuffix(".IS"): a for a in analizler}
    s = yakin.satirlar(d)
    assert len(s) >= 3
    for q in s:
        a = pl[q["kod"]]
        assert a["karar"]["karar"] != "UZAK DUR"
        p = [p for p in a["anlam"]["planlar"] if (p["giris_ust"], p["stop"], p["h1"], p["h2"]) == (q["ust"], q["stop"], q["h1"], q["h2"])]
        assert p and (p[0]["yakin"] or q["geldi"])
        if not q["geldi"]:
            assert q["uzak"] == pytest.approx(p[0]["tetik"] / a["fiyat"] - 1, abs=1e-4)
            assert abs(q["uzak"]) == pytest.approx(min(abs(z["uzaklik"]) for z in a["anlam"]["planlar"] if z["yakin"]), abs=1e-4)      # en yakını
        assert bool(q["eksik"]) == (not q["geldi"] and a["karar"]["neden"] != yakin.YALNIZ_SART)
    k = [(not q["geldi"], bool(q["eksik"]), abs(q["uzak"])) for q in s]
    assert k == sorted(k)


def test_uzak_dur_ve_uzak_plan_girmez():
    p = dict(kod="cekilme", ad="Geri çekilme", tetik=10., ust=10.2, stop=9.5, h1=11., h2=12., uzak=-.02, yakin=True, orada=False, geldi=False)
    z = lambda k, et, **e: dict(sembol=k + ".IS", fiyat=10.2, etiket=et, neden=yakin.YALNIZ_SART, planlar=[{**p, **e}])
    s = yakin.satirlar(dict(kararlar=[z("A", "UZAK DUR"), z("B", "BEKLE", yakin=False), z("C", "BEKLE"), z("D", "GÖZLEM", geldi=True)]))
    assert [q["kod"] for q in s] == ["D", "C"] and yakin.satirlar(None) == []


def test_liste_denetimi_yalniz_piyasa_alanlarini_gecirir(analizler, d):
    izin = {a["sembol"] for a in analizler}
    assert liste.denetle(d, izin) == []
    kotu = json.loads(json.dumps(d))
    next(z for z in kotu["kararlar"] if z["planlar"])["planlar"][0]["lot"] = 58
    assert "karar: beklenmeyen alan" in liste.denetle(kotu, izin)


def test_mesajda_uyari_ve_ayni_fiyatlar_var(d):
    from kurum.bicim import f
    m = yakin.mesaj(d)
    assert "geçmiş sınavı geçemedi" in m and m.endswith("Yatırım tavsiyesi değildir.") and "**" not in m and len(m) < 4096
    for q in yakin.satirlar(d):
        assert f"{q['kod']} {f(q['fiyat'])}" in m and f"stop {f(q['stop'])}" in m


def test_tablo_gunde_bir_kez_ve_yalniz_o_gunun_listesiyle(d, tmp_path):
    giden, durum = [], tmp_path / "t.json"
    ayar = dict(gonder=False, tablo=True, sohbet_no="1", takip_ek=[])
    g = lambda **k: bildirim.tablo_adimi(yazdir=lambda m: None, gonder_fn=lambda m: (giden.append(m) or True, ""), liste=d, durum=durum, engel="", **{"ayar": ayar, **k})
    assert not g(veri_gunu="1999-01-01") and not g(ayar={**ayar, "tablo": False}) and giden == []
    assert g(veri_gunu=d["tarih"]) and not g(veri_gunu=d["tarih"]) and len(giden) == 1      # olay bildirimleri kapalıyken de gider, ikinci kez gitmez
    assert g(zorla=True) and len(giden) == 2


def test_anahtar_yoksa_gonderilmez_ve_cokmez(d, tmp_path, monkeypatch):
    monkeypatch.setattr(bildirim, "ANAHTAR", tmp_path / "yok.txt")
    monkeypatch.setattr(bildirim, "gonderim_engeli", lambda ayar: "anahtar dosyası yok ya da boş")
    yazi = []
    assert not bildirim.tablo_adimi(d["tarih"], yazi.append, gonder_fn=lambda m: pytest.fail("gönderilmemeli"), ayar=dict(tablo=True), liste=d, durum=tmp_path / "t.json")
    assert "gönderilmedi" in yazi[0] and not (tmp_path / "t.json").exists()

def test_seansta_plan_dunku_fiyat_bugunkudur():
    """28.12.2026: kutu gün boyu dünkü fiyatı gösteriyordu. TOASO 292,50'yi gün içinde geçip altına döndü."""
    from datetime import date, datetime
    p = dict(kod="yukari", ad="Kırılım", tetik=292.5, ust=296.5, stop=282.25, h1=305.25, h2=322.5, uzak=.0209, yakin=True, orada=False, geldi=False)
    d = dict(tarih="2026-12-25", kararlar=[dict(sembol="TOASO.IS", fiyat=286.5, etiket="BEKLE", neden="x", planlar=[p])])
    l = yakin.satirlar(d)
    c = lambda **k: lambda s: dict(dict(gun=date(2026, 12, 28), an=1, saat="13:00", Open=287., High=293., Low=285., Close=291.5), **k)
    q = yakin.bugunku(l, d["tarih"], c())[0]
    assert (q["hal"], q["fiyat"], q["tetik"], q["stop"]) == ("geri", 291.5, 292.5, 282.25) and yakin.durum(q) == "geçti, altına döndü" and q["uzak"] == pytest.approx(292.5 / 291.5 - 1)
    assert yakin.bugunku(l, d["tarih"], c(Close=293.))[0]["hal"] == "gecti" and yakin.durum(yakin.bugunku(l, d["tarih"], c(High=291.))[0]).startswith("şarta %")
    assert "saat 13:00" in yakin.saat_notu([q], d["tarih"]) and "25.12" in yakin.saat_notu([q], d["tarih"])
    for oku in (lambda s: None, c(gun=date(2026, 12, 25)), lambda s: 1 / 0):       # yeni gün yoksa ya da veri gelmezse satır olduğu gibi kalır
        assert yakin.bugunku(l, d["tarih"], oku) == l and yakin.saat_notu(l, d["tarih"]) == ""
    for an, var in ((datetime(2026, 12, 28, 9, 59), False), (datetime(2026, 12, 28, 10, 0), True), (datetime(2026, 12, 27, 12, 0), False), (datetime(2026, 12, 25, 20, 0), False)):
        assert yakin.yeni_gun_var(d, an) is var
    assert not yakin.yeni_gun_var({**d, "canli": "13:00"}, datetime(2026, 12, 28, 13, 0)) and not yakin.yeni_gun_var(None, datetime(2026, 12, 28, 13, 0))


def test_plan_halinin_butun_durumlari():
    from kurum.anlam import plan_hali as h
    assert [h("yukari", 10, 9, 9.5, u, 9.2, s) for u, s in ((9.9, 9.8), (10.2, 10.1), (10.2, 9.9))] == ["bekliyor", "gecti", "geri"]
    assert [h("cekilme", 10, 9, 10.5, 10.6, a, s) for a, s in ((10.1, 10.3), (9.9, 10.2), (9.9, 9.95), (8.8, 8.9))] == ["bekliyor", "indi", "indi", "bozuldu"]
    assert h("yakin", 10, 9, 10.05, 10.6, 9.9, 10.2) == "ustunde"
