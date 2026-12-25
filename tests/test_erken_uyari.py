"""Erken uyarı ölçümü (PLAN.md 59): geleceği görmez, iz çizgisi doğru günde döner, özet şartı birebir uygular."""
import numpy as np
import pandas as pd

from kurum import teknik as T
from kurum import cumle, kutu, motor, olasilik, pazar, yorum
from olcum import erken_uyari_testi as E
from test_kurum_tutarlilik import coz, seri


def test_gelecegi_gormuyor():
    x = T.hazirla(seri("oynak", tohum=3))
    k = len(x) - 60
    kes = T.hazirla(seri("oynak", tohum=3).iloc[:k])
    assert (E.iz_yonu(x)[:k] == E.iz_yonu(kes)).all()
    for tam, on in zip(E.yonler(x), E.yonler(kes)):
        assert (tam[:k] == on).all()


def test_iz_cizgisi_elle():
    """ATR yaklaşık 2: 30 gün düz giden fiyatta alt çizgi 100 - 3x2 = 94. Kapanış 95'te dönmez, 93'te döner."""
    def oku(son):
        c = np.r_[np.full(30, 100.0), son]
        d = pd.DataFrame(dict(High=c + 1, Low=c - 1, Close=c))
        return E.iz_yonu(d)
    assert (oku(95.0) == 1).all() and oku(93.0)[-1] == -1 and (oku(93.0)[:-1] == 1).all()


def test_sart_plandaki_gibi():
    t = pd.date_range("2024-01-01", periods=200, freq="D")
    z = pd.DataFrame([dict(donem=d, t=g, fazla=f, E1=u) for d in ("a", "b", "c") for g in t for f, u in ((-.01, True), (.0, False))])
    assert E.ozetle(z, "E1")["gecti"]
    assert not E.ozetle(z.assign(fazla=z["fazla"].where(~((z["donem"] == "c") & z["E1"]), -.004)), "E1")["gecti"]      # bir dönemde fark 0,4 puan: geçmez
    assert not E.ozetle(z.assign(fazla=z["fazla"] + .02), "E1")["gecti"]                                              # uyarı günleri artıda: geçmez


def _bozulan(tohum=2):
    """Yükselen seri, son günlerde kısa ortalamaların altına iner ama 200 günlüğün üstünde kalır."""
    d = seri("yukselen", tohum=tohum)
    c = d["Close"].copy()
    s50, s200 = float(c.tail(50).mean()), float(c.tail(200).mean())
    yer = d.index[-4:]
    for i, t in enumerate(yer, 1):
        v = round(float(c.iloc[-5]) + (.25 * s50 + .75 * s200 - float(c.iloc[-5])) * i / 4, 2)
        d.loc[t, ["Open", "High", "Low", "Close"]] = [v * 1.004, v * 1.01, v * .99, v]
    return d


def test_kartta_erken_uyari():
    pazar.ayarla("bist")
    var = 0
    for n in range(1, 9):
        for d in (_bozulan(n), seri("yukselen", tohum=n), seri("dusen", tohum=n)):
            for g in (20., 80.):
                a = coz(d, guc=g)
                m, o = kutu.erken(a), a["okuma"]
                assert bool(m) == (o["ana"] > 0 and o["kisa"] < 0 and a["karar"]["karar"] != "UZAK DUR") and not a.get("cumle_hatasi")
                var += bool(m)
                if m:
                    assert a["karar"]["karar"] == "BEKLE" and "yine de" in m
                else:
                    assert [k for k, _ in cumle.hatalar("**Erken uyarı:** fiyat 20 ve 50 günlük ortalamasının altında ama ana yön hâlâ yukarı.", a)] == ["erken uyarı"] or o["ana"] > 0
    assert var >= 3


def test_erken_uyari_sinanmayan_pazarda_ve_sinavsiz_cikmaz(monkeypatch):
    from datetime import timedelta
    d = next(d for d in map(_bozulan, range(1, 9)) if kutu.erken(coz(d, guc=80.)))
    try:
        a = motor.analiz(d, None, None, {}, "AAPL", simdi=d.index[-1].to_pydatetime() + timedelta(days=1, hours=9), bist=False)
        assert a["gecerli"] and a["okuma"]["ana"] > 0 > a["okuma"]["kisa"] and kutu.erken(a) == ""
    finally:
        pazar.ayarla("bist")
    monkeypatch.setattr(olasilik, "erken_sinavi", lambda: {"gecti": False})
    assert kutu.erken(coz(d, guc=80.)) == ""


def test_uzak_durda_plan_hesabi_alim_gibi_okunmaz():
    """BTC 25.12.2026: kısa plan "alım şu an yok" derken ayrıntı giriş, stop ve 1'e 3,7 kazanç yazıyor, işlem yapmama nedeni olarak da asıl nedeni söylemiyordu."""
    n = 0
    for t in range(1, 9):
        a = coz(seri("dusen", tohum=t), guc=20.)
        if a["karar"]["karar"] != "UZAK DUR":
            continue
        q = {z["baslik"]: z["metin"] for z in yorum.ayrinti(a)}
        for b, soz in (("Olumlu senaryo (kırılım)", "alım planı değil"), ("İşlem fırsatları (geri çekilme)", "Şu an alım yok")):
            if "Stop" in q[b]:
                n += 1
                assert soz in q[b].split(".")[0] and a["karar"]["neden"] in q[b]
        assert f"neden: {a['karar']['neden']}" in q["Yatay senaryo"]
    assert n >= 3


def test_erken_uyari_varken_dinleniyor_denmez():
    """TKFEN 25.12.2026: kartta erken uyarı varken hemen altında "zirvesinden %37 geride dinleniyor" yazıyordu."""
    n = 0
    for t in range(1, 9):
        a = coz(_bozulan(t), guc=80.)
        if kutu.erken(a):
            m = yorum.kisa(a) + yorum.oz(a)
            assert "dinleniyor" not in m and not a.get("cumle_hatasi")
            n += "kısa ortalamalarının altında" in m
            assert "60 günün zirvesi" in [k for k, _ in cumle.hatalar("X son 60 günün zirvesinden %77 aşağıda.", a)]
    assert n >= 1
    ust = next(a for a in (coz(seri("yukselen", tohum=t), guc=80.) for t in range(1, 20)) if a["okuma"]["kisa"] > 0)
    assert "kısa ortalamaların altında" in [k for k, _ in cumle.hatalar("X yukarı yönlü ama kısa ortalamalarının altında.", ust)]
