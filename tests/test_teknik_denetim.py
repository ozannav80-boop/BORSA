"""30.12.2026 teknik analiz denetimi (BIST 100 ve S&P 500, 603 hisse, ham fiyattan elle ölçüm): bulunan okuma kusurları geri gelmesin. Ağsız."""
import numpy as np
import pandas as pd

from kurum import cizgi, cumle, formasyon, grafik, gucler, kutu, seviye
from kurum import teknik as T
from test_kurum_tutarlilik import coz, seri


def _hepsi():
    return [a for t in ("yukselen", "dusen", "yatay", "oynak") for k in range(1, 13) if (a := coz(seri(t, tohum=k)))["gecerli"]]


ANALIZ = _hepsi()


def test_gostergeler_elle_hesapla_ayni():
    """TradingView tanımlarıyla (ilk değer basit ortalama) düz döngü; motorun kapalı formülü uzun seride aynı sayıya gelir."""
    x = ANALIZ[0]["x"]
    h, l, c = (x[k].to_numpy(float) for k in ("High", "Low", "Close"))
    N = len(c)

    def rma(v):
        s = float(np.mean(v[:14]))
        for q in v[14:]:
            s = (13 * s + q) / 14
        return s
    d = np.diff(c)
    tr = np.array([max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])) for i in range(1, N)])
    assert abs(100 - 100 / (1 + rma(np.maximum(d, 0)) / rma(np.maximum(-d, 0))) - x["RSI"].iloc[-1]) < .1 and abs(rma(tr) / x["ATR"].iloc[-1] - 1) < .005
    assert abs(sum(c[-200:]) / 200 - x["S200"].iloc[-1]) < 1e-6 and abs(np.mean(c[-20:]) + 2 * np.std(c[-20:]) - x["BBU"].iloc[-1]) < 1e-6


def test_bozulan_uyumsuzluk_yazilmaz():
    """AKFYE, HALKB: fiyat uyumsuzluğun tepesini ya da dibini kapanışla çoktan geçmişti."""
    n = 0
    for a in ANALIZ:
        u, x = a["momentum"]["uyumsuzluk"], a["x"]
        if u:
            n += 1
            i, y = x.index.get_loc(u["tarih"]), 1 if u["tur"].endswith("negatif") else -1
            uc = x["High" if y > 0 else "Low"].iloc[i]
            assert not (y * (x["Close"].iloc[i + 1:] - uc) > 0).any()
    x, R = ANALIZ[0]["x"].tail(80).copy(), None
    t = np.arange(80.)
    x["Close"] = 100 - .01 * t
    x["High"], x["Low"], R = x["Close"] + 1., x["Close"] - 1., pd.Series(50., index=x.index)
    for i, p, r in ((50, 110., 75.), (66, 114., 65.)):
        x.iloc[i, x.columns.get_loc("High")], R.iloc[i] = p, r
    assert gucler.uyumsuzluk(x, R)["tur"] == "negatif"
    x.iloc[-1, x.columns.get_loc("Close")] = 115.
    assert gucler.uyumsuzluk(x, R) is None
    assert n >= 1


def test_v_tepkisi_bayrak_sayilmaz():
    """AFL, USB: sert düşüşün yarısını geri alan V dönüşü "düşüş bayrağı" yazılıyordu. Dar ve sığ dinlenme bayraktır."""
    def kur(geri):
        c = np.r_[np.full(100, 100.), np.linspace(100, 80, 11)[1:], np.linspace(80, 80 + 20 * geri, 9)[1:]]
        return pd.DataFrame(dict(Open=c, High=c + .3, Low=c - .3, Close=c, Volume=1.), index=pd.bdate_range("2026-01-01", periods=len(c)))
    kod = lambda g: {q["kod"] for q in formasyon.bul(kur(g), 1.)}
    assert "ayi_bayragi" in kod(.2) and not {"ayi_bayragi", "ayi_flamasi"} & kod(.48)


def test_omuz_bas_omuz_boynu_egik_cizgidir():
    """AXON, HPE: boyun yalnız ikinci ara dönüşün fiyatıydı; çizgi iki ara dönüşten geçer."""
    uc = [(0, 60.), (40, 100.), (50, 90.), (60, 112.), (72, 92.), (84, 100.), (98, 96.)]
    c = np.interp(np.arange(99), *zip(*uc))
    x = pd.DataFrame(dict(Open=c, High=c + .2, Low=c - .2, Close=c, Volume=1.), index=pd.bdate_range("2026-01-01", periods=99))
    q = next(z for z in formasyon.bul(x, 2.) if z["kod"] == "obo")
    eg = 2. / 22
    assert q["durum"] == "oluşuyor" and abs(q["boyun"] - (91.8 + eg * (98 - 72))) < .05 and abs(q["hedef"] - (q["boyun"] - (112.2 - (91.8 - eg * 12)))) < .05


