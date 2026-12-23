"""Grafiğin altındaki kısa plan (23.12.2026, kullanıcı isteği: "orası kesinlikle doğru olmalı")."""
import re

import pandas as pd
import pytest

from kurum import cumle, kutu, seviye
from kurum.bicim import bolge, f
from test_kurum_tutarlilik import coz, seri

N = r"(\d[\d.]*(?:,\d+)?)"
SAYI = lambda m: float(m.replace(".", "").replace(",", "."))


@pytest.fixture(scope="module")
def analizler():
    return [coz(seri(t, tohum=k), guc=g) for t in ("yukselen", "dusen", "yatay", "oynak") for k, g in ((1, 80.), (2, 50.), (3, 20.), (4, 80.), (5, 80.), (6, 80.))]


def test_alim_stop_satim_planla_ayni_ve_sirali(analizler):
    n = 0
    for a in analizler:
        m, pl = kutu.satirlar(a), a["anlam"]["planlar"]
        assert not a.get("cumle_hatasi") and all(m), a["ad"]
        al = [q for q in m if q.startswith("**Alım (")]
        pl = [p for p in pl if p["yakin"] or p.get("calisti")] or pl              # yakında plan varken uzaktaki yazılmaz
        assert len(al) == min(len(pl), kutu.PLAN) and (("**Alım:** şu an yok" in " ".join(m)) == (not pl))
        for q, p in zip(al, pl):
            n += 1
            en, st, h1, h2 = map(SAYI, re.search(rf"en çok {N}; \*\*stop\*\* {N}; \*\*satım\*\* yarısı {N}, kalanı {N}", q).groups())
            assert st < p["giris"] <= en < h1 <= h2
            assert [f(v) for v in (en, st, h1, h2)] == [f(p[k]) for k in ("giris_ust", "stop", "h1", "h2")]
            assert ("Burası uzak" in q) == (not p["yakin"] and not p.get("calisti"))
    assert n >= 8


def test_uzak_dur_alim_yeri_yazmaz(analizler):
    u = [a for a in analizler if a["karar"]["karar"] == "UZAK DUR"]
    assert len(u) >= 5
    for a in u:
        m = " ".join(kutu.satirlar(a))
        assert "yeni alım düşünmem" in m and "**Alım (" not in m
        assert cumle.hatalar("**Alım (kırılım):** 100 üstünde hacimli kapanırsa, ertesi açılışta en çok 101; **stop** 95; **satım** yarısı 110, kalanı 120.", a)


def test_destek_altta_direnc_ustte_ve_hicbiri_atlanmaz(analizler):
    for a in analizler:
        m = kutu.satirlar(a)
        for ad, yan in (("Destek", "destek"), ("Direnç", "direnc")):
            q, l = next(r for r in m if r.startswith(f"**{ad}:**")), a["seviyeler"][yan][:kutu.EN_COK]
            assert [q.index(bolge(b) + " (") for b in l] == sorted(q.index(bolge(b) + " (") for b in l) and (l or "kayıtlı" in q)
            assert all(b["ust"] <= a["fiyat"] + 1e-9 if yan == "destek" else b["alt"] >= a["fiyat"] - 1e-9 for b in l)


def test_bozulan_her_sayi_yakalanir(analizler):
    """Kutudaki tek bir fiyat %4 oynatılınca satır denetçiden geçmemeli."""
    n = kacan = 0
    for a in analizler:
        for q in kutu.satirlar(a)[1:]:
            for w in re.finditer(r"(?<![\d.,%])\d[\d.]*(?:,\d+)?", q):
                b = q[:w.start()] + f"{SAYI(w[0]) * 1.04:.2f}".replace(".", ",") + q[w.end():]
                n += 1
                kacan += not cumle.hatalar(b, a)
    assert n > 200 and kacan <= .02 * n, (n, kacan)                              # kaçan: bozulan sayı rastlantıyla başka bir gerçek bölgeye denk gelir


def test_gunun_yeni_dibi_sinanmis_destek_sayilmaz():
    """DOAS 23.12.2026: fiyat 96,90, günün dibi 96,65 yılın da dibi; 'destek 96,65 (zayıf)' yazıyordu."""
    d = seri("dusen", tohum=2)
    x = d.iloc[-251:]
    dip = float(x["Low"].iloc[:-5].min())
    y = x.copy()
    y.iloc[-1, y.columns.get_loc("Low")] = dip * .95
    assert seviye.yeni_uc(y, dip * .95, dip * .96, -1) and not seviye.yeni_uc(y, dip * .99, dip * 1.01, -1)
    assert not seviye.yeni_uc(y, dip * .8, dip * .85, -1)                         # hiç inilmemiş yer "yeni dip" değildir
    tepe = float(x["High"].iloc[:-5].max())
    y.iloc[-2, y.columns.get_loc("High")] = tepe * 1.05
    assert seviye.yeni_uc(y, tepe * 1.04, tepe * 1.05, 1) and not seviye.yeni_uc(y, tepe * .99, tepe * 1.01, 1)
    a = coz(d)
    assert isinstance(a["x"], pd.DataFrame) and all("yeni" in b for q in ("destek", "direnc") for b in a["seviyeler"][q])


