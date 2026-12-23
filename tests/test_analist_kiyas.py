"""23.12.2026: analistin 8 grafiğiyle kıyasta 91 göstergenin hepsi tuttu; yanıltan, cümle kuran koddaki dört kök nedendi. Her biri burada sınanır."""
import pytest

from kurum import anlam, anlatim, cumle, gucler, islem_plani, kilit, yorum
from kurum.bicim import direncler, f
from test_kurum_tutarlilik import coz, seri


@pytest.fixture(scope="module")
def analizler():
    return [coz(seri(t, tohum=k), guc=80.) for t in ("yukselen", "dusen", "yatay", "oynak") for k in range(1, 9)]


def _hacimli(t, k, kat, artis):
    d = seri(t, tohum=k)
    d.iloc[-1, d.columns.get_loc("Volume")] = kat * d["Volume"].iloc[-21:-1].mean()
    c = float(d["Close"].iloc[-2]) * (1 + artis)
    d.loc[d.index[-1], ["Open", "High", "Low", "Close"]] = [float(d["Close"].iloc[-2]) * (1 + artis / 5), c * 1.004, float(d["Close"].iloc[-2]) * (1 + artis / 6), c]
    return coz(d, guc=80.)


def test_buyuk_hacim_tek_esik():
    """ISCTR: %8,7 yükseliş 2,1 kat hacimle geldi; bir dosya 2'yi, öteki 2,5'i 'büyük' saydığı için yorum susuyor, 'hacim destek vermiyor' diyordu."""
    assert gucler.BUYUK_HACIM is anlam.BUYUK_HACIM
    n = destek = 0
    for t in ("yukselen", "dusen", "yatay", "oynak"):
        for k in range(1, 6):
            a = _hacimli(t, k, 2.1, .087)
            ks, an = yorum.kisa(a), " ".join(anlatim.anlat(a))
            assert a["hacim"]["buyuk"][-1]["tarih"] == a["tarih"] and not a.get("cumle_hatasi"), (t, k)
            assert "olağanın 2,1 katı" in an and "ama hacim henüz net destek vermiyor. Son" not in an, (t, k)
            n += "hacim olağanın 2,1 katıydı" in ks
            b = {**a, "hacim": {**a["hacim"], "oy": .1}, "momentum": {**a["momentum"], "oy": .6, "rsi": 60.}}      # 20 günlük hacim kararsız, son gün büyük
            g = anlatim._guc(b)
            destek += "hacim desteği son gün geldi: olağanın 2,1 katı" in g and "tek gün yön söylemez" not in g and not cumle.hatalar(g, b)
            assert "olağanın 1,8" not in " ".join(anlatim.anlat(_hacimli(t, k, 1.8, .087)))
    assert n >= 10 and destek == 20


def test_bandin_ucundaki_kapanis_disinda_sayilmaz(analizler):
    """ISCTR: kapanış 12,21, bant 12,205 iken 'bandın (12,21) dışında kapandı' yazıyordu."""
    for a in analizler:
        o, at = a["okuma"]["ort"], a["okuma"]["atr"]
        yer = lambda v: anlam.bant_yeri({**a, "fiyat": v})
        assert [yer(o["BBU"] + q * at) for q in (.3, .05, -.05)] == ["ust", "ust_ucu", "ust_ucu"] and yer(o["BBL"] - .3 * at) == "alt" and yer(o["BBL"] + .05 * at) == "alt_ucu"
        assert yer((o["BBU"] + o["BBL"]) / 2) is None or o["BBU"] - o["BBL"] < .3 * at


def test_aradaki_direnclerin_hepsi_yazilir(analizler):
    """BIMAS: 399,75 ile 430,25 arasında iki direnç vardı, yalnız ilki yazılıyordu; MIATK'de 25,24 gizli kalmıştı."""
    cok = 0
    for a in analizler:
        u = a["anlam"]["kilit"]["ust"]
        if not u or u["hedef"] is None:
            continue
        l = [b for b in a["seviyeler"]["direnc"] if b["alt"] >= u["fiyat"] - 1e-9 and u["fiyat"] + 1e-9 < b["ust"] < u["hedef"]]
        m = kilit.satirlar(a)[0]
        assert u["aralar"] == l and (direncler(l) in m if l else "arada" not in m)
        if len(l) > 1:
            cok += 1
            assert cumle.hatalar(m.replace(direncler(l), direncler(l[:1])), a)                 # eksik liste denetçiden geçmez
            assert not cumle.hatalar(m, a)
    assert direncler([dict(alt=1, ust=2), dict(alt=3, ust=3), dict(alt=4, ust=5)]) == "1–2, 3 ve 4–5 dirençleri"
    assert cok >= 1


def test_direnc_olmayan_satis_yeri_soylenir(analizler):
    """BIMAS 430,25: o fiyatta direnç yok; kural satış yerini girişten en çok 3 ve 5 günlük oynama uzağa koyar. Kural değişmez, ne olduğu yazılır."""
    n = 0
    for a in analizler:
        m = " ".join(q for _, l in islem_plani.adimlar(a) for q in l)
        for p in anlam.planlar(a):
            for v in (p["h1"], p["h2"]):
                yakin = any(b["alt"] - 1e-6 <= v <= b["ust"] + 1e-6 for b in a["seviyeler"]["direnc"])
                if anlam.hesap_hedefi(a, v):
                    n += 1
                    assert not yakin and f"{f(v)} direnç değil" in m or f"{f(v)} ve " in m
        assert not a.get("cumle_hatasi")
        dr = a["seviyeler"]["direnc"]
        if dr:
            assert not anlam.hesap_hedefi(a, dr[0]["alt"]) and cumle.hatalar(f"{f(dr[0]['alt'])} direnç değil, uzaklık hesabıdır.", a)
    assert n >= 3
