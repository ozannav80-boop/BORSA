"""Fırsat alarmı (firsat_bulut.py). Ağsız: üretilmiş seriler ve sahte gönderim."""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

import firsat_bulut as F
from test_kurum_tutarlilik import ENDEKS, coz, seri

KOK = Path(__file__).resolve().parents[1]
BUGUN = date(2026, 12, 21)


@pytest.fixture(scope="module")
def planli():
    """Son kapanışında (18.12.2026) planı olan analizler."""
    out = []
    for t in ("yukselen", "yatay", "oynak"):
        for n in range(1, 14):
            a = coz(seri(t, tohum=n), guc=80.)
            if a["gecerli"] and a["karar"]["karar"] != "UZAK DUR" and a["anlam"]["planlar"]:
                out.append(a)
    assert len(out) >= 5
    return out


def _mum(son, dus=None, yuk=None):
    return dict(Close=son, Low=min(son, dus or son), High=max(son, yuk or son))


def _ilk(planli, kod):
    for a in planli:
        for p in a["anlam"]["planlar"]:
            if p["kod"] == kod and not p.get("calisti") and not p.get("son_calisti"):
                return a, p
    pytest.skip(f"{kod} planı çıkmadı")


def test_alim_yerine_gelince_haber_stop_altinda_ve_uzaklasinca_yok(planli):
    a, p = _ilk(planli, "cekilme")
    o = F.olay(a, _mum(p["tetik"]), a, BUGUN)
    assert o == dict(tur="yer", plan=p)
    assert F.olay(a, _mum(p["stop"]), a, BUGUN) is None                                  # stopun altında alım yeri haberi olmaz
    o = F.olay(a, _mum(p["giris_ust"] * 1.03, dus=p["tetik"]), a, BUGUN)
    assert o is None or o["plan"]["kod"] != "cekilme"                                    # değip hızla uzaklaştı


def test_kirilim_haberi_fiyat_ustundeyken_gelir(planli):
    a, p = _ilk(planli, "yukari")
    assert F.olay(a, _mum(p["tetik"]), a, BUGUN) == dict(tur="kirilim", plan=p)
    o = F.olay(a, _mum(p["tetik"] * .995, yuk=p["tetik"] * 1.01), a, BUGUN)
    assert o is None or o["tur"] != "kirilim"                                            # aşıp geri döndü


def test_su_anki_fiyatla_plan_kalmadiysa_haber_gelmez(planli):
    """BIMAS 25.12.2026: aynı mesaj hem "alım yerine geldi" hem "kazancı riskine değen bir alım yeri yok" diyordu."""
    a, p = _ilk(planli, "cekilme")
    c = {**a, "anlam": {**a["anlam"], "planlar": []}}
    assert F.olay(a, _mum(p["tetik"]), c, BUGUN) is None and F.olay(a, _mum(p["tetik"]), a, BUGUN)


def test_uzak_dur_ve_gecersiz_analizden_haber_gelmez(planli):
    a, p = _ilk(planli, "cekilme")
    u = {**a, "karar": {**a["karar"], "karar": "UZAK DUR"}}
    assert F.olay(u, _mum(p["tetik"]), a, BUGUN) is None and F.olay(a, _mum(p["tetik"]), u, BUGUN) is None
    assert F.olay({"gecerli": False}, _mum(1), a, BUGUN) is None


def test_sart_kapanista_yalniz_o_gun_ve_sabah_yeniden_yazilmaz(planli):
    a, p = _ilk(planli, "cekilme")
    b = {**a, "anlam": {**a["anlam"], "planlar": [{**p, "calisti": "cekilme"}]}}
    g = a["tarih"].date()
    assert F.olay(b, None, b, g)["tur"] == "geldi" and F.olay(b, None, b, g + timedelta(days=1)) is None      # tatil günü
    assert F.olay(a, None, a, g) is None and F.olay(b, _mum(p["tetik"]), b, g + timedelta(days=3)) is None


def test_mesajda_plan_senaryo_ve_uyari_var_fiyatlar_motorunkiyle_ayni(planli):
    say = 0
    for a in planli:
        for p in a["anlam"]["planlar"]:
            for t in ("yer", "kirilim", "geldi"):
                if (t == "kirilim") != (p["kod"] == "yukari") and t != "geldi":
                    continue
                m = F.mesaj(a, a, dict(tur=t, plan=p))
                say += 1
                assert all(F.f(p[k]) in m for k in ("stop", "h1", "h2", "giris_ust")) and "**" not in m and "None" not in m and "nan" not in m
                assert "• Yükselirse:" in m and "• Düşerse:" in m and F.UYARI in m and "Yatırım tavsiyesi değildir." in m and len(m) < 4096
                assert ("Gün bitmedi" in m) == (t != "geldi") and "lot" not in m.lower()        # adet ve para yazılmaz
                assert not re.search(r"kesin|garanti|kaçırma|hemen al", m, re.I)
    assert say >= 8


