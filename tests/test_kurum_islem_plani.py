"""İşlem planı kartı: yeni fiyat üretmez, sınanan kuralı yazar."""
import re
from datetime import date

import pytest

import olcum.kurum_testi as KT
from kurum import islem_plani as P
from kurum.bicim import f
from olcum.kurum_tarama import fiyatlar
from test_kurum_tutarlilik import coz, seri


@pytest.fixture(scope="module")
def analizler():
    return [coz(seri(t, tohum=n)) for t in ("yukselen", "dusen", "yatay", "oynak") for n in range(1, 6)]


def test_sure_sinavla_ayni():
    assert P.SURE == KT.SURE


def test_fiyatlar_motordan_gelir_ve_kartla_ayni(analizler):
    n = 0
    for a in analizler:
        izin = {f(v) for v in fiyatlar(a)}
        ad = dict(P.adimlar(a, None, date(2026, 12, 22)))
        for p in P.planlar(a):
            n += 1
            assert p["uygun"] and p["stop"] < p["tetik"] < p["h1"] <= p["h2"]
            st = next(v for k, v in ad.items() if k.startswith("Stop"))
            assert any(f(p["stop"]) in m for m in st) and any(f(p["h1"]) in m and f(p["h2"]) in m for m in ad["Satış"])
        assert all(f(v) in izin for v, _ in P.dikkat(a))
        v = [q for q, _ in P.dikkat(a)]
        assert v == sorted(set(v), reverse=True)
        metin = " ".join(m for l in ad.values() for m in l)
        assert not re.search(r"kesin kazan|garanti|mutlaka|\bAL\b", metin)
    assert n >= 5


def test_uzak_dur_plan_yazmaz(analizler):
    u = [a for a in analizler if a["karar"]["karar"] == "UZAK DUR"]
    assert u
    for a in u:
        b = [k for k, _ in P.adimlar(a, None, date(2026, 12, 22))]
        assert P.planlar(a) == [] and not any(k.startswith(("Alım şartı", "Satış")) for k in b) and "Yeni alım yok" in P.adimlar(a)[0][1][0]


def test_bilanco_uyarisi():
    assert "Dikkat" in P._bilanco(date(2027, 1, 5), date(2026, 12, 22))
    assert "görünmüyor" in P._bilanco(date(2027, 2, 12), date(2026, 12, 22))
    assert "KAP" in P._bilanco(None, date(2026, 12, 22)) and "kaynakta yok" in P._bilanco(date(2026, 12, 1), date(2026, 12, 22))


def test_stop_her_yerde_deginceyle_anlatilir(analizler):
    """Kart, yorum ve anlatım plan stopunu 'altında günlük kapanış' diye anlatmaz: sınav fiyat değince çıkar."""
    from kurum import anlatim, yorum
    for a in analizler:
        t = " ".join(q["metin"] for q in yorum.ayrinti(a)) + " ".join(anlatim.anlat(a))
        assert not re.search(r"[Ss]top [\d.,]+ altında", t)


def test_plan_ile_yorum_celismez(analizler):
    """22.12.2026 plan okuması: %1 kayıp sözü en geç girişte de tutar; stopun altındaki fiyata 'ilk uyarı' denmez; UZAK DUR'da yorum alım yeri vermez."""
    from kurum import anlatim, yorum
    from kurum.risk import _oran
    from kurum.veri_motoru import adima_yuvarla
    n = dict(plan=0, dar=0, gec=0, uzak=0, bos=0)
    for a in analizler + [coz(seri(t, tohum=k), guc=g) for t in ("yukselen", "oynak") for k in range(6, 14) for g in (20., 80.)]:
        k, u, pl = yorum.kisa(a), " ".join(anlatim.anlat(a)), P.planlar(a)
        metin = " ".join(m for _, l in P.adimlar(a, None, date(2026, 12, 22)) for m in l)
        for p in pl:
            n["plan"] += 1
            assert p["en_cok_kayip"] <= .01 * a["sermaye"] + .5 and p["lot"] * p["giris_ust"] <= .2 * a["sermaye"] + .5
            assert p["giris_ust"] == p["giris"] or _oran(p["giris_ust"], p["stop"], p["h1"], p["h2"]) >= 1
            assert abs(adima_yuvarla(p["giris_ust"]) - p["giris_ust"]) < 1e-6
            if p["ilk_dar"]:
                n["dar"] += 1
                assert "asıl kazanç ikinci satışa bağlı" in metin
        dn = next((q for q in (a["birincil"], a["ikincil"]) if q and q["yon"] < 0), None)
        if dn and any(p["kod"] != "yukari" and dn["tetik"] < p["stop"] - 1e-9 for p in pl):
            n["gec"] += 1
            assert "ilk uyarı" not in k and not any("ilk uyarı" in m for _, m in P.dikkat(a))
        asg, dk = a["senaryo"]["asagi"], P.dikkat(a)
        for v, m in dk:                                                             # "ilk uyarı" gerçekten ilk olmalı: desteğin kaybından ve stoptan yukarıda ya da aynı yerde
            assert "ilk uyarı" not in m or not asg or v >= asg["kayip"] - 1e-9
        if a["karar"]["karar"] == "UZAK DUR":
            n["uzak"] += 1
            assert "Peşinden koşmam" not in u and "alım yeri" not in k
            assert "Orası da kırılırsa" not in u                                      # fiyatı söylenmemiş yere "orası" denmez (SAHOL)
        elif not pl and a["karar"]["karar"] == "BEKLE":
            n["bos"] += 1
            assert "kırılım onayını" not in k
    assert n["plan"] >= 10 and n["uzak"] >= 5 and n["dar"] and not n["gec"], n                      # 22.12.2026: uyarı fiyatı artık hiçbir planın stopunun altına düşmez


def test_fiyata_esit_destek_yanlis_uyari_vermez():
    """SASA 22.12.2026: kaynak 1,26 yerine 1,2599999 verdi, ekranda boşuna 'tutarlılık kontrolü kaldı' uyarısı çıkıyordu."""
    from kurum import saglama
    a = coz(seri("yatay", tohum=2))
    ds = a["seviyeler"]["destek"]
    ds[0] = {**ds[0], "alt": a["fiyat"] + 1e-8, "ust": a["fiyat"] + 1e-8}
    assert next(q for q in saglama.kontrol(a) if q["ad"].startswith("Dirençler fiyatın üstünde"))["tamam"]
    ds[0] = {**ds[0], "alt": a["fiyat"] * 1.01, "ust": a["fiyat"] * 1.02}
    assert not next(q for q in saglama.kontrol(a) if q["ad"].startswith("Dirençler fiyatın üstünde"))["tamam"]
