"""Temel analiz motoru (bilanco/): enflasyon, satın alma gücü kuralı, ölçüler, karne ve usta listeleri. Ağsız; örnek tablolar tests/veri/temel_ornek.json (26.12.2026)."""
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from bilanco import abd, deger as D, enflasyon as E, evren, gecmis as G, karne as K, olcu, sirket, tablo as T, usta

VERI = json.loads((Path(__file__).parent / "veri" / "temel_ornek.json").read_text(encoding="utf-8"))
YASAK = re.compile(r"\b(AL|SAT|satın al|kesin kazan|garanti|mutlaka)\b")


def al(k):
    return T.hazirla(T.oku(json.loads(json.dumps(VERI[k]))))


@pytest.fixture(scope="module")
def bim():
    return al("BIMAS")


@pytest.fixture(scope="module")
def nesneler():
    if len(evren.oku()["sirket"]) < 300:
        pytest.skip("temel liste yok")
    g = pd.Series([float(100 + i) for i in range(2800)], index=pd.bdate_range(end="2026-12-25", periods=2800))
    return {k: sirket.kur(k + ".IS", al(k), f, g / g.iloc[-1] * f, None) for k, f in (("BIMAS", 393.0), ("GARAN", 139.9), ("THYAO", 337.0))}


# ---------- enflasyon ----------
def test_tufe_tablosu_cozulur_ve_zincir_dogru():
    h = "<table><tr><td>11-2026</td><td>30.08</td><td>1.11</td></tr><tr><td class='x'> 10-2026 </td><td>29,77</td><td>2,58</td></tr></table>"
    assert E.coz(h) == {"2026-10": [29.77, 2.58], "2026-11": [30.08, 1.11]}
    a = E.oku()["aylar"]
    assert len(a) >= 263 and E.son_ay() >= (2026, 11)
    p = 1.0                                                                      # yıllık orandan kurulan zincir, aylık oranların çarpımıyla 21 yılda binde 1 içinde aynı
    for k in sorted(a)[1:]:
        p *= 1 + a[k][1] / 100
    s = E.son_ay()
    assert E.carpan((2005, 1), s) == pytest.approx(p, rel=1e-3) and E.yillik(2026, 9) == pytest.approx(.2973, abs=1e-6)
    assert E.i(2099, 1) == E.i(*s)                                                # açıklanmamış ay uydurulmaz: son açıklanan kullanılır


# ---------- satın alma gücü ----------
def test_enflasyon_muhasebesi_sirketin_kendi_rakamindan_anlasilir(bim):
    assert bim["endeksli"] and not al("THYAO")["endeksli"] and not al("GARAN")["endeksli"]
    z = bim["donem"][(2025, 9)]
    assert z["net"] / z["net_bilanco"] == pytest.approx(E.carpan((2025, 9), (2026, 9)), rel=2e-3)      # 14,60 / 11,25 = 1,297


def test_yil_sonu_tablosu_son_raporun_parasiyla_durur(bim):
    """2025 yılı kaynakta Eylül 2026 parasıyladır. Aralık 2025 parası sanılırsa yıllık gerçek büyüme %6 yerine %32 çıkıyordu."""
    b = T.deger(bim, (2025, 12), "satis") / T.deger(bim, (2024, 12), "satis") - 1
    assert b == pytest.approx(.06, abs=.01)
    q = T.deger(bim, (2025, 9), "satis") / T.deger(bim, (2024, 9), "satis") - 1
    assert abs(b - q) < .05                                                       # dokuz aylık büyümeyle aynı ölçekte


