"""KURUM motoru: zorunlu tutarlılık testleri (şartname bölüm 14). Yapay seriler yalnız mantığı sınar, kazanç kanıtı değildir."""
from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from kurum import grafik, motor, olasilik, veri_motoru, yapi, yorum
from olcum.kurum_tarama import denetle

SIMDI = datetime(2026, 12, 21, 20, 0)


def seri(tur: str = "yukselen", n: int = 700, tohum: int = 1, hacim: float = 5e6) -> pd.DataFrame:
    r = np.random.default_rng(tohum)
    kay = {"yukselen": .0018, "dusen": -.0015, "yatay": 0.0, "oynak": .0003, "dusuk_hacim": .0004}[tur]
    sig = {"oynak": .045}.get(tur, .015)
    g = r.normal(kay, sig, n)
    c = 100 * np.exp(np.cumsum(g - (g.mean() if tur == "yatay" else 0)))
    if tur == "yatay":
        c = 100 + 8 * np.sin(np.arange(n) / 14) + r.normal(0, 1.0, n)
    o = np.r_[c[0], c[:-1]] * (1 + r.normal(0, sig / 4, n))
    h, l = np.maximum(o, c) * (1 + abs(r.normal(0, sig / 3, n))), np.minimum(o, c) * (1 - abs(r.normal(0, sig / 3, n)))
    v = r.lognormal(0, .4, n) * (2e3 if tur == "dusuk_hacim" else hacim)
    return pd.DataFrame(dict(Open=o, High=h, Low=l, Close=c, Volume=v), index=pd.bdate_range(end="2026-12-21", periods=n))


ENDEKS = seri("yatay", tohum=99)


def coz(d, **k):
    return motor.analiz(d, ENDEKS, None, {"guc": k.pop("guc", 80.0)}, "TEST.IS", simdi=k.pop("simdi", SIMDI), **k)


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak", "dusuk_hacim"])
@pytest.mark.parametrize("tohum", range(1, 9))
def test_yapay_serilerde_celiski_yok(tur, tohum):
    """Seviye sırası, stop yönü, hedef sırası, kazanç/risk, yorumdaki fiyatlar, 16 bölüm, tekrar, yasak ifade: hepsi denetle() içinde."""
    assert denetle(coz(seri(tur, tohum=tohum))) == []


def test_yon_dogru_okunuyor():
    yuk = [coz(seri("yukselen", tohum=t))["okuma"]["ana"] for t in range(1, 9)]
    dus = [coz(seri("dusen", tohum=t))["okuma"]["ana"] for t in range(1, 9)]
    assert np.mean(yuk) > .5 and np.mean(dus) < -.5
    for t in range(1, 9):
        a = coz(seri("dusen", tohum=t))
        assert a["karar"]["karar"] != "AL" and a["karar"]["etiket"] != "AL"


def test_gelecek_gorulmuyor():
    d = seri("oynak", tohum=5)
    t = d.index[560]
    bozuk = d.copy()
    bozuk.iloc[561:] *= 3
    k = dict(simdi=t.to_pydatetime().replace(hour=20))
    a, b = coz(d.iloc[:561], **k), coz(bozuk[bozuk.index <= t], **k)
    assert yorum.kisa(a) == yorum.kisa(b) and a["tarih"] == t
    # yapı olayları sonradan değişmez: kesilmiş veride görülen olay tam veride de aynı günde durur
    kes = [(e["tarih"], e["tur"], e["yon"]) for e in yapi.oku(d.iloc[:561])["gunluk"]["olaylar"]]
    tam = [(e["tarih"], e["tur"], e["yon"]) for e in yapi.oku(d)["gunluk"]["olaylar"] if e["tarih"] <= t]
    ortak = [e for e in kes if e[0] >= max(kes[0][0], tam[0][0])] if kes and tam else []
    assert all(e in tam for e in ortak)


def test_acik_mum_kesin_sinyal_olmaz():
    d = seri("yukselen", tohum=3)
    a = coz(d, simdi=datetime(2026, 12, 21, 13, 0))
    assert a["veri"]["acik_mum"] and a["tarih"] < d.index[-1]


def test_yetersiz_ve_bozuk_veride_cekimser():
    a = coz(seri(n=90))
    assert not a["gecerli"] and a["karar"]["etiket"] == "VERİ YETERSİZ" and yorum.ayrinti(a) == [] and yorum.kisa(a)
    b = seri(tohum=2)
    b.iloc[300, b.columns.get_loc("High")] = np.nan
    b.iloc[301, b.columns.get_loc("Low")] = -5
    b.iloc[302, b.columns.get_loc("Close")] = 0
    b = pd.concat([b, b.iloc[[400]]])
    r = coz(b)
    assert not r["gecerli"] or denetle(r) == []
    assert not coz(b.iloc[:0])["gecerli"]


