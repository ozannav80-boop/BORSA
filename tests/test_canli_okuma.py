"""Gün içi okuma (25.12.2026, kullanıcı isteği): seans açıkken yorum, plan ve seviyeler şu anki fiyatla kurulur; kesin karar ve AL yalnız kapanışta oluşur."""
from __future__ import annotations

import re
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from kurum import an_dili, anlatim, anlik, grafik, islem_plani, kilit, kutu, liste, motor, plan_denetim, saglama, sorular, uzun, veri_motoru, yorum
from tests.test_kurum_tutarlilik import ENDEKS, coz, seri

OGLEN, AKSAM = datetime(2026, 12, 21, 13, 0), datetime(2026, 12, 21, 20, 0)
AN = pd.Timestamp("2026-12-21 13:00", tz="Europe/Istanbul")
KAPANIS_SOZU = re.compile(r"kapattı|kapandı|son kapanış|son gün\b|son günün|son mum\b|sonraki seansta|kapanışa kadar", re.I)


def canli(d, **k):
    return coz(d, simdi=OGLEN, canli=True, an=AN, **k)


def metinler(a: dict) -> list[str]:
    out = [a["karar"]["neden"], yorum.kisa(a), *kilit.satirlar(a), *anlatim.anlat(a), *kutu.satirlar(a), *uzun.satirlar(a), *(c for _, c in sorular.cevaplar(a))]
    out += [m for _, l in islem_plani.adimlar(a) for m in l] + [q["metin"] for q in yorum.ayrinti(a)] + [q["bulgu"] for q in anlatim.zincir(a)]
    return out + [m for p in a["anlam"]["planlar"] for _, m in plan_denetim.denetle(a, p)]


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak"])
def test_okuma_su_anki_fiyatla_kurulur_ve_kapanis_dili_kullanmaz(tur):
    for tohum in range(1, 9):
        d = seri(tur, tohum=tohum)
        a, k = canli(d), coz(d, simdi=OGLEN)
        assert a["tarih"] == d.index[-1] and abs(a["fiyat"] - d["Close"].iloc[-1]) < .01 and k["tarih"] == d.index[-2] and k["canli"] is None
        m = metinler(a)
        kotu = [q for q in m if KAPANIS_SOZU.search(q)]
        assert not kotu, kotu[:3]
        assert not a.get("cumle_hatasi") and all(q["tamam"] for q in saglama.kontrol(a))
        assert grafik.veri(a)["acik"] and grafik.veri(a)["t"][-1] == "2026-12-21"
        assert an_dili.ne_zaman(a) == "21.12.2026 saat 13:00 fiyatı (gün bitmedi)" and an_dili.ne_zaman(k) == "18.12.2026 kapanışı"


def test_kapanistan_sonra_ve_varsayilanda_hicbir_sey_degismez():
    d = seri("yukselen", tohum=3)
    a, b = coz(d, simdi=AKSAM), coz(d, simdi=AKSAM, canli=True, an=AN)
    assert b["canli"] is None and yorum.kisa(a) == yorum.kisa(b) and metinler(a) == metinler(b)
    assert coz(d, simdi=datetime(2026, 12, 21, 18, 20))["veri"]["acik_mum"]                       # Yahoo 15 dk geriden gelir: 18.20'deki fiyat kapanış değildir


@pytest.mark.parametrize("tur,tohum,kes", [("yukselen", 3, 25), ("yukselen", 33, 50), ("yukselen", 33, 200), ("yukselen", 36, 25), ("oynak", 3, 100), ("oynak", 29, 75)])
def test_gun_icinde_al_cikmaz(tur, tohum, kes):
    """Kapanışta alım şartı tamamlanan gün, aynı mum gün içindeyken yalnız 'bekle' der."""
    d = seri(tur, tohum=tohum)
    d = d.iloc[:len(d) - kes].copy()
    d.index = pd.bdate_range(end="2026-12-21", periods=len(d))
    assert coz(d, simdi=AKSAM)["karar"]["karar"] == "AL"
    a = canli(d)
    assert a["karar"]["karar"] == a["karar"]["etiket"] == "BEKLE" and a["birincil"]["tur"] != "calisan"
    assert not any(p.get("calisti") or p.get("son_calisti") for p in a["anlam"]["planlar"]) and not [q for q in metinler(a) if KAPANIS_SOZU.search(q)]


