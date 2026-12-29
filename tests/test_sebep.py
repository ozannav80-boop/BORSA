"""Alım sebepleri (kurum/sebep.py, PLAN.md 64): geleceği görmez, 200 günlük ortalamaya bakmaz, ölçüm şartı ön kayıttaki gibidir."""
import numpy as np
import pandas as pd

from kurum import sebep as SB
from kurum import teknik as T
from olcum import sebep_testi as ST
from test_kurum_tutarlilik import seri


def _endeks(d, tohum=1):
    r = np.random.default_rng(tohum).normal(0, .015, len(d))
    return pd.Series(1000 * np.exp(np.cumsum(r)), index=d.index)


def test_sebepler_gelecegi_gormez():
    T.SURUM = 2
    for tur in ("yatay", "oynak", "yukselen"):
        d = seri(tur, tohum=3)
        e, x = _endeks(d), T.hazirla(d)
        n = len(d)
        tam = SB.tablo(x, e, n - 60)
        for k in (n - 45, n - 20, n - 1):
            kes = SB.tablo(T.hazirla(d.iloc[:k + 1]), e.iloc[:k + 1])
            assert len(kes) == 1
            pd.testing.assert_series_equal(tam.loc[d.index[k], [*SB.KOD, "n", "firsat_yeri"]], kes.iloc[0][[*SB.KOD, "n", "firsat_yeri"]], check_names=False)


def test_olaylar_elle():
    assert list(SB._taze(np.array([0, 1, 0, 0, 0, 1], bool))) == [-1, 1, 1, 1, -1, 5]
    d = seri("yatay", tohum=2)
    e = pd.Series(1000., index=d.index)
    e.iloc[-2:] = 1030.                                                          # dünkü %3'lük gün bugün de sayılır
    assert SB.tablo(T.hazirla(d), e)["piyasa"].iloc[-1]
    e.iloc[-1] = 999.                                                            # yükseliş geri verildi
    assert not SB.tablo(T.hazirla(d), e)["piyasa"].iloc[-1]
    assert not SB.tablo(T.hazirla(d), None)[["piyasa", "goreli"]].to_numpy().any()


def test_200_gunluk_ortalama_sebep_degildir():
    d = seri("oynak", tohum=4)
    x, e = T.hazirla(d), _endeks(d)
    y = x.copy()
    y["EGIM200"] = -1.
    pd.testing.assert_frame_equal(SB.tablo(x, e, len(x) - 30), SB.tablo(y, e, len(y) - 30))


def test_hukum_on_kayittaki_sarttir():
    q = lambda **k: {d: {**dict(n=100, net=.01, fazla=.01, alt=.001, kontrol=.0, fazla20=.01, kontrol20=0.), **k} for d in ST.KT.DN}
    assert ST.hukum(q()) == "GEÇTİ" and ST.hukum(q(alt=-.01)) == "ZAYIF GEÇTİ" and ST.hukum(q(n=20)) == "KARAR VERİLEMEZ"
    assert {ST.hukum(q(**k)) for k in (dict(net=-.01), dict(fazla=-.01), dict(kontrol=.006))} == {"GEÇMEDİ"}
    assert ST.uzak_dur_dayanaksiz(q()) and not ST.uzak_dur_dayanaksiz(q(fazla20=-.001)) and not ST.uzak_dur_dayanaksiz(q(kontrol20=.006))
    assert list(ST.ilk_gunler(np.array([1, 1, 0, 0, 0, 1], bool), 3)) == [True, False, False, False, False, True]


# ---------------------------------------------------------------- ekran
def _analizler():
    from test_kurum_tutarlilik import coz
    return [coz(seri(t, tohum=k)) for t in ("yukselen", "dusen", "yatay", "oynak") for k in range(1, 9)]


def test_kart_ve_kutu_ayni_sayiyi_yazar_ham_fiyatla_tutar():
    from kurum import kutu
    hal = set()
    for a in _analizler():
        q, m, l = a["anlam"]["sebep"], kutu.sebep(a), kutu.sebep_kutusu(a)
        assert sum(v for v, _ in l) == q["n"] == a["sebep"]["n"] and len(q["eksik"]) == len(SB.KOD) - q["n"] and (l[-1][1].startswith("**Henüz yok:**") if q["eksik"] else l[-1][0]) and not a.get("cumle_hatasi"), a.get("cumle_hatasi")
        assert f"{q['n']}/8" in m and ("fırsat gözlemi" in m) == (q["hal"] == "firsat")
        if q["hal"] == "firsat":
            assert ("Gözlemdir: geçmişte endeksi geçmedi" in m) != ("Karar yine UZAK DUR" in m) and ("Karar yine UZAK DUR" in m) == (a["karar"]["karar"] == "UZAK DUR")
        hal.add(q["hal"])
        assert a["karar"]["etiket"] != "AL"
    assert {"az"} < hal


