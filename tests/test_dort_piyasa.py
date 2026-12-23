"""22.12.2026 dört piyasa denetiminde (BIST, ABD, altın/gümüş, kripto) bulunan hatalar geri gelmesin."""
import numpy as np
import pandas as pd
import pytest

import islem_plani as P
import karar_dili as KD
import ozet as O
import veri
import yapi_motoru as Y
from plan import fiyat_adimi


def _saatlik(gun=80, hacim=3000.0):
    ix = pd.date_range("2026-08-02 18:00", periods=24 * gun, freq="60min", tz="America/New_York")
    ix = ix[(ix.hour != 17)]
    c = 40 + np.sin(np.arange(len(ix)) / 40) * 3
    return pd.DataFrame({"Open": c, "High": c + .4, "Low": c - .4, "Close": c + .1, "Volume": hacim}, index=ix)


def _gunluk(s, hacim):
    g = pd.bdate_range("2026-08-03", s.index[-1].tz_localize(None).normalize(), tz="America/New_York")
    return pd.DataFrame({k: 40.0 for k in ("Open", "High", "Low", "Close", "Adj Close")} | {"Volume": hacim}, index=g)


def test_olu_kontratin_duz_mumu_saatlikten_kurulur():
    """Gümüş 25.11.2026: Yahoo günlük tablosu 40,05'te düz çizgi, gerçek gün 38,42–41,68 idi; ATR ve destekler yanlış çıkıyordu."""
    s = _saatlik()
    g = _gunluk(s, 12)
    x = veri.vadeli_kur(g, s)
    t = x.index[10]
    gun = s[(s.index > t - pd.Timedelta(hours=6) - pd.Timedelta(minutes=1)) & (s.index < t + pd.Timedelta(hours=17))]
    if t.weekday() != 0:                                                        # pazartesiye hafta sonu saatleri de eklenir (bu yapay seride var)
        assert x["High"].iloc[10] == pytest.approx(gun["High"].max()) and x["Low"].iloc[10] == pytest.approx(gun["Low"].min())
        assert x["Close"].iloc[10] == pytest.approx(gun["Close"][gun.index.hour == 13].iloc[-1])
    assert ((x["High"] - x["Low"]).iloc[2:-1] > 0).all() and (x["High"] >= x[["Open", "Close"]].max(axis=1) - 1e-9).all() and (x["Low"] <= x[["Open", "Close"]].min(axis=1) + 1e-9).all()
    pd.testing.assert_series_equal(x.iloc[-1], g.iloc[-1].astype(float), check_names=False)      # canlı güne dokunulmaz
    assert len(x) == len(g)


def test_saglam_vadeli_ve_hisse_degismez(monkeypatch):
    s = _saatlik()
    g = _gunluk(s, 60_000)
    assert veri.vadeli_kur(g, s) is g                                             # altın, petrol: günlük hacim saatlikle uyumlu
    monkeypatch.setattr(veri, "_saatlik_vadeli", lambda q: pytest.fail("ağa çıkmamalı"))
    assert veri.vadeli_duzelt(g, "GC=F") is g and veri.vadeli_duzelt(_gunluk(s, 5), "TUPRS.IS") is not None


def test_kirilan_haftalik_yapi_yukselis_diye_yazilmaz():
    """BTC 21.12.2026: 87 binden 45 bine inmişken 'haftalık yapı yükseliş' yazıyordu."""
    yol = np.interp(np.arange(400), [0, 60, 90, 150, 180, 240, 270, 330, 345, 399], [50, 70, 62, 85, 76, 100, 90, 118, 108, 60])
    ix = pd.bdate_range("2025-01-06", periods=400)
    d = pd.DataFrame({"Open": yol, "High": yol * 1.01, "Low": yol * .99, "Close": yol, "Volume": 1e6}, index=ix)
    y = Y.oku(d)
    assert y["htf_bozuldu"] and y["htf"] == "yukselis"                            # sinyal kuralının kullandığı kod değişmedi
    m = KD.yon_yapi({"vade": "kisa", "yon": "aşağı"}, yapi=y)
    assert "bozuldu" in m and "yükselen tepe ve dipler" not in m
    assert "bozuldu" not in KD.yon_yapi({"vade": "kisa", "yon": "yukarı"}, yapi={**y, "htf_bozuldu": False})


def test_kucuk_fiyat_kurusa_yuvarlanmaz():
    """XRP 0,7497: kuruşa yuvarlanınca risk/ödül 2,2 yerine 4,0 çıkıyordu."""
    assert fiyat_adimi(.7497, bist=False) == .0001 and fiyat_adimi(1.2, bist=False) == .01 and fiyat_adimi(.76) == .01
    assert O._f(.7497) == "0,7497" and O._f(.76) == "0,76" and O._f(12.5) == "12,50" and O._f(45712) == "45.712"