def test_hacim_yokken_hacim_cikarimi_yok():
    d = seri("yukselen", tohum=4)
    d["Volume"] = 0.0
    a = coz(d)
    if a["gecerli"]:
        m = yorum.kisa(a) + " ".join(q["metin"] for q in yorum.ayrinti(a) if "Hacim" in q["baslik"])
        assert a["profil"] is None and a["vwap"] is None and "hacim" not in a["kanit"]["oylar"]
        assert "yeterli değil" in m and "alış günlerinde" not in m


def test_kisa_yorum_uzunlugu_ve_degisim():
    d = seri("yukselen", tohum=6)
    a = coz(d)
    e = d.copy()
    e.iloc[-1, :4] *= .88
    b = coz(e)
    assert 38 <= yorum._kelime(yorum.kisa(a)) <= 58
    assert yorum.kisa(a) != yorum.kisa(b) and b["fiyat"] < a["fiyat"]
    assert len({yorum.kisa(coz(seri(t, tohum=q))).split("TEST")[1][:40] for t in ("yukselen", "dusen", "yatay", "oynak") for q in (1, 2, 3)}) >= 4


def test_aile_tek_oy():
    a = coz(seri("yukselen", tohum=7))
    assert set(a["kanit"]["oylar"]) <= {"yapi", "trend", "momentum", "hacim", "goreli"} and all(-1 <= v <= 1 for v in a["kanit"]["oylar"].values())


def test_sinavi_gecmeyen_kural_al_demez(monkeypatch):
    k = dict(karar="AL", kod="yukari", plan={}, neden="bütün şartlar tamam", eksik=[])
    monkeypatch.setattr(olasilik, "kural_gecti", lambda ad: False)
    assert motor._etiketle(k)["etiket"] == "GÖZLEM"
    monkeypatch.setattr(olasilik, "sonuc", lambda: {})
    assert olasilik.once_hangisi(1, 1) is None and olasilik.deginde(2, 1) is None and olasilik.degme(1, 1) is None


def test_duz_seride_formasyon_uydurulmaz():
    """Rastgele yürüyüşte tamamlanmış formasyon ender olmalı."""
    n = sum(any(q["durum"] == "tamamlandı" for q in coz(seri("oynak", tohum=t))["formasyon"]) for t in range(1, 21))
    assert n <= 8


def test_fiyat_adimi():
    for f in (3.337, 27.913, 63.07, 187.31, 1234.7):
        assert veri_motoru.adima_yuvarla(f, -1) <= f + 1e-9 <= veri_motoru.adima_yuvarla(f, 1) + 2e-9


def test_grafik_yalniz_motorun_fiyatlari():
    a = coz(seri("yukselen", tohum=8))
    v = grafik.veri(a)
    assert v["c"][-1] == round(a["fiyat"], 3) and len(v["sev"]) == len(a["seviyeler"]["direnc"]) + len(a["seviyeler"]["destek"])
    assert "__VERI__" not in grafik.html(a) and "http" not in grafik.html(a)


def test_ayni_veri_ayni_sonuc():
    d = seri("oynak", tohum=11)
    assert yorum.ayrinti(coz(d)) == yorum.ayrinti(coz(d))


def test_eski_motorla_ayrisma_aciklanir():
    from kurum import kiyas
    a = coz(seri("dusen", tohum=3))
    assert a["karar"]["etiket"] == "UZAK DUR"
    a = {**a, "sembol": "X.IS"}
    g = f"{a['tarih']:%Y-%m-%d}"
    eski = lambda k, gun=g: {"kararlar": [{"sembol": "X.IS", "giris": k, "gun": gun}]}
    sira = {"ilk_n": 5, "son": {"tarih": g, "liste": [{"sembol": "X.IS"}]}}
    assert len(kiyas.farklar(a, eski("BEKLE"), {})) == 1
    assert kiyas.farklar(a, eski("UZAK DUR"), {}) == []                         # aynı fikirdeyse sessiz
    assert kiyas.farklar(a, eski("BEKLE", "2001-01-01"), {}) == []             # eski kayıtla kıyas yok
    assert "Aylık ilk 5" in kiyas.farklar(a, {}, sira)[0]


def test_calisan_plan_tek_stop_gosterir(monkeypatch):
    """Yorumdaki stop ile karttaki stop aynı olmalı (22.12.2026'da TUPRS'ta 334,75 / 332,50 ayrışmıştı)."""
    from kurum import karar as KR, motor
    from kurum.bicim import f
    a = coz(seri("yukselen", tohum=2))
    p = dict(giris=a["fiyat"], stop=a["fiyat"] * .95, h1=a["fiyat"] * 1.1, h2=a["fiyat"] * 1.2, bolge=None)
    monkeypatch.setattr(KR, "karar", lambda *k: dict(karar="AL", kod="yukari", plan=p, neden="bütün şartlar tamam", eksik=[]))
    b = coz(seri("yukselen", tohum=2))
    c = b["senaryo"]["cekilme"]
    assert c["calisti"] == "yukari" and f"stop {f(c['stop'])}" in yorum.kisa(b)
    assert b["karar"]["etiket"] == ("AL" if b["karar"]["kanitli"] else "GÖZLEM")