def test_sentetik_sirkette_gercek_buyume_bulunur():
    """Her dönem gerçekte %10 büyüyen, kaynağın kuralıyla yazılmış bir şirket: motor %10 bulmalı."""
    son, d = (2026, 9), {}
    for y in range(2022, 2027):
        for a in (3, 6, 9, 12):
            if (y, a) > son:
                continue
            ger = 100 * 1.1 ** (y - 2022) * a / 12                                 # Ocak 2005 parası gibi sabit birim
            guc = (min((y + 1, 12), son) if son > (y, a) else (y, a)) if a == 12 else (y + 1, a) if (y + 1, a) <= son else (y, a)
            kendi = guc if a == 12 else (y, a)
            d[(y, a)] = dict(satis=ger * E.i(*guc), net=.1 * ger * E.i(*guc), net_bilanco=.1 * ger * E.i(*kendi), aktif=1.0, ozkaynak=ger * E.i(*kendi))
    t = T.hazirla(dict(kod="X", tur=T.SANAYI, son=son, donem=d, para="TRY"))
    assert t["endeksli"] and olcu.buyume(t, "satis") == pytest.approx(.10, abs=1e-9)
    s = olcu.yil_serisi(t, "satis")
    assert s[2025] / s[2024] == pytest.approx(1.10, abs=1e-9) and olcu.yillik_hiz(s, 3) == pytest.approx(.10, abs=1e-9)
    beklenen = 100 * (1.1 ** 4 * .75 + 1.1 ** 3 - 1.1 ** 3 * .75) * E.i(2026, 9)
    assert T.son12(t, "satis") == pytest.approx(beklenen, rel=1e-9)


def test_ceyrek_ve_geri(bim):
    assert T.geri((2026, 3)) == (2025, 12) and T.geri((2026, 9), 4) == (2025, 9) and T.son_ceyrek(date(2026, 12, 26)) == (2026, 9) and T.son_ceyrek(date(2027, 1, 2)) == (2026, 12)
    c = [T.ceyrek(bim, "satis", d, (2026, 9)) for d in ((2026, 3), (2026, 6), (2026, 9))]
    y = T.deger(bim, (2026, 9), "satis", (2026, 9))
    assert c[2] == pytest.approx(y - T.deger(bim, (2026, 6), "satis", (2026, 9))) and all(v > 0 for v in c)


# ---------- ölçüler: Fintables'ın herkese açık sayfasıyla aynı (BIMAS, 26.12.2026, fiyat 393) ----------
def test_bimas_fintables_ile_ayni(bim):
    o = olcu.hesapla(bim)
    c = olcu.carpan(o, 393.0 * o["sermaye"])
    assert c["fk"] == pytest.approx(13.58, abs=.02) and c["pddd"] == pytest.approx(2.13, abs=.01) and (c["fd_favok"]) == pytest.approx(8.38, abs=.05)
    assert o["net_borc"] / 1e9 == pytest.approx(26.2, abs=.1) and o["net_borc_favok"] == pytest.approx(.44, abs=.01)
    assert o["satis_buyume"] == pytest.approx(.08, abs=.005) and o["faaliyet_kar_buyume"] == pytest.approx(.61, abs=.01) and o["kar_buyume"] == pytest.approx(.79, abs=.01)


def test_olmayan_veri_sifir_yazilmaz():
    t = T.hazirla(dict(kod="X", tur=T.SANAYI, son=(2026, 9), donem={(2026, 9): dict(aktif=1.0, satis=5.0)}, para="TRY"))
    o = olcu.hesapla(t)
    for k in ("net", "roe", "favok", "satis_buyume", "net_borc", "cari", "brut_marj"):
        assert o.get(k) is None, k
    assert olcu.carpan(o, 100.0)["fk"] is None and olcu.carpan(o, None) == {"piyasa": None}


def test_anlamsiz_oranlar_yazilmaz():
    d = {(2026, 9): dict(aktif=1.0, satis=5000.0, net=-3.0), (2025, 9): dict(aktif=1.0, satis=1.0, net=4.0)}
    t = T.hazirla(dict(kod="X", tur=T.SANAYI, son=(2026, 9), donem=d, para="TRY"))
    assert olcu.buyume(t, "satis") is None                                        # yok denecek tabandan bin kat büyüme
    assert K.deg(olcu.buyume(t, "net")) == "eksiye döndü" and olcu._marj(5.0, 1.0) is None and olcu._marj(1.0, -2.0) is None


def test_f_skoru_elle_hesapla_ayni(bim):
    a, c = bim["donem"][(2024, 12)], bim["donem"][(2025, 12)]
    m = olcu.f_skor(bim)["maddeler"]
    assert m["Brüt kâr marjı arttı"] == (c["brut"] / c["satis"] > a["brut"] / a["satis"]) and m["Kısa vadeli ödeme gücü arttı"] == (c["donen"] / c["kisa_yuk"] > a["donen"] / a["kisa_yuk"])
    assert olcu.f_skor(bim)["puan"] == sum(m.values()) and olcu.f_skor(al("GARAN")) is None