def _saatlik(gun: int = 25, bugun_saat: int = 13) -> pd.DataFrame:
    s = []
    for t in pd.bdate_range(end="2026-12-21", periods=gun):
        s += [(pd.Timestamp(t.date(), tz="Europe/Istanbul") + pd.Timedelta(hours=h), 100.) for h in range(10, 18 if t != pd.Timestamp("2026-12-21") else bugun_saat)]
    return pd.DataFrame(dict(Volume=[v for _, v in s]), index=pd.DatetimeIndex([t for t, _ in s]))


def test_yarim_gunun_hacmi_gun_sonuna_tasinir():
    x = pd.DataFrame(dict(Volume=1000.), index=pd.bdate_range(end="2026-12-21", periods=60))
    x.iloc[-1] = 600.                                                            # 13.00'e kadar olağan pay: 3 saat x 100 / 1000 = %30
    y, pay = veri_motoru.gun_sonu_hacmi(x, _saatlik(), AN)
    assert pay == pytest.approx(.3) and y["Volume"].iloc[-1] == pytest.approx(2000.) and x["Volume"].iloc[-1] == 600.
    y, pay = veri_motoru.gun_sonu_hacmi(x, _saatlik(), AN.replace(hour=11, minute=0))       # %10: tahmin için erken
    assert pay is None and y["Volume"].iloc[-1] == pytest.approx(1000.)
    assert veri_motoru.gun_sonu_hacmi(x, None, AN)[1] is None and veri_motoru.gun_sonu_hacmi(x, None, AN, True)[0] is x


def test_gunluk_sinir_bugunundur_ve_uyari_fiyati_bugunku_kapanisa_goredir():
    d = seri("dusen", tohum=2)
    a = canli(d)
    assert (a["islem"]["taban"], a["islem"]["tavan"]) == veri_motoru.fiyat_sinirlari(float(d["Close"].iloc[-2]))
    n = 0
    for tohum in range(1, 30):
        a = canli(seri("dusen", tohum=tohum))
        v = a["gecersizlik"] and a["gecersizlik"]["kalkar"]
        if not v:
            continue
        n += 1
        c = a["x"]["Close"].to_numpy()[:-1]
        yon = lambda k: k > np.r_[c[-199:], k].mean() or np.r_[c[-49:], k].mean() > np.r_[c[-199:], k].mean()
        assert not yon(v) and yon(v * 1.004 + .011)
    assert n


def test_kesin_karar_yaninda_durur_ve_okuma_kendini_yeniler():
    d = seri("yukselen", tohum=4)
    a = canli(d)
    dn = kilit.dunku(a, d, ENDEKS, a["puanlar"])
    m = anlik.kesin(a, dn)
    assert dn["tarih"] == d.index[-2] and "Kesin karar (18.12.2026 kapanışı" in m and dn["karar"]["etiket"] in m
    c = dict(Close=a["fiyat"] * 1.01, an=AN + pd.Timedelta(minutes=6), saat="13:06", gun=AN.date())
    assert anlik.eskidi(a, c) and not anlik.eskidi(a, {**c, "an": AN + pd.Timedelta(minutes=2)}) and not anlik.eskidi(a, {**c, "Close": a["fiyat"]})
    assert "saat 13:06" in anlik.cumle(a, c) and anlik.cumle(a, {**c, "Close": a["fiyat"]}) is None
    assert not anlik.eskidi(coz(d, simdi=AKSAM), c)


def test_gun_ici_liste_dosyaya_gidemez():
    a = canli(seri("yukselen", tohum=4))
    d = liste.derle([a])
    assert d["canli"] == "13:00" and liste.zaman(d) == "21.12.2026 saat 13:00 fiyatı"
    assert any("beklenmeyen alan" in s for s in liste.denetle({**d, "kararlar": []}, izin=set()))
    assert "canli" not in liste.derle([coz(seri("yukselen", tohum=4), simdi=AKSAM)])


def test_defter_ve_olcum_kapanisla_calisir():
    from pathlib import Path
    kok = Path(__file__).resolve().parent.parent
    for f in ("olcum/kurum_defteri.py", "olcum/kurum_tarama.py"):
        assert "canli=" not in (kok / f).read_text(encoding="utf-8").replace("canli=False", "")
