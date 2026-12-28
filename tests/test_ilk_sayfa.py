"""25.12.2026, kullanıcı isteği: ilk sayfada aynı şeyi anlatan çok cümle vardı. Kart, analist anlatımı ve kısa plan birbirini tekrarlamaz; uzaktaki eski seviye "sıradaki yer" diye yazılmaz."""
import json
import re
from pathlib import Path

import pytest

from kurum import anlatim, cumle, grafik, islem_plani, kilit, kutu, yorum
from kurum.bicim import f
from test_kurum_tutarlilik import coz, seri

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def analizler():
    l = [coz(seri(t, tohum=k), guc=g) for t in ("yukselen", "dusen", "yatay", "oynak") for k, g in ((1, 80.), (2, 50.), (3, 20.), (4, 80.), (5, 80.), (6, 80.))]
    return [a for a in l if a["gecerli"]]


def test_uc_bolum_kisa_ve_birbirini_tekrarlamaz(analizler):
    for a in analizler:
        kart, an, pl = yorum.oz(a), " ".join(anlatim.oz(a)), " ".join(kutu.ekran(a))
        assert kart and an and pl and not a.get("cumle_hatasi"), (a["ad"], a.get("cumle_hatasi"))
        assert yorum._kelime(kart) <= 35 and yorum._kelime(an) <= 95
        uzun = yorum._kelime(" ".join([yorum.kisa(a), *anlatim.anlat(a), *kutu.satirlar(a)]))
        assert yorum._kelime(f"{kart} {an} {pl}") < .75 * uzun
        c = [q for m in (kart, an, pl) for q in cumle.BOL.split(m) if len(q) > 25]
        assert len(c) == len(set(c))
        for m in (kart, an):                                                     # alım, stop ve satış yalnız Kısa plan'da
            assert not re.search(r"\bstop\b|hedef|bakacağım yer|bakılacak yer|sonraki destek", m, re.I), m


def test_kisaltilan_hicbir_sey_kaybolmadi(analizler):
    """Uzun anlatım Ayrıntılı analiz'de durur; kutuda yalnız başlığın tekrarı düşer; işlem planında düşen satırlar Sorular'da ya da kutuda vardır."""
    e = (KOK / "kurum" / "ekran.py").read_text(encoding="utf-8")
    g = e[e.index("def teknik_ekrani"):e.index("def temel_ekrani")]
    assert not [k for k in ("anlatim.anlat(a)", "anlatim.oz(a)", "sorular.cevaplar(a)", "_islem_plani(a") if k in g] and g.count("_bilanco_gunu(") == 1      # 26.12.2026: ekrandan kalktı; metinler PDF'te ve denetimde
    for a in analizler:
        t, k = kutu.satirlar(a), kutu.ekran(a)
        assert k == (t if a["anlam"]["planlar"] else t[1:])
        hepsi, ek = dict(islem_plani.adimlar(a)), dict(islem_plani.ekran(a))
        assert set(hepsi) - set(ek) <= ({"Ne olursa yeniden bakılır?", "Elinde varsa"} if not a["anlam"]["planlar"] else set())


def test_uzaktaki_eski_seviye_siradaki_yer_sayilmaz(analizler):
    """MAVI 25.12.2026: kart "24,80 altında sıradaki yer 14,86" (%40 aşağıda), hemen altındaki yorum "yakın destek yok" diyordu; grafiğin 20 günlük oku da oraya gidiyordu."""
    n = 0
    for a in analizler:
        d = a["anlam"]["kilit"]["alt"]
        for bosluk in (False, True):
            if not d or d["hedef"] is None:
                continue
            m = kilit.sirada({**d, "bosluk": bosluk}, a["fiyat"])
            assert ("sıradaki yer" in m) != bosluk and f(d["hedef"]) in m
            n += bosluk
        q = grafik.veri(a)
        for y in (q["birincil"], q["ikincil"]):
            assert not y or not y["bosluk"] or y["yon"] < 0
        if d and d["bosluk"] and d["hedef"] is not None:
            assert "altında yakın destek yok" in kilit.satirlar(a)[1] and "altında yakın destek yok" in " ".join(kutu.satirlar(a))
    assert n >= 5


def test_yakin_destek_varken_yok_denirse_yakalanir(analizler):
    say = 0
    for a in analizler:
        d = a["anlam"]["kilit"]["alt"]
        if d and d["hedef"] is not None and not d["bosluk"]:
            say += 1
            assert cumle.hatalar(f"**Aşağıda {f(d['fiyat'])}** (%−1,0): altında günlük kapanış ilk uyarıdır" + kilit.sirada({**d, "bosluk": True}, a["fiyat"]), a)
    assert say >= 5