def test_banka_kari_enflasyondan_arindirilir_dovizli_sirket_arindirilmaz():
    g, h = olcu.hesapla(al("GARAN")), olcu.hesapla(al("THYAO"))
    assert g["roe"] > .2 and g["roe_gercek"] == pytest.approx((1 + g["roe"]) / (1 + E.yillik(2026, 9)) - 1) and g["roe_gercek"] < .05
    assert h["dovizli"] and h["roe_gercek"] == h["roe"] and "favok_marj" not in g


# ---------- geçmiş: bilanço açıklanmadan kullanılmaz ----------
def test_bilanco_aciklanmadan_kullanilmaz(bim):
    f = pd.Series(100.0, index=pd.bdate_range("2026-06-01", "2026-12-25"))
    c = G.carpan_gecmisi(bim, f, 1.2e9)["fk"]
    ekim, kasim = c[c.index.month == 10].iloc[0], c[c.index.month == 11].iloc[0]
    assert ekim == pytest.approx(1.2e11 / T.son12(bim, "net", (2026, 6))) and kasim == pytest.approx(1.2e11 / T.son12(bim, "net", (2026, 9)))      # 9 aylık bilanço 30.09 + 50 gün sonra bilinir


def test_getiri_temettu_ve_enflasyon():
    g = pd.bdate_range("2025-01-01", periods=10)
    r = G.getiri(pd.Series([10.0] * 5 + [9.0] * 5, index=g), pd.Series([1.0], index=[g[5]]), g[0].date(), 100.0)
    assert r["fiyat_deger"] == pytest.approx(90) and r["deger"] == pytest.approx(10 * 9 * (1 + 1 / 9))
    k, _ = G.enflasyon_carpani(date(2025, 11, 30), date(2026, 11, 30))
    assert k == pytest.approx(1 + E.yillik(2026, 11), rel=1e-9)


# ---------- karne ve listeler ----------
def test_karne_alti_soru_ve_al_sat_demez(nesneler):
    for k, a in nesneler.items():
        q = a["karne"]["sorular"]
        assert [z["kod"] for z in q] == ["kar", "sektor", "buyume", "borc", "gercek", "fiyat"] and all(z["cumle"] and z["sayi"] for z in q)
        m = " ".join([*a["karne"]["sonuc"][:2], *(z["cumle"] for z in q), *(z["gor"] + z["bak"] for z in a["okuma"]), *a["dikkat"], *a["notlar"], *(p["deger"] + p["neden"] + p["soru"] for u in a["ustalar"] for p in u["maddeler"])])
        assert not YASAK.search(m), (k, YASAK.search(m))
        assert "None" not in m and "nan" not in m.lower().split() and "%−0 " not in m, k


def test_fiyat_yalniz_kendi_borsasinda_kiyaslanir(nesneler):
    for a in nesneler.values():
        assert all(s.endswith(".IS") for s in a["x"]["akran"]) and a["sembol"] not in a["x"]["akran"] and len(a["x"]["akran"]) >= evren.EN_AZ
    assert not any(s.endswith(".IS") for s in abd.oku()["sirket"]) and all(s.endswith(".IS") for s in evren.oku()["sirket"])


def test_usta_listeleri_sirket_turune_gore(nesneler):
    b = {u["anahtar"]: u for u in nesneler["BIMAS"]["ustalar"]}
    assert set(b) == {"buffett", "graham", "lynch", "smith", "greenblatt", "piotroski", "fisher"} and b["piotroski"]["soru"] == 9 and len(b["graham"]["maddeler"]) == 8
    g = {u["anahtar"] for u in nesneler["GARAN"]["ustalar"]}
    assert "banka" in g and not g & {"smith", "greenblatt", "piotroski"}
    for a in nesneler.values():
        for u in a["ustalar"]:
            v = [m["durum"] for m in u["maddeler"]]
            assert u["evet"] == v.count(True) and u["soru"] == len(v) - v.count(None)