def test_dusen_hissede_de_firsat_gorulur():
    """Kullanıcının şikâyeti: ana yön aşağı diye hiçbir sebep söylenmiyordu."""
    from kurum import kutu
    from test_kurum_tutarlilik import coz
    d = seri("dusen", tohum=2)
    d.iloc[-1, d.columns.get_indexer(["Open", "Low", "High", "Close"])] = [d["Close"].iloc[-2], d["Close"].iloc[-2] * .998, d["Close"].iloc[-2] * 1.08, d["Close"].iloc[-2] * 1.075]
    d.iloc[-1, d.columns.get_loc("Volume")] *= 6
    a = coz(d)
    assert a["okuma"]["ana"] < 0 and "alici" in a["anlam"]["sebep"]["var"] and any(v and "%+7,5, hacim" in m for v, m in kutu.sebep_kutusu(a)) and not a.get("cumle_hatasi")


def test_yanlis_sebep_sozu_yakalanir():
    from kurum import cumle
    a = _analizler()[0]
    t = f"{a['tarih']:%d.%m} günü"
    for m in ("**Alım sebepleri 5/8, fırsat gözlemi:** destekten döndü, endeksten güçlü.", "**Alım sebepleri 3/8, fırsat gözlemi:** a, b, c.", f"{t} %+55,0, hacim 9,9 kat.", "RSI son 10 günde en düşük 1, şimdi 99.",
              f"BIST 100 {t} %+44,0.", "20 günde 77 puan önde.", "**Dipler yükseliyor:** son iki dip 5 ve 4.", f"{t} 9.999 üstüne, hacim 2,0 kat.", f"{t} 9.999 desteğinden."):
        assert cumle.hatalar(m, a), m


def test_liste_alani_denetimden_gecer_ve_firsatlar_siralanir():
    from kurum import liste as L
    a = _analizler()
    d = dict(tarih="2026-12-21", yazildi="x", kararlar=[{**L.satir(q), "sembol": f"H{i}.IS"} for i, q in enumerate(a)])
    izin = {z["sembol"] for z in d["kararlar"]}
    assert not L.denetle(d, izin) and SB.var_mi(d) and not SB.var_mi(dict(kararlar=[dict(etiket="BEKLE")]))
    l = SB.satirlar(d)
    assert [q["n"] for q in l] == sorted((q["n"] for q in l), reverse=True) and len(l) == sum(z["sebep"]["firsat"] for z in d["kararlar"])
    d["kararlar"][0]["sebep"]["kisisel"] = 1
    assert L.denetle(d, izin)


def test_kayitli_sonuc_on_kayitla_uyumlu():
    import json
    j = json.loads(ST.CIKTI.read_text(encoding="utf-8"))
    assert SB.FIRSAT == ST.EN_AZ_SEBEP == 4 and all(ST.hukum(j[k]["donem"]) == j[k]["hukum"] for k in ("T25", "T26")) and j["uzak_dayanaksiz"] == ST.uzak_dur_dayanaksiz(j["T26"]["donem"])


def test_piyasa_yazisi_once_bugunu_soyler():
    """29.12.2026: BIST 100 %+3,92 iken açılışta yalnız "Piyasa kırmızı" yazıyordu."""
    from datetime import date, datetime

    import bugun as BG
    g = dict(var=True, veri_gunu=date(2026, 12, 28), cumle="x", anlam="y", renk="red", sma50=11153.5, sma200=13125.8)
    c = dict(gun=date(2026, 12, 29), Close=11476.0, onceki=11043.3)
    q = BG.canli_gorunum(g, c, datetime(2026, 12, 29, 19, 0))
    assert q["cumle"] == "Borsa bugün sert yükseldi (%+3,92). Uzun vadeli yönü hâlâ aşağı." and q["renk"] == "orange" and "50 günlük ortalamasının (11.154) üstünde" in q["anlam"] and "altında" in q["anlam"]
    assert "şu ana kadar" in BG.canli_gorunum(g, c, datetime(2026, 12, 29, 14, 0))["cumle"] and "29.12 günü" in BG.canli_gorunum(g, c, datetime(2026, 12, 30, 9, 0))["cumle"]
    dus = BG.canli_gorunum(g, {**c, "Close": 10800.0}, datetime(2026, 12, 29, 19, 0))
    assert dus["renk"] == "red" and "sert düştü (%−2,20)" in dus["cumle"] and "hâlâ" not in dus["cumle"]
    assert BG.canli_gorunum(g, None, datetime(2026, 12, 29)) is g and BG.canli_gorunum(g, {**c, "gun": date(2026, 12, 24)}, datetime(2026, 12, 29)) is g
    assert [BG.gun_sozu(v) for v in (.03, .01, .0, -.01, -.03)] == ["sert yükseldi", "yükseldi", "yatay", "düştü", "sert düştü"]
