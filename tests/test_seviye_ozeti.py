"""Özet'teki dört satırlık seviye bölümü (PLAN.md 44, seviye_ozeti.py)."""
import re
from pathlib import Path

import pandas as pd
import pytest

import islem_plani as P
import seviye_ozeti as SO
from gostergeler import gostergeler

VERI = Path(__file__).with_name("veri")
YESIL = {"durum": "yesil", "ad": "yeşil"}
KIRMIZI = {"durum": "kirmizi", "ad": "kırmızı (yeni alım yok)"}
IST = {"donem": {"dogrulama": {
    "guclu_destek": {"n": 4088, "tepki": 0.526, "kirildi": 0.454, "sahte_n": 396, "sahte_tepki": 0.49,
                     "sahte_kirildi": 0.505, "sonraki_n": 1853, "sonraki": 0.962, "sahte_sonraki": None},
    "zayif_destek": {"n": 1321, "tepki": 0.466, "kirildi": 0.528, "sahte_n": 468, "sahte_tepki": 0.47,
                     "sahte_kirildi": 0.528, "sonraki_n": 695, "sonraki": 0.986, "sahte_sonraki": None}}}}


@pytest.fixture(scope="module")
def tuprs():
    d = gostergeler(pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True))
    har = P.ortak_harita(d, None)
    kh = P.plan_hesapla(d, None, P.KISA, sembol="TUPRS.IS", harita=har)
    return d, P.kart(kh, d, True, "TUPRS.IS"), kh


def test_rr_net_maliyet_dahil():
    assert SO.rr_net(100.0, 95.0, 110.0) == pytest.approx((10 - 0.3) / (5 + 0.3))
    assert SO.rr_net(100.0, 100.0, 110.0) is None and SO.rr_net(100.0, 95.0, 99.0) is None
    assert SO.rr_net(100.0, 95.0, None) is None


def test_iyi_fiyat_uc_sart(tuprs):
    d, k, kh = tuprs
    h = SO.hesapla(k, kh, YESIL, gecen=set())
    assert h is not None and h["ad"] == "harita seviyesi"
    c, a = h["fiyat"], float(k["atr"])
    # üç şart elle: yakınlık ≤ 0,5 ATR, maliyet sonrası R/Ö ≥ 2, piyasa kırmızı değil
    uz = 0.0 if h["alt"] <= c <= h["ust"] else ((c - h["ust"]) / a if c > h["ust"] else None)
    assert h["uzaklik_atr"] == uz
    assert h["kosul"]["rr"] == (h["rr"] is not None and h["rr"] >= 2)
    assert h["iyi"] == all(h["kosul"].values())
    assert not SO.hesapla(k, kh, KIRMIZI, gecen=set())["iyi"]                  # kırmızı piyasada asla "iyi"
    assert not SO.hesapla(k, kh, None, gecen=set())["kosul"]["piyasa"]         # piyasa bilinmiyorsa şart tutmaz
    # yapay: bölgenin içinde, hedef uzak, piyasa yeşil → evet; hedef yakın → hayır
    yak = dict(k, fiyat=h["ust"], tekrar_bak=h["ust"] + 4 * (h["ust"] - h["alt"]) + 1)
    assert SO.hesapla(yak, kh, YESIL, gecen=set())["kosul"]["yakin"]


def test_dort_satir_sayilar_jsondan(tuprs):
    d, k, kh = tuprs
    h = SO.hesapla(k, kh, KIRMIZI, gecen=set())
    S = SO.satirlar(h, IST)
    assert [b for b, _, _ in S] == ["Harita seviyesi", "Şu an iyi fiyat mı", "Kırılırsa sıradaki hedef",
                                    "Fikir nerede iptal"]
    g = IST["donem"]["dogrulama"]["guclu_destek" if h["guclu"] else "zayif_destek"]
    y = lambda x: f"%{x * 100:.1f}".replace(".", ",")
    assert y(g["tepki"]) in S[0][2] and y(g["sahte_tepki"]) in S[0][2]          # gerçek ve sahte tepki
    assert y(g["tepki"]) in S[1][2] and y(g["sahte_tepki"]) in S[1][2]
    assert y(g["sonraki"]) in S[2][2] and "sahte seviyede bu ölçülmedi" in S[2][2]
    assert y(g["kirildi"]) in S[3][2] and y(g["sahte_kirildi"]) in S[3][2]
    assert "testte geçmedi" in S[0][1] and "tepki bölgesi sayılmaz" in S[0][1]
    assert SO.IYI_NOT in S[1][1] and S[1][1].startswith("Hayır")
    assert P.O._f(h["iptal"]) in S[3][1] and "günlük kapanış" in S[3][1]
    # oranlar yalnız JSON'dan: tüm yüzdeler JSON değerlerinden biri
    izin = {y(v) for v in g.values() if isinstance(v, float)}
    assert set(re.findall(r"%\d+,\d", " ".join(o for _, _, o in S))) <= izin
    assert SO.satirlar(h, {})[0][2] == "Ölçüm dosyası yok."


def test_al_sinyali_yok(tuprs):
    d, k, kh = tuprs
    for pi in (YESIL, KIRMIZI):
        S = SO.satirlar(SO.hesapla(k, kh, pi, gecen=set()), IST)
        assert not any(P._AL_SOZ.search(f"{b} {v} {o}") for b, v, o in S)
    import inspect
    import karar_dili
    assert "seviye_ozeti" not in inspect.getsource(karar_dili)                 # karar kutusu bu bölümü okumaz


def test_tepki_bolgesi_adi_yalniz_testi_gecen(tuprs):
    d, k, kh = tuprs
    h = SO.hesapla(k, kh, YESIL, gecen={"guclu", "zayif"})
    assert h["ad"] == "tepki bölgesi" and SO.satirlar(h, IST)[0][0] == "Tepki bölgesi"
    assert SO.hesapla(k, kh, YESIL)["ad"] == "harita seviyesi"                 # RAPOR_34: hiçbiri geçmedi


def test_canli_defter_ayri_surum(tuprs, tmp_path):
    d, _, _ = tuprs
    r = SO.kayit("TUPRS.IS", d, KIRMIZI)
    assert r["surum"] == "seviye-v1" and r["iyi_fiyat"] is False and r["veri_gunu"] == "2026-12-11"
    f = tmp_path / "seviye.csv"
    assert SO.yaz(r, f, bas=pd.Timestamp("2026-01-01")) == 1
    assert SO.yaz(r, f, bas=pd.Timestamp("2026-01-01")) == 0                    # aynı gün bir kez
    assert SO.yaz(r, f) == 0                                                    # canlı başlangıçtan önceki gün yazılmaz
    x = pd.read_csv(f, encoding="utf-8-sig")
    assert list(x.columns) == SO.ALAN and len(x) == 1
    assert SO.DEFTER.name != "islem_plani_defteri_surumlu.csv"                  # işlem planı defterine dokunmaz