def test_gozden_gecirme_fiyati_acik_yazilir(analizler):
    """ULKER 25.12.2026: "en yakını 38,30; elinde olan için gözden geçirme yeri orasıdır" %33 aşağıyı gösteriyordu; kastedilen 54,30'du."""
    for a in analizler:
        m = " ".join(anlatim.anlat(a))
        assert "yeri orasıdır" not in m and "orada yeniden düşünürdüm" not in m and "fikri orada bırakırım" not in m


def test_grafikte_direnci_iki_kez_yazmaz():
    s = (KOK / "kurum" / "grafik.html").read_text(encoding="utf-8")
    assert "+' direnci var" not in s and s.count("esc(k.arada)+' var)'") == 1


def test_sade_grafikte_senaryo_metni_ucuncu_kez_yazmaz():
    """26.12.2026, kullanıcı isteği: aynı senaryo Senaryolar ve Plan kutularında da var. Metin silinmedi; Analist ve Hepsi açık görünümlerinde durur."""
    s = (KOK / "kurum" / "grafik.html").read_text(encoding="utf-8")
    assert "if($('yol'))$('yol').hidden=s;" in s and "Birincil senaryo" in s and "Analist" in s


def test_baslik_ile_kisa_plan_ayni_seyi_soyler(analizler):
    """BIMAS 25.12.2026: başlık "alım yeri henüz çalışmadı", kısa plan "alım yeri yok" diyordu."""
    for a in analizler:
        assert a["anlam"]["planlar"] or a["karar"]["neden"] != "alım yeri henüz çalışmadı"
        json.dumps(grafik.veri(a), default=float)


def test_olagan_aralik_satiri_dogru_ve_bozulunca_yakalanir(analizler):
    """25.12.2026, kullanıcı onayı: karta tek satır. Aralık fiyatı kapsar; dışında kalan satış yeri eksiksiz söylenir; sınav 20 gün sonraki KAPANIŞI ölçtüğü için öyle yazar."""
    n = 0
    for a in analizler:
        m = kutu.aralik(a)
        assert m and not a.get("cumle_hatasi") and "20 gün sonraki kapanış" in m and "yön söylemez" in m
        alt, ust = map(cumle.sayi, re.search(r"aralık ([\d.,]+)–([\d.,]+)\*\*", m).groups())
        assert alt < a["fiyat"] < ust
        for p in kutu._yazilan(a["anlam"]["planlar"]):
            for v in (p["h1"], p["h2"]):
                n += v > ust
                assert (f(v) in m.split("söylemez).")[1]) == (v > ust)
        assert cumle.hatalar(m.replace(f(ust), f(round(ust * 1.03, 2))), a) and cumle.hatalar(m.replace(f(alt), f(round(alt * .97, 2))), a)
        assert cumle.hatalar(f"Kısa plandaki satış yeri {f(round(a['fiyat'] * 1.001, 2))} bunun üstünde.", a)
    assert n >= 1
    e = (KOK / "kurum" / "ekran.py").read_text(encoding="utf-8")
    assert e.count("kutu.aralik(a)") == 1


def test_olagan_aralik_sinanmayan_pazarda_yazilmaz():
    from kurum import motor, pazar
    d = seri("yukselen", tohum=1)
    try:
        a = motor.analiz(d, None, None, {}, "AAPL", simdi=d.index[-1].to_pydatetime().replace(hour=9) + __import__("datetime").timedelta(days=1), bist=False)
        assert a["gecerli"] and kutu.aralik(a) == ""
    finally:
        pazar.ayarla("bist")


def test_plan_yokken_grafik_stop_ve_hedef_demez(analizler):
    """BIMAS 25.12.2026: Plan kutusu "alım şu an yok" derken grafikte "stop 389,75, hedef 403" yazıyordu."""
    for a in analizler:
        v = grafik.veri(a)
        assert not v["planli"] or v["birincil"]["tetik"] in [p["tetik"] for p in a["anlam"]["planlar"]]
        if not a["anlam"]["planlar"]:
            assert v["planli"] is False
    s = (KOK / "kurum" / "grafik.html").read_text(encoding="utf-8")
    assert "b.stop!=null&&D.planli?'stop'" in s and "b.yon>0&&D.planli?'hedef '" in s
