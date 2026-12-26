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


# ---------- 26.12.2026 sınavı: 50 BIST + 30 ABD hissesinde bulunan hatalar ----------
def test_kaynagin_sahte_enflasyonu_geri_alinir():
    """Dolarla tablo tutan şirketin yıl sonu rakamı kaynakta enflasyonla çarpılmış duruyor; THYAO'nun 2025 rakamı Yahoo'daki açıklanan tutarın 1,243 katıydı."""
    ham, t = T.oku(json.loads(json.dumps(VERI["THYAO"]))), al("THYAO")
    assert not t["endeksli"]
    k = E.carpan((2025, 12), t["son"])
    assert k > 1.1 and t["donem"][(2025, 12)]["net"] == pytest.approx(ham["donem"][(2025, 12)]["net"] / k) and t["donem"][t["son"]] == ham["donem"][ham["son"]]
    assert t["donem"][(2023, 12)] == ham["donem"][(2023, 12)] and T.hazirla(t)["donem"][(2025, 12)]["net"] == pytest.approx(ham["donem"][(2025, 12)]["net"] / k)      # ikinci çağrı yeniden bölmez
    for s in ("BIMAS", "GARAN"):
        assert al(s)["donem"] == T.oku(json.loads(json.dumps(VERI[s])))["donem"], s


def _x(m, akran, bist=True):
    return dict(bist=bist, akran=akran, medyan=m, para="TL")


def test_fiyat_sozu_yanindaki_olcuyle_celismez():
    """ASELS "pahalı" derken FD/FAVÖK'ü benzerlerinin yarısıydı; THYAO "ucuz" derken FD/FAVÖK'ü benzerlerinden yüksekti."""
    ak = {str(i): dict(fk=None, fd_favok=v, pddd=p) for i, (v, p) in enumerate(((40., 1.), (45., 1.2), (50., 1.5), (20., 1.3)))}
    q = K._fiyat(dict(net=1.0, tur=T.SANAYI), dict(fk=34.0, fd_favok=24.0, pddd=5.0), _x(dict(fd_favok=45.0, pddd=1.25), ak))
    assert q["sayi"] == "karışık" and "kıyaslanacak yeterli benzeri yok" in q["cumle"]
    ak = {str(i): dict(fk=f, fd_favok=v, pddd=p) for i, (f, v, p) in enumerate(((10., 7., .7), (12., 8., .8), (9., 6., .6), (11., 7., .7)))}
    q = K._fiyat(dict(net=1.0, tur=T.SANAYI), dict(fk=5.0, fd_favok=2.6, pddd=1.3), _x(dict(fk=10.5, fd_favok=7.0, pddd=.7), ak))
    assert q["sayi"] == "ucuz" and "çoğu ölçüde ucuz" in q["cumle"] and "PD/DD ise tersini söylüyor" in q["cumle"]


def test_zarar_eden_sirkette_kar_gercek_diye_yesil_yanmaz():
    q = K._gercek_kar(dict(tur=T.SANAYI, net=-5.0, favok=10.0, nakit_donusum=1.6, serbest=3.0), _x({}, {}))
    assert q["durum"] == K.ORTA and q["cumle"].startswith("Ortada kâr yok")
    assert "0,0 yıl" not in K._borc(dict(tur=T.SANAYI, net_borc=1e9, net_borc_favok=.03, cari=1.5), _x({}, {}))["cumle"]


def test_temel_puan_acik_kurallardan_cikar(nesneler):
    for k, a in nesneler.items():
        p = a["karne"]["puan"]
        assert sum(w for _, w, *_ in p["parca"]) == 100 and all(v is None or 0 <= v <= 100 for _, _, v, _ in p["parca"]), k
        var = [(w, v) for _, w, v, _ in p["parca"] if v is not None]
        assert p["puan"] == pytest.approx(sum(w * v for w, v in var) / sum(w for w, _ in var)), k
        assert ("F-Skoru" in {q[0] for q in p["parca"]}) == (a["o"]["tur"] == T.SANAYI), k
    f = nesneler["BIMAS"]["o"]["f"]
    assert f["puan"] == sum(f["maddeler"].values()) and f["soru"] == 9
    assert {q[0]: q[2] for q in nesneler["BIMAS"]["karne"]["puan"]["parca"]}["F-Skoru"] == pytest.approx(100 * f["puan"] / 9)


def test_puan_verisi_eksikse_verilmez_zararda_karlilik_sifirdir():
    x = _x({}, {})
    p = K.temel_puan(dict(tur=T.SANAYI, net=-1.0, roe_gercek=-.2), {}, x)
    assert p["puan"] is None and {q[0]: q[2] for q in p["parca"]}["Kârlılık"] == 0