def test_veri_yetmezse_kutu_bos():
    assert kutu.satirlar(coz(seri("yatay", tohum=1).tail(60))) == []


def test_uzak_durun_kalktigi_fiyat_yarinin_mumuyla_dogru():
    """ASELS 23.12.2026: karar 366,75 üstünde değişiyordu, kutu yalnız 373 yazıyordu. Yazılan fiyat yarının kapanışı eklenerek sınanır: fiyatın kendisinde uyarı sürer, hemen üstünde kalkar."""
    from kurum import motor, veri_motoru, yorum
    from olcum.kurum_tarama import denetle
    from test_kurum_tutarlilik import ENDEKS
    n = 0
    for tur in ("dusen", "oynak", "yatay"):
        for t in range(1, 13):
            d = seri(tur, tohum=t)
            a = coz(d, guc=80.)
            g = a["anlam"]["gorus"] if a["gecerli"] else None
            if not g or g["kalkar"] is None:
                continue
            v, m = g["kalkar"], " ".join(kutu.satirlar(a))
            assert a["karar"]["karar"] == "UZAK DUR" and f"dur uyarısı {f(v)} üstünde günlük kapanışla kalkar" in m and not a.get("cumle_hatasi")
            assert not g["doner"] or a["anlam"]["gun"] or f(v) in yorum.kisa(a)      # sert günde günün haberi önceliklidir
            assert cumle.hatalar(f"Uzak dur uyarısı {f(round(v * 1.05, 2))} üstünde günlük kapanışla kalkar.", a) and cumle.hatalar(f"Uzak dur uyarısı {f(round(v * .97, 2))} üstünde günlük kapanışla kalkar.", a)
            assert not [q for q in denetle(a) if "motorda olmayan fiyat" in q]          # akşam denetimi bu fiyatı yabancı saymaz
            sonuc = []
            for k in (v, veri_motoru.adima_yuvarla(v * 1.0001, 1)):
                y, g1 = d.iloc[-1:].copy(), d.index[-1] + pd.offsets.BDay(1)
                p = float(d["Close"].iloc[-1])
                y[["Open", "High", "Low", "Close"]] = [p, max(p, k), min(p, k), k]
                y.index = [g1]
                sonuc.append(motor.analiz(pd.concat([d, y]), ENDEKS, None, {"guc": 80.}, "DENEME.IS", simdi=pd.Timestamp(g1).to_pydatetime().replace(hour=20))["karar"]["karar"])
            assert sonuc[0] == "UZAK DUR" and sonuc[1] != "UZAK DUR", (tur, t, v, sonuc)
            n += 1
    assert n >= 3
    z = coz(seri("dusen", tohum=2), guc=10.)                                     # hisse en zayıf grupta: yön dönse de uyarı sürer, kalkar denmez
    assert z["anlam"]["gorus"] is None or z["anlam"]["gorus"].get("kalkar") is None


def test_kutu_dort_piyasada_dogru_dille_konusur():
    """23.12.2026: kriptoda "fiyatta en çok", hacmi güvenilmeyen altında "hacimli", etiketi GÖZLEM olan pazarda "uzak dur uyarısı" yazıyordu."""
    from kurum import pazar
    from test_kurum_kripto import _coz, _kripto
    say = dict(kripto=0, altin=0, uyari=0)
    try:
        for tur in ("yukselen", "dusen", "yatay", "oynak"):
            for t in range(1, 9):
                for s in ("BTC-USD", "GC=F", "AAPL", "DENEME.IS"):
                    a = _coz(_kripto(tur, t), s) if s == "BTC-USD" else coz(seri(tur, tohum=t), guc=80.) if s == "DENEME.IS" else motor_oku(seri(tur, tohum=t), s)
                    if not a["gecerli"]:
                        continue
                    m = kutu.satirlar(a)
                    b = " ".join(m)
                    assert all(m) and not a.get("cumle_hatasi"), (s, tur, t, a.get("cumle_hatasi"))
                    assert "fiyatta en çok" not in b and ("uzak dur uyarısı" not in b.lower() or a["karar"]["etiket"] == "UZAK DUR")
                    say["uyari"] += "şağı yön uyarısı" in b
                    if s == "BTC-USD":
                        assert "açılış" not in b
                        say["kripto"] += "yeni günün başında (03.00) en çok" in b
                    if s == "GC=F":
                        assert "hacimli" not in b
                        say["altin"] += "üstünde kapanış gelirse, ertesi açılışta en çok" in b
    finally:
        pazar.ayarla("bist")
    assert min(say.values()) >= 1, say


def motor_oku(d, s):
    from kurum import motor
    return motor.analiz(d, None, None, {}, s, simdi=pd.Timestamp(d.index[-1]).to_pydatetime().replace(hour=9) + pd.Timedelta(days=1), bist=False)
