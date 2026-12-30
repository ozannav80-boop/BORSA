"""30.12.2026, kullanıcı: "bizim motoru da analiste benzetsene". Kartta ekran analisti gibi tek söyleyiş: tek kapı ve elinde olan için tek fiyat. Karar ve plan fiyatı değişmez."""
import collections
import re

import pytest

from kurum import cumle, kutu, pazar
from kurum.bicim import f
from test_kurum_tutarlilik import coz, seri

KAPI = {"kirilim": "bakacağım yer", "gec": "Kovalamam", "bolgede": "görmeden almam", "sisti": "dinlenmeden almam", "alti": "plan çalışmaz", "geldi": "Şart geldi"}


@pytest.fixture(scope="module")
def analizler():
    l = [coz(seri(t, tohum=k), guc=80.) for t in ("yukselen", "dusen", "yatay", "oynak") for k in range(1, 26)]
    return [a for a in l if a["gecerli"]]


def test_soz_planin_haliyle_ve_fiyatiyla_ayni(analizler):
    say = collections.Counter()
    for a in analizler:
        m, n = kutu.kisaca(a), a["anlam"]
        tr = n["trade"]
        assert m.startswith("**Kısaca:** ") and len(m.split()) <= 26 and not a.get("cumle_hatasi"), (m, a.get("cumle_hatasi"))
        if tr:
            p = tr[0]
            assert KAPI[p["hal"]] in m and f({"kirilim": p["tetik"], "geldi": p["giris_ust"]}.get(p["hal"], p["giris"])) in m
            say[p["hal"]] += 1
            iki = p["hal"] == "kirilim" and next((q for q in tr[1:] if q["kod"] != "yukari"), None)
            assert ("geçilmezse" in m) == bool(iki) and (not iki or f(iki["giris"]) in m) and ("alım yok" in m) == (p["hal"] == "kirilim" and not iki)
            say["iki"] += bool(iki)
        else:
            assert "Alım sinyali yok" in m or "Yakında alım yeri yok" in m
            say["yok"] += 1
            v = re.search(r"yok; ([\d.,]*\d) üstünde kapanmadan", m)                # Plan bölümü "yeniden bakarım" diyorsa aynı fiyat
            assert "yeniden bakarım" not in kutu.plansiz(a) or v and v[1] in kutu.plansiz(a)
        d = n["kilit"]["alt"]
        elde = re.search(r"Elimde olsa ([\d.,]*\d)", m)
        assert bool(elde) == bool(d and n["alis_altta"] is None and n["satis_yeri"] != "plan") and (not elde or elde[1] == f(d["fiyat"]))
    assert say["kirilim"] and say["iki"] and say["yok"] and len(say) >= 4, say


def test_yanlis_fiyat_ve_yanlis_hal_yakalanir(analizler):
    say = collections.Counter()
    for a in analizler:
        m = kutu.kisaca(a)
        for v in re.findall(cumle.N, m):
            b = m.replace(v, f(cumle.sayi(v) * 1.31), 1)
            assert cumle.hatalar(b, a), b
            say["fiyat"] += 1
        if a["anlam"]["trade"] and a["anlam"]["trade"][0]["kod"] == "guclu" or a["anlam"]["planlar"] and a["karar"]["karar"] != "UZAK DUR":
            assert "kısaca sinyal yok" in [q for q, _ in cumle.hatalar("Alım sinyali yok.", a)]
            say["hal"] += 1
    assert say["fiyat"] >= 60 and say["hal"] >= 5, say


def test_kesin_soz_yok_ve_endekste_yazilmaz(analizler):
    from kurum import motor
    for a in analizler:
        assert not re.search(r"\b(kesin|garanti|mutlaka|kazandırır|alın|satın)\b", kutu.kisaca(a), re.I)
    try:
        assert kutu.kisaca(motor.analiz(seri("yatay", tohum=1), None, None, {}, "XU100.IS", bist=False)) == ""
    finally:
        pazar.ayarla("bist")


def test_ustte_direnc_varken_engel_kalmaz_denmez():
    """OYAKC 14.07.2023: 14,30'un üstünde 14,58 direnci varken "üstte kayıtlı engel kalmaz" yazılıyor, denetçi satırı siliyordu."""
    from kurum import anlam, kilit
    n = 0
    for t in ("yukselen", "dusen", "yatay", "oynak"):
        for k in range(1, 16):
            a = coz(seri(t, tohum=k))
            if not a["gecerli"] or not a["seviyeler"]["direnc"]:
                continue
            kp = next((q for q in (a["birincil"], a["ikincil"], a["yollar"].get("kirilim")) if q and q["tur"] == "kirilim"), None)
            if not kp:
                continue
            eski, kp["hedef"] = kp["hedef"], []
            u = anlam._kilit(a, a["anlam"]["asagi"])["ust"]
            kp["hedef"] = eski
            ust = [b["alt"] for b in a["seviyeler"]["direnc"] if b["alt"] > kp["tetik"] + 1e-9]
            assert u["hedef"] == min(ust, default=None)
            n += bool(ust)
        assert all(kilit.satirlar(a)) if a["gecerli"] else True
    assert n >= 3