def test_cizgi_yakin_saglam_ve_taslagi_belli():
    """AGHOL: aylar önceki iki tepeden geçen çizgi fiyattan 12,9 günlük oynama uzaktaydı. Çizilen her çizgi yakındır, kapanış onu bozmamıştır; iki noktalı ya da iğnelerin deldiği çizgi kesik çizilir."""
    n = 0
    for a in ANALIZ:
        x, at = a["x"], a["okuma"]["atr"]
        for tur, q in a["cizgiler"].items():
            n += 1
            y, e = 1 if tur == "TEPE" else -1, (q["p2"] - q["p1"]) / (q["i2"] - q["i1"])
            hat = q["p1"] + e * (np.arange(q["i1"], len(x)) - q["i1"])
            assert abs(q["son"] - hat[-1]) < 1e-9 and abs(q["son"] - a["fiyat"]) <= cizgi.UZAK * at + 1e-9 and (y * (x["Close"].to_numpy()[q["i1"]:] - hat) <= .25 * at + 1e-9).all()
            assert q["taslak"] == (q["dokunus"] < 3 or q["igne"] > cizgi.IGNE)
        assert [z["taslak"] for z in grafik.veri(a)["cizgi"]] == [q["taslak"] for q in a["cizgiler"].values()]
    assert n >= 20


def test_belirgin_uc_haritada_ve_plani_degistirmez():
    """BAC 46,12, TRMET 113,20: belirgin dönüş haritada yoktu. Eklenen uç zayıftır; listedeki bölgeyi düşürmez, geleceği görmez."""
    ek = 0
    for a in ANALIZ:
        x, c, at = a["x"], a["fiyat"], a["okuma"]["atr"]
        for yn, k in ((1, "direnc"), (-1, "destek")):
            bs = a["seviyeler"][k]
            v = sorted((p for p in (q[1] for q in seviye.belirgin(x, len(x) - 1)) if .5 * at < yn * (p - c) <= seviye.BELIRGIN_UZAK * at), key=lambda p: yn * p)
            son = max((yn * (b["ust"] if yn > 0 else b["alt"]) for b in bs), default=-1e18)
            assert all(any(b["alt"] - .4 * at - .011 <= p <= b["ust"] + .4 * at + .011 for b in bs) or yn * p > son for p in v[:1]), (a["ad"], v[:1], [(b["alt"], b["ust"]) for b in bs])
            yeni = [b for b in bs if any(n.startswith("belirgin bir") for n in b["neden"])]
            ek += len(yeni)
            assert all(b["sinif"] == 0 for b in yeni)
        i = len(x) - 40
        assert seviye.belirgin(x, i) == seviye.belirgin(T.hazirla(x[["Open", "High", "Low", "Close", "Volume"]].iloc[:i + 1]), i)
        for yn in (1, -1):                                                       # haritası boş yana en çok iki uç gelir; karşılığı olan uç eklenmez
            l = seviye._belirgin_ekle([], x, len(x) - 1, yn, c, at)
            ek += len(l)
            assert len(l) <= 2 and all(b["puan"] == T.ESIK[T.SURUM][0] and yn * (b["alt"] - c) > 0 for b in l) and seviye._belirgin_ekle(l[:1], x, len(x) - 1, yn, c, at)[:1] == l[:1]
    assert ek >= 5


def test_fiyat_bolgenin_icindeyse_soylenir():
    """AEFES: 14,55–14,65 destek ile 14,66–14,84 direnç aynı bölgenin iki yarısıydı."""
    var = yok = 0
    for a in ANALIZ:
        d, s, m = a["seviyeler"]["direnc"], a["seviyeler"]["destek"], kutu.icinde(a)
        b = bool(d and s and d[0]["alt"] - s[0]["ust"] < seviye.BITISIK_ATR * a["okuma"]["atr"])
        assert bool(m) == b and not a.get("cumle_hatasi")
        var, yok = var + b, yok + (not b)
        if not b and d and s:
            from kurum.bicim import f
            assert "fiyat bölgenin içinde" in [k for k, _ in cumle.hatalar(f"Fiyat {f(s[0]['alt'])}–{f(d[0]['ust'])} bölgesinin içinde", a)]
    assert var >= 3 and yok >= 3


def test_sabitlenmis_fiyat_uyarisi():
    """PTC: satın alma teklifiyle 197'de sabitlenen fiyata uyarısız seviye yazılıyordu."""
    from kurum import motor, pazar
    d = seri("yukselen", tohum=1)
    f = d.copy()
    k = ["Open", "High", "Low", "Close"]
    f.iloc[-90:, f.columns.get_indexer(k)] = 150. + np.random.default_rng(1).normal(0, .12, (90, 1)) + np.array([0, .15, -.15, .02])
    try:
        n = lambda h: " ".join(motor.analiz(h, None, None, {}, "PTC", bist=False)["veri"]["notlar"])
        assert "neredeyse sabit" in n(f) and "neredeyse sabit" not in n(d)
    finally:
        pazar.ayarla("bist")


def test_tutunulamayan_seviye_sebep_diye_yazilmaz():
    """AKSEN 21.12.2026: 62,75 kırılıp tutulmuştu, 64,15 tutulamamıştı; sebep cümlesi 64,15 yazıyordu."""
    a = next(a for a in ANALIZ if a["sebep"] and "kirilim" in a["sebep"]["yer"])
    v, at = a["sebep"]["yer"]["kirilim"], a["okuma"]["atr"]
    k = dict(a["anlam"]["kirilim"] or {}, tarih=a["sebep"]["gun"]["kirilim"], seviye=a["fiyat"] + .01 * at, hal="yalanci")
    if abs(k["seviye"] - v) > .5 * at:
        k["seviye"] = v + .4 * at
        a = {**a, "fiyat": v + .2 * at}
    from kurum.bicim import f
    m = [q for _, q in kutu.sebep_kutusu({**a, "anlam": {**a["anlam"], "kirilim": k}}) if "hacimle kırdı" in q]
    assert all(f(k["seviye"]) not in q for q in m)