def _sahte(monkeypatch, sonuc):
    """sonuc: {sembol: (k, c, olay)}; liste.coz ve olay sabitlenir, seçme ve kayıt gerçek kodla çalışır."""
    monkeypatch.setattr(F.liste, "coz", lambda t, s, canli=False: sonuc[s][1 if canli else 0])
    monkeypatch.setattr(F, "olay", lambda k, m, c, b: sonuc[k["sembol"]][2])
    monkeypatch.setattr(F, "mesaj", lambda k, c, o: f"{k['sembol']} {o['tur']}")
    return dict(fiyat={s: pd.DataFrame({"Close": [1.]}) for s in sonuc}, anlar={s: 1 for s in sonuc})


def _a(s, neden="x", gun=BUGUN):
    return dict(sembol=s, gecerli=True, tarih=pd.Timestamp(gun), karar=dict(neden=neden))


def _o(tur="yer", kod="cekilme", uzak=.01):
    return dict(tur=tur, plan=dict(kod=kod, uzaklik=uzak))


def test_tekrar_yok_sinir_var_aksam_ozeti_bir_kez(monkeypatch):
    s = {f"H{i}.IS": (_a(f"H{i}.IS"), _a(f"H{i}.IS", F.yakin.YALNIZ_SART if i == 8 else "x"), _o(uzak=i / 100)) for i in range(9)}
    t, d, g = _sahte(monkeypatch, s), {"haber": {}}, []
    F.tur(t, d, g.append, BUGUN)
    assert g[0] == "H8.IS yer" and len(g) == F.EN_COK + 1 and "3 hisse daha" in g[-1]      # yalnız fiyatı beklenen önce
    g.clear()
    F.tur(t, d, g.append, BUGUN)
    assert g == []                                                                       # yarım saat sonra aynı haber gelmez
    s["H0.IS"] = (s["H0.IS"][0], s["H0.IS"][1], _o("geldi"))
    for i in range(1, 9):
        s[f"H{i}.IS"] = (*s[f"H{i}.IS"][:2], None)
    t["anlar"] = {}
    F.tur(t, d, g.append, BUGUN)
    assert g[0] == "H0.IS geldi" and len(g) == 2 and "H8" in g[1] and "H0" not in g[1] and "alım yok" in g[1]
    g.clear()
    F.tur(t, d, g.append, BUGUN)
    assert g == []
    s["H0.IS"] = (_a("H0.IS"), _a("H0.IS"), _o())
    F.tur(t, d, g.append, BUGUN + timedelta(days=F.ARA_GUN))
    assert g == ["H0.IS yer"]


def test_gun_bitmeden_aksam_ozeti_gelmez(monkeypatch):
    s = {"H.IS": (_a("H.IS", gun=BUGUN - timedelta(days=3)), _a("H.IS"), None)}
    t, g = _sahte(monkeypatch, s), []
    t["anlar"] = {}                                                                      # anlık fiyat gelmedi ama motorun son kapanışı bugün değil
    F.tur(t, {"haber": {"H.IS|cekilme|yer": str(BUGUN)}}, g.append, BUGUN)
    assert g == []


def test_gonderilemeyen_haber_kayda_gecmez_giden_gecer(monkeypatch, tmp_path, capsys):
    s = {k: (_a(k), _a(k), _o(uzak=u)) for k, u in (("A.IS", .01), ("B.IS", .02))}
    t = _sahte(monkeypatch, s)
    t["fiyat"] = {**t["fiyat"]}
    g = []

    class T:
        def __init__(self, a, s):
            pass

        def gonder(self, m):
            if len(g) == 1:
                raise F.AB.Hata("Telegram sendMessage: HTTP 500")
            g.append(m)
    monkeypatch.setattr(F.AB, "Telegram", T)
    monkeypatch.setattr(F, "EN_AZ_HISSE", 1)
    monkeypatch.setattr(F, "DURUM", tmp_path / "d.json")
    monkeypatch.setattr(F.durum_oku, "__defaults__", (tmp_path / "d.json",))
    monkeypatch.setattr(F.liste, "topla", lambda c: t)
    monkeypatch.setattr(F.sys, "argv", ["x"])
    monkeypatch.setenv("TELEGRAM_ANAHTAR", "123456789:" + "A" * 35)
    monkeypatch.setenv("TELEGRAM_SOHBET", "4242")
    assert F.main() == 1 and list(json.loads((tmp_path / "d.json").read_text())["haber"]) == ["A.IS|cekilme|yer"]
    c = capsys.readouterr().out
    assert "4242" not in c and "AAAA" not in c
    monkeypatch.setattr(F, "EN_AZ_HISSE", 3)
    assert F.main() == 1 and "Veri eksik" in capsys.readouterr().out
    monkeypatch.delenv("TELEGRAM_SOHBET")
    assert F.main() == 0


def test_bozuk_durum_dosyasi_ve_is_akisi(tmp_path):
    (tmp_path / "x").write_text("[1]", encoding="utf-8")
    assert F.durum_oku(tmp_path / "x") == {"haber": {}} == F.durum_oku(tmp_path / "yok")
    m = (KOK / ".github" / "workflows" / "firsat-alarmi.yml").read_text(encoding="utf-8")
    assert "contents: read" in m and "write" not in m and "pull_request" not in m and "secrets.TELEGRAM_ANAHTAR" in m
    assert "firsat_durum.json" in (KOK / ".gitignore").read_text(encoding="utf-8")
    assert datetime.now(F.AB.TR).utcoffset() == timedelta(hours=3)