def test_veri_yoksa_olumsuz_sayilmaz():
    x = dict(bist=True, kol=None, medyan={}, buyukluk=None, greenblatt=None, akran={}, akran_ad="", para="TL")
    for u in usta.hepsi(dict(tur=T.SANAYI), {}, x):
        hayir = [m["soru"] for m in u["maddeler"] if m["durum"] is False]
        assert not [h for h in hayir if h not in ("Geleceğe yatırım yapıyor mu?", "Kârı ortağın cebine girebilecek para mı?", "Kârı nakde dönüyor mu?")], (u["ad"], hayir)


def test_abd_sirketinde_lira_yazmaz():
    assert usta.para_dili("Ortakların 100 lirasıyla 5 lira kazandı, 1 lira borca karşı 2 lira", False) == "Ortakların 100 dolarıyla 5 dolar kazandı, 1 dolar borca karşı 2 dolar"
    assert usta.para_dili("5 lira", True) == "5 lira"


def test_degerleme_yontemleri(nesneler):
    a = nesneler["BIMAS"]
    v = D.emsal_fiyatlari(a)
    for b in v["liste"]:
        assert .2 * a["fiyat"] <= b["fiyat"] <= 5 * a["fiyat"]
    f = next(b for b in v["liste"] if b["ad"] == "F/K")
    assert f["fiyat"] == pytest.approx(a["x"]["medyan"]["fk"] * a["o"]["net"] / a["sermaye"])
    n = D.nakit_tablosu(a)
    assert n is None or n["tablo"][0][2] > n["tablo"][2][0]                         # düşük iskonto ve yüksek büyüme daha yüksek değer verir
    assert D.nakit_tablosu(nesneler["GARAN"]) is None


# ---------- kayıtlı liste ----------
def test_kayitli_liste_saglam():
    d = evren.oku()["sirket"]
    if not d:
        pytest.skip("temel liste yok")
    assert len(d) >= 500 and not {s[:-3] for s in d} & evren.AYNI_SIRKET
    b50 = json.loads((Path(__file__).resolve().parents[1] / "bist50.json").read_text(encoding="utf-8"))["semboller"]
    assert not [s for s in b50 if s not in d]
    for s, o in d.items():
        assert o["tur"] in (T.SANAYI, T.BANKA, T.SIGORTA) and (o.get("satis_buyume") is None or -1 < o["satis_buyume"] <= olcu.KAT_SINIR), s
        assert o.get("brut_marj") is None or o["brut_marj"] <= 1, s
    k = K.toplu("test")
    assert len(k) == len(d) and all(0 <= v["kalite"] <= 1 for v in k.values() if v["kalite"] is not None)


def test_piyasa_degeri_eski_pay_sayisina_dusmez():
    assert evren.piyasa_degeri(dict(sermaye=100.0), 10.0, 5000.0) == 5000.0 and evren.piyasa_degeri(dict(sermaye=100.0), 10.0, 400.0) == 1000.0
    assert evren.piyasa_degeri({}, 10.0, 400.0) == 400.0 and evren.piyasa_degeri(dict(sermaye=100.0), 10.0, None) == 1000.0


def test_kaynak_yavasken_kayitli_tablo_hemen_acilir(monkeypatch):
    """26.12.2026: kaynak istek başına 8–15 saniye bekletince Temel sekmesi 40 saniye boş duruyordu."""
    import time

    from bilanco import ekran
    if evren.yedek("BIMAS.IS") is None:
        pytest.skip("kayıtlı tablo yok")
    monkeypatch.setattr(ekran, "BEKLE", .1)
    monkeypatch.setattr(ekran.sirket, "tablo_al", lambda s: time.sleep(1.0) or al("BIMAS"))
    ekran._depo()["isler"].clear()
    z = time.time()
    t = ekran._tablo("BIMAS.IS")
    assert t["yedek"] and time.time() - z < .9 and olcu.hesapla(t)["satis_buyume"] == pytest.approx(.08, abs=.005)
    ekran.tablo_iste("BIMAS.IS").result(5)
    assert "yedek" not in ekran._tablo("BIMAS.IS")                                 # derin tablo gelince ona geçer
    ekran._depo()["isler"].clear()