def test_abd_eksik_ceyrek_tamamlanir():
    """NVDA'nın Ekim 2026 çeyreği Yahoo'nun çeyrek listesinde yoktu; son 12 ay toplamında vardı."""
    g = [pd.Timestamp(q) for q in ("2025-10-31", "2026-01-31", "2026-04-30", "2026-07-31")]
    v = list(zip(g, (57.0, 68.1, 81.6, 96.2)))
    son = abd._tamamla(v, pd.Timestamp("2026-10-31"), 361.8)
    assert len(son) == 5 and son[-1][1] == pytest.approx(115.9)
    assert abd._tamamla(v, g[-1], 302.9) == v and abd._tamamla([v[0], v[2], v[3]], pd.Timestamp("2026-10-31"), 361.8) == [v[0], v[2], v[3]]      # aradaki çeyrek eksikse uydurulmaz


def test_sifir_yuzde_isaretsiz_yazilir():
    from kurum.bicim import y
    assert [y(v, 0, True) for v in (.001, -.001, .08, -.08)] == ["%0", "%0", "%+8", "%−8"] and y(.0004, 1) == "%0,0"


# ---------- ABD: SEC bildirimleri (26.12.2026, kullanıcı isteği) ----------
def _f(bas, son, v, form="10-Q", verilis=None):
    return dict(start=bas, end=son, val=v, form=form, filed=verilis or son) if bas else dict(end=son, val=v, form=form, filed=verilis or son)


def _sec_ornek():
    """Mali yılı aralıkta biten şirket: 2024 ve 2025 tam yıl, 2026'nın dokuz ayı."""
    def akis(y24, y25, d25, d26, a25, a26):
        return [_f("2024-01-01", "2024-12-31", y24, "10-K"), _f("2025-01-01", "2025-12-31", y25, "10-K"), _f("2025-01-01", "2025-09-30", d25), _f("2026-01-01", "2026-09-30", d26), _f("2025-01-01", "2025-06-30", a25), _f("2026-01-01", "2026-06-30", a26)]
    an = lambda *v: [_f(None, g, x) for g, x in zip(("2024-12-31", "2025-12-31", "2026-09-30"), v)]
    k = {"Revenues": akis(90, 100, 70, 90, 45, 58), "NetIncomeLoss": akis(9, 10, 7, 9, 4, 5), "OperatingIncomeLoss": akis(14, 15, 10, 14, 6, 9), "NetCashProvidedByUsedInOperatingActivities": akis(12, 13, 9, 12, 5, 7), "Assets": an(180, 200, 220), "StockholdersEquity": an(80, 90, 100),
         "PreferredStockValue": an(0, 5, 5), "LongTermDebtCurrent": an(7, 7, 7), "ShortTermBorrowings": an(7, 7, 7), "LongTermDebtNoncurrent": an(20, 20, 20), "Depreciation": akis(1, 1, 1, 1, 1, 1), "DepreciationDepletionAndAmortization": akis(4, 4, 3, 4, 2, 2)}
    return {et: {"units": {"USD": v}} for et, v in k.items()}


def _sahte_sec(monkeypatch, kayit):
    from bilanco import sec
    monkeypatch.setattr(sec, "_json", lambda yol: {"facts": {"us-gaap": kayit}})
    return sec


def test_sec_son_12_ay_ve_ceyrek(monkeypatch):
    t = _sahte_sec(monkeypatch, _sec_ornek()).cek("AAPL", T.SANAYI)
    assert t["ceyrek"] == "2026-09-30" and t["yil_sonu"] == "2025-12-31" and list(t["donem"]) == [(2024, 12), (2025, 12)]
    assert t["son12"]["satis"] == 100 + 90 - 70 and t["son12"]["net"] == 10 + 9 - 7
    assert t["cb"]["satis"] == pytest.approx((90 - 58) / (70 - 45) - 1)              # çeyrek ayrı yazılmamış: birikimli iki dönemin farkı
    assert t["guncel"]["ozkaynak"] == 95 and t["guncel"]["fb_kisa"] == 7 and t["son12"]["amortisman"] == 4 + 4 - 3      # imtiyazlı pay düşer; aynı borç iki etikette iki kez sayılmaz; amortismanın parçası değil toplamı


def test_sec_eksik_donem_uydurulmaz_ve_12_aylik_ceyrek_yil_sanilmaz(monkeypatch):
    k = _sec_ornek()
    k["Revenues"]["units"]["USD"] = [f for f in k["Revenues"]["units"]["USD"] if f["end"] != "2025-09-30"]      # geçen yılın aynı dönemi yok
    k["NetIncomeLoss"]["units"]["USD"].append(_f("2025-10-01", "2026-09-30", 12))    # Amazon'un çeyrek bildirimindeki 12 aylık tutar
    t = _sahte_sec(monkeypatch, k).cek("AAPL", T.SANAYI)
    assert "satis" not in t["son12"] and max(t["donem"]) == (2025, 12)


