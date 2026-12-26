"""Bugünün iki kilit fiyatı ve düne göre satırı (22.12.2026): yeni fiyat üretmez, yorumla aynı sayıyı söyler, değişimin gerçek nedenini yazar."""
import numpy as np
import pandas as pd
import pytest

from kurum import kilit, motor, veri_motoru, yorum
from kurum.bicim import f
from test_kurum_tutarlilik import ENDEKS, coz, seri


@pytest.fixture(scope="module")
def ikili():
    """[(bugün, dün)] — aynı seri bir gün kısaltılarak."""
    out = []
    for t in ("yukselen", "dusen", "yatay", "oynak"):
        for n in range(1, 7):
            d = seri(t, tohum=n)
            a = coz(d, guc=80.)
            out.append((a, kilit.dunku(a, d, ENDEKS, a["puanlar"])))
    return out


def test_dun_gercekten_bir_onceki_kapanis(ikili):
    for a, d in ikili:
        assert d["gecerli"] and d["tarih"] == a["x"].index[-2] and not d["veri"]["acik_mum"]


def test_yorumdaki_fiyatlarla_ayni(ikili):
    n = 0
    for a, _ in ikili:
        u, al, k = *kilit.satirlar(a), a["anlam"]["kilit"]
        assert not a.get("cumle_hatasi")
        if k["ust"]:
            assert f(k["ust"]["fiyat"]) in u and f(k["ust"]["fiyat"]) in yorum.kisa(a) and k["ust"]["fiyat"] > a["fiyat"]
        if k["alt"]:
            n += 1
            assert f(k["alt"]["fiyat"]) in al and k["alt"]["fiyat"] == a["anlam"]["asagi"]["fiyat"] and k["alt"]["fiyat"] <= a["fiyat"]
    assert n >= 10


def test_degisim_ve_nedeni_dogru(ikili):
    say = {}
    for a, d in ikili:
        m, dg = kilit.dunden(a, d), kilit.degisim(a, d)
        assert m.startswith("**Düne göre:**") and ("değişmedi" in m) == (not dg)
        for q in dg:
            if q["ne"] == "karar":
                assert a["karar"]["karar"] != d["karar"]["karar"]
                continue
            say[q["neden"]] = say.get(q["neden"], 0) + 1
            y = 1 if q["ne"] == "ust" else -1
            assert ((a["fiyat"] - q["eski"]) * y > 1e-9) == (q["neden"] == "gecildi") and f(q["eski"]) in m
            assert "fiyat orayı geçmedi" not in m                                # gün içi aşılmış olabilir; yalnız kapanış için söz verilir (YKBNK 23.12.2026)
            assert q["yeni"] is None or abs(q["eski"] - q["yeni"]) > .25 * a["okuma"]["atr"]
    assert sum(say.values()) >= 8 and len(say) >= 2, say


def _dogrula(d):
    return veri_motoru.dogrula(d, pd.Timestamp(d.index[-1]).to_pydatetime().replace(hour=20))[1]


def test_kayip_gun_donuk_fiyat_ve_bayat_endeks_soylenir():
    """Bozuk veri sınaması: bunların üçü de 'kalite iyi' diye geçiyordu."""
    d = seri("yatay", tohum=2)
    assert _dogrula(d)["kalite"] == "iyi"
    r = _dogrula(d.drop(d.index[-60:-40]))
    assert r["kalite"] == "orta" and any("fiyat yok" in n for n in r["notlar"]) and r["yeterli"]
    z = d.copy()
    z.iloc[-7:, [z.columns.get_loc(k) for k in ("Open", "High", "Low", "Close")]] = float(z["Close"].iloc[-8])
    r = _dogrula(z)
    assert r["kalite"] == "zayıf" and any("hiç oynamadı" in n for n in r["notlar"]) and r["yeterli"]
    z.iloc[-40:, [z.columns.get_loc(k) for k in ("Open", "High", "Low", "Close")]] = 50.0
    assert not _dogrula(z)["yeterli"]
    a = motor.analiz(d, ENDEKS[ENDEKS.index < d.index[-200]], None, {"guc": 80.}, "DENEME.IS", simdi=pd.Timestamp(d.index[-1]).to_pydatetime().replace(hour=20))
    assert not a["goreli"]["var"] and any("güncel değil" in n for n in a["veri"]["notlar"]) and "endeksten" not in yorum.kisa(a) and np.isfinite(a["fiyat"])


def test_ekranda_once_durum_sonra_iki_fiyat():
    """26.12.2026 sadeleşmesi: iki kilit fiyat artık Senaryolar kutularında, durum cümlesinin ve grafiğin arasında."""
    from pathlib import Path
    e = (Path(__file__).resolve().parents[1] / "kurum" / "ekran.py").read_text(encoding="utf-8")
    e = e[e.index("def teknik_ekrani"):]
    assert e.index("yorum.oz(a)") < e.index("kutu.senaryolar(a)") < e.index("grafik.html(") < e.index("kutu.plan_kartlari(a)") + 10_000 and "kilit.dunden(a" in e


def test_sinirin_altindaki_oran_sinirda_gorunmez():
    """SPY 16.09.2025: oran 1,48 iken 'yalnız 1,5 lira kazanç yeri var' yazıyordu; sınır zaten 1,5."""
    from kurum.bicim import oran
    assert [oran(v) for v in (1.484, 1.42, 1.5, 2.06, -.3, .97)] == ["1,48", "1,4", "1,5", "2,1", "0,0", "1,0"]


def test_hedef_esikle_ayni_kademeye_dusmez():
    """BTCIM 27.04.2023: kuruşluk fiyatta kırılım eşiği de ilk hedef de 1,13 yazıyordu."""
    q = motor._yol(1, "kirilim", "Kırılım", "", 1.13, [1.13, 1.18], 1.09, -1)
    assert q["hedef"] == [1.18] and motor._yol(-1, "asagi", "x", "", 1.07, [1.07, 1.05], None, 1)["hedef"] == [1.05]
    assert motor._yol(1, "calisan", "x", "", 1.13, [1.13], 1.09, -1)["hedef"] == [1.13]


def test_kazanci_yetmeyen_yer_alim_yeri_diye_anlatilmaz(ikili):
    from kurum import anlatim
    n = 0
    for a, _ in ikili:
        b = a["birincil"]
        if b and b["tur"] == "cekilme" and not b["ara"] and not [p for p in a["anlam"]["planlar"] if p["kod"] == "cekilme"]:
            n += 1
            assert "Peşinden koşmam" not in " ".join(anlatim.anlat(a))
    assert not any(a.get("cumle_hatasi") for a, _ in ikili)