def test_kirilim_seceneginde_aradaki_guclu_direnc_yazilir():
    ks = dict(giris=46439.0, stop=42951.0, tp1=54535.0, rr=2.3, yeterli=True, arada="47.168–47.420")
    assert "Arada 47.168–47.420 güçlü direnci var" in P.kirilim_secenek_metni(ks)
    assert "Arada" not in P.kirilim_secenek_metni({**ks, "arada": None}) and P.kirilim_secenek_metni({**ks, "arada": None}).endswith("2,3.")


def test_lot_kayma_ve_komisyonu_sayar():
    """ADESE 0,43 TL: bir kademe kayma %2,3 eder; '%1 kayıp' sözü maliyet dahil tutmalı."""
    from kurum import pazar, risk
    pazar.ayarla("bist")
    p = risk.plan("yukari", dict(giris=.43, stop=.40, h1=.50, h2=.56), .42, .02)
    al, sat = (p["giris_ust"] + .01) * 1.0015, (p["stop"] - .01) * .9985
    assert p["lot"] > 0 and p["lot"] * (al - sat) <= 1000.01 and p["en_cok_kayip"] == pytest.approx(p["lot"] * (al - sat), rel=1e-6)


def test_grafik_cumlesi_aradaki_direnci_soyler():
    """Ons gümüş 21.12.2026: çizimde 46,89–47,44 direnci dururken cümle '45,33 üstünde 52,29' diyordu."""
    from kurum import grafik
    from kurum.bicim import direncler
    from test_kurum_tutarlilik import coz, seri
    n = 0
    for t in ("yukselen", "dusen", "yatay", "oynak"):
        for k in range(1, 9):
            a = coz(seri(t, tohum=k), guc=80.)
            for i in (0, 1):
                q = grafik._yol(a, None, i)
                if q and q["yon"] > 0 and q["hedef"] and q["tur"] != "calisan":
                    ar = [b for b in a["seviyeler"]["direnc"] if q["tetik"] < b["alt"] and b["ust"] < q["hedef"][0]]
                    assert q["arada"] == (direncler(ar) if ar else None)
                    n += bool(ar)
    assert n >= 1


def test_sayi_kirintisi_seviyeyi_degistirmez():
    """CCOLA 22.12.2026: aynı kapanış 75,80 ya da 75,80000305 gelince destek 74,55 ile 72,40 arasında değişiyordu."""
    from kurum import seviye, teknik, veri_motoru
    from test_kurum_tutarlilik import seri
    x = seri("oynak", tohum=3).round(2)
    x["High"], x["Low"] = x[["Open", "High", "Low", "Close"]].max(axis=1), x[["Open", "High", "Low", "Close"]].min(axis=1)
    x.iloc[-1, x.columns.get_loc("Close")] = x["High"].iloc[-40]                # kapanış tam eski bir tepenin fiyatında
    x["High"], x["Low"] = x[["High", "Close"]].max(axis=1), x[["Low", "Close"]].min(axis=1)
    k = x.copy()
    k[["Open", "High", "Low", "Close"]] = k[["Open", "High", "Low", "Close"]].astype("float32").astype(float)
    simdi = pd.Timestamp(x.index[-1]).to_pydatetime().replace(hour=20)
    h = [seviye.harita(teknik.hazirla(veri_motoru.dogrula(q, simdi)[0])) for q in (x, k)]
    assert [(b["alt"], b["ust"]) for y in ("direnc", "destek") for b in h[0][y]] == [(b["alt"], b["ust"]) for y in ("direnc", "destek") for b in h[1][y]]
    assert veri_motoru.kirintisiz(pd.DataFrame({"a": [75.80000305, 1.23456, 341.6199951]}))["a"].tolist() == [75.8, 1.23456, 341.62]


def test_cok_kucuk_fiyat_sifira_yuvarlanmaz():
    """SHIB 0,0000079: dört haneye yuvarlanınca seviye 0 oluyor, sayfa 'sıfıra bölme' hatası veriyordu."""
    from plan import _yuvarla
    a = fiyat_adimi(7.93e-6, bist=False)
    assert a == pytest.approx(1e-9) and _yuvarla(7.9347e-6, a) == pytest.approx(7.935e-6) and O._yuvarla(7.9347e-6, a) == pytest.approx(7.935e-6)
    assert O._f(7.935e-6) == "0,000007935" and O._f(.04741) == "0,04741"