def test_sec_duzeltilmis_rakam_gecerlidir_ve_52_haftalik_yil(monkeypatch):
    from bilanco import sec
    k = _sec_ornek()
    k["Revenues"]["units"]["USD"].append(_f("2025-01-01", "2025-12-31", 101, "10-K", "2027-02-01"))
    assert _sahte_sec(monkeypatch, k).cek("AAPL", T.SANAYI)["donem"][(2025, 12)]["satis"] == 101
    assert sec.mali_yil("2023-01-01") == 2022 and sec.mali_yil("2026-01-25") == 2026


def _yahoo_ornek(**ek):
    return {**dict(kod="AAPL", yeni_ceyrek=date(2026, 9, 30), tur=T.SANAYI, son=(2025, 12), donem={(2025, 12): dict(satis=60.0, net=10.0, aktif=200.0, stok=3.0)}, son12=dict(satis=70.0, net=12.0, stok=3.0), guncel=dict(aktif=220.0, fb_kisa=30.0, stok=4.0), cb={}, ceyrek="2026-09-30",
                   yil_sonu="2025-12-31", kaynak="Yahoo Finance", sektor="Technology"), **ek}


def test_sec_ustundur_eksik_satiri_yahoo_tamamlar_ve_yazar(monkeypatch):
    sec = _sahte_sec(monkeypatch, _sec_ornek())
    t = abd._sec_ile(_yahoo_ornek(), sec.cek("AAPL", T.SANAYI))
    assert t["kaynak"] == sec.KAYNAK and t["son12"]["satis"] == 120 and t["guncel"]["stok"] == 4 and t["guncel"]["fb_kisa"] == 30      # yarım etiketlenmiş borç
    assert "stoklar" in t["yahoo_kalem"] and "kısa vadeli borç" in t["yahoo_kalem"]
    n = " ".join(K.notlar({**t, "para": "USD"}, dict(tur=T.SANAYI)))
    assert "resmî bildirim" in n and "stoklar" in n
    e = abd._sec_ile(_yahoo_ornek(ceyrek="2027-03-31"), sec.cek("AAPL", T.SANAYI))    # SEC geride kaldıysa eski rakam gösterilmez
    assert e["kaynak"] == "Yahoo Finance" and "SEC" in " ".join(K.notlar({**e, "para": "USD"}, dict(tur=T.SANAYI)))


def test_sec_yanit_vermezse_yahoo_kalir(monkeypatch):
    from bilanco import sec
    monkeypatch.setattr(abd, "yahoo", lambda s: _yahoo_ornek())
    monkeypatch.setattr(sec, "_json", lambda yol: (_ for _ in ()).throw(OSError("yok")))
    t = abd.cek("AAPL")
    assert t["kaynak"] == "Yahoo Finance" and t["son12"]["satis"] == 70 and "yeni_ceyrek" not in t


def test_sec_numarasi_sembolle_dogrulanmadan_kullanilmaz(monkeypatch):
    from bilanco import sec
    monkeypatch.setattr(sec, "_json", lambda yol: {"tickers": ["PLTR"]})
    b = [{"edgarUrl": "https://finance.yahoo.com/sec-filing/PLTR/0001321655-26-000048_1321655"}]
    assert sec.numara("PLTR", b) == (1321655,) and sec.numara("BASKA", b) == () and sec.numara("AAPL") == (320193,)
    assert "@" not in sec.ISTEMCI                                                 # istemci adında kişisel bilgi yok


def test_abd_bankasinin_buyumesi_son_ceyrektir():
    """JPM: ekranda "son çeyrekte" yazarken yıllık büyüme gösteriliyordu."""
    z = dict(satis=100.0, faaliyet_gelir=100.0, net=20.0, aktif=1000.0, ozkaynak=100.0)
    t = dict(tur=T.BANKA, son=(2025, 12), donem={(2024, 12): z, (2025, 12): {**z, "faaliyet_gelir": 103.0}}, son12={}, guncel={}, cb=dict(satis=.08, net=-.02), endeksli=False, para="USD")
    o = olcu.hesapla(t)
    assert o["satis_buyume"] == .08 and o["kar_buyume"] == -.02


def test_abd_listesinin_cogu_resmi_kaynaktan():
    d = abd.oku()["sirket"]
    if not any("kaynak" in o for o in d.values()):
        pytest.skip("liste eski")
    assert sum("SEC" in (o.get("kaynak") or "") for o in d.values()) >= .85 * len(d) and all(o.get("kaynak") for o in d.values())
