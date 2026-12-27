"""27.12.2026, kullanıcı isteği: "bu kırılma belki de yalancı, nereden bileceğiz". Hisse sayfasındaki "Kırılım gerçek mi?" kutusu. Ağsız."""
import re
from pathlib import Path

import pandas as pd
import pytest

from kurum import anlam, cumle, kutu, olasilik
from kurum.bicim import f
from test_canli_okuma import KAPANIS_SOZU, canli
from test_kurum_tutarlilik import coz, seri

TUR = ("yukselen", "dusen", "yatay", "oynak")


@pytest.fixture(scope="module")
def analizler():
    l = [coz(seri(t, tohum=k)) for t in TUR for k in range(1, 13)]
    return [a for a in l if a["gecerli"]]


def _hal(sonra: list[float], acik: bool = False, hacim: float = 1.5, yon: int = 1):
    """Kırılan direnç 100; kırılım günü 102'de kapandı, sonraki günlerin kapanışı verilir."""
    c = [95.] * 20 + [102.] + sonra
    ix = pd.bdate_range("2026-11-02", periods=len(c))
    e = dict(yon=yon, gun_once=len(sonra), seviye=100., tarih=ix[20], hacim=hacim)
    return anlam._kirilim(dict(yapi=dict(gunluk=dict(olaylar=[e])), fiyat=c[-1], x=pd.DataFrame(dict(Close=c), index=ix), canli=dict(an=None) if acik else None))


@pytest.mark.parametrize("sonra,acik,hal,gun", [
    ([], False, "belirsiz", 0), ([103, 104], False, "belirsiz", 2), ([103] * 5, False, "tuttu", 5), ([103, 99], False, "yalanci", 2), ([103] * 6 + [99], False, "bozuldu", 7), ([99, 103], False, "yeniden", 2),
    ([], True, "gun_ici", 0), ([103, 99], True, "gun_alti", 1), ([99, 99], True, "yalanci", 1), ([103, 104], True, "belirsiz", 1), ([99, 103], True, "yeniden", 1), ([103] * 5, True, "belirsiz", 4)])
def test_hal_elle(sonra, acik, hal, gun):
    q = _hal([float(v) for v in sonra], acik)
    assert (q["hal"], q["gun"]) == (hal, gun)


def test_eski_ve_asagi_kirilim_sayilmaz_hacim_esikleri():
    assert _hal([103.] * 11) is None and _hal([103.], yon=-1) is None and _hal([103.] * 10)["hal"] == "tuttu"
    assert [_hal([103.], hacim=h)["hacim_hal"] for h in (1.2, 1.19, .9, .89, None)] == ["destek", "olagan", "olagan", "zayif", None]


def test_kutu_her_hissede_ham_fiyatla_tutar(analizler):
    n = {}
    for a in analizler:
        m, k, u = kutu.kirilim(a), a["anlam"]["kirilim"], a["anlam"]["kilit"]["ust"]
        assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
        assert bool(m) == bool(k or u) and not re.search(r"\bAL\b|garanti|kesin kazan", " ".join(m))
        if u:
            assert f(u["fiyat"]) in m[-1] and "gün içinde geçmesi yetmez" in m[-1]
        if k:
            n[k["hal"]] = n.get(k["hal"], 0) + 1
            assert kutu.KIRILIM_BAS[k["hal"]] in m[0] and f(k["seviye"]) in m[0]
    assert sum(n.values()) >= 8 and len(n) >= 3, n


def test_gun_icinde_kapanis_dili_yok():
    n = 0
    for t in TUR:
        for k in range(1, 13):
            a = canli(seri(t, tohum=k))
            if a["gecerli"]:
                m = kutu.kirilim(a)
                n += a["anlam"]["kirilim"] is not None
                assert not a.get("cumle_hatasi"), a["cumle_hatasi"]
                assert not [q for q in m if KAPANIS_SOZU.search(q)], m
    assert n >= 5


def test_yanlis_soz_yakalanir(analizler):
    say = 0
    for a in analizler:
        k = a["anlam"]["kirilim"]
        if not k:
            continue
        p, t, kot = f(k["seviye"]), f"{k['tarih']:%d.%m}", lambda m: [q for q, _ in cumle.hatalar(m, a)]
        if k["hal"] in ("belirsiz", "tuttu"):
            say += 1
            assert "kırılım yalancı" in kot(f"{t} günü kırılan {p} direncinin üstünde kalamadı, ilk 5 günde altında kapanış geldi.")
            assert "kırılım tuttu" in kot(f"{p} direnci {t} günü kırıldı, sonraki {k['gun'] + 1} günde altında kapanış gelmedi.")
        elif k["hal"] == "yalanci" and a["fiyat"] < k["seviye"] - .01:           # yarım kuruşluk fark yalnız yapay seride olur
            say += 1
            assert "kırılım tuttu" in kot(f"{p} direnci {t} günü kırıldı, sonraki {k['gun']} günde altında kapanış gelmedi.")
        assert "kırılım hacmi" in kot("kırıldığı gün önceki 20 gün ortalamasının 9,7 katıydı; kırılımı destekliyor.")
    a = next(a for a in analizler if a["anlam"]["kilit"]["ust"])
    assert say >= 5 and "kırılım yeri" in [q for q, _ in cumle.hatalar(f"Sıradaki kırılım yeri {f(a['fiyat'] * .9)}", a)]


def test_not_olcumden_gelir_ve_kutu_ekranda(analizler):
    r = olasilik.kirilim_sinavi()
    assert len(r["hepsi"]) == len(r["hacimli"]) == 3 and not r["kazandi"]
    m = kutu.kirilim_notu(analizler[0])
    assert "yaklaşık 5 tanesi" in m and "4 tanesi" in m and "fazla kazandırmadı" in m and kutu.kirilim_notu({"pazar": "kripto"}) == ""
    e = (Path(__file__).resolve().parents[1] / "kurum" / "ekran.py").read_text(encoding="utf-8")
    assert "    _kirilim_kutusu(a)\n" in e and "Kırılım gerçek mi?" in e


@pytest.mark.parametrize("kod,hacim", [("GC=F", False), ("USDTRY=X", False), ("AAPL", True), ("BTC-USD", True), ("XU100.IS", True)])
def test_oteki_pazarlarda_da_tutar(kod, hacim):
    """Altın ve dövizde güvenilir hacim yok: orada hacim aranmaz, kırılım günü hacmi de yazılmaz."""
    from datetime import datetime

    from kurum import motor, pazar
    n = 0
    try:
        for t in TUR:
            for k in range(1, 5):
                a = motor.analiz(seri(t, tohum=k), None, None, {}, kod, simdi=datetime(2026, 12, 22, 9, 0), bist=False)
                m = " ".join(kutu.kirilim(a))
                n += bool(m)
                assert not [q for q in a.get("cumle_hatasi", []) if q["kural"].startswith(("kırılım", "bugün"))], a["cumle_hatasi"]
                assert not m or ("hacim" in m.lower()) == hacim, m
    finally:
        pazar.ayarla("bist")
    assert n >= 5
