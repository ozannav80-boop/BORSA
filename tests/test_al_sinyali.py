"""AL sinyali listesi (al_sinyali.py, AL_SINYALI_PLAN.md)."""
import json
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

import al_sinyali as S


def seri(n=420, tohum=0, egim=0.0015):
    r = np.random.default_rng(tohum)
    c = 50 * np.exp(np.cumsum(r.normal(egim, 0.015, n)))
    o = c * (1 + r.normal(0, 0.004, n))
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.008, "Low": np.minimum(o, c) * 0.992, "Close": c,
                         "Volume": r.uniform(5e6, 2e7, n)}, index=pd.bdate_range("2025-05-01", periods=n))


def elle(satirlar, atr=2.0, **k):
    """İşlem testi için küçük tablo: (açılış, yüksek, düşük, kapanış)."""
    x = pd.DataFrame(satirlar, columns=["Open", "High", "Low", "Close"], index=pd.bdate_range("2026-01-01", periods=len(satirlar)),
                     dtype=float)
    for a, v in dict(ATR=atr, SMA5=1e9, SMA50=0.0, EMA10=0.0, DIP10_ONCE=0.0, **k).items():
        x[a] = v
    return x


def test_gelecegi_gormez():
    xu, n = seri(tohum=9, egim=0.001), 0
    for tohum in range(6):
        d = seri(tohum=tohum)
        tam, hep = S.hazirla(d, xu), pd.Series(True, index=d.index)
        kt = S.kosullar(tam, hep)
        for t in range(260, 410, 10):
            k = S.hazirla(d.iloc[:t + 1], xu.iloc[:t + 1])
            kk = S.kosullar(k, hep.iloc[:t + 1])
            for kod in S.KOD:
                assert bool(kk[kod].iloc[-1]) == bool(kt[kod].iloc[t])
                if kt[kod].iloc[t]:
                    n += 1
                    assert S.plan(k, t, kod) == pytest.approx(S.plan(tam, t, kod)) if S.plan(tam, t, kod) else S.plan(k, t, kod) is None
    assert n > 0


def test_zarar_kes_once_ve_gun_ici_dolumda_hedef_sayilmaz():
    p = dict(alt=99.0, ust=99.5, tetik=False, stop=96.5, hedef1=None, hedef2=None)
    # limit 99,5 gün içinde doldu; aynı gün yüksek hedefi (104) geçse de kazanç yazılmaz, düşük stopu görünce stop
    z = S.islem(elle([(100, 101, 99, 100), (100, 110, 96, 105)] + [(105, 106, 104, 105)] * 6), 0, "A3", p)
    assert z["sebep"] == "stop" and z["net"] < 0
    z = S.islem(elle([(100, 101, 99, 100), (100, 110, 99, 100)] + [(100, 101, 99, 100)] * 6), 0, "A3", p)
    assert z["sebep"] == "sure"


def test_net_elle_hesap():
    p = dict(alt=99.0, ust=100.0, tetik=False, stop=90.0, hedef1=None, hedef2=None)
    z = S.islem(elle([(100, 101, 99, 100)] * 5 + [(100, 111, 99, 110)] * 2), 0, "A4", p)
    # alış 100 + 0,10; satış 110 − 0,10 (adım 0,10); komisyon %0,15
    assert z["gun"] == 5 and z["net"] == pytest.approx(109.9 * 0.9985 / (100.1 * 1.0015) - 1)


def test_boslukla_acilis_zarar_kesten_kotu():
    p = dict(alt=99.0, ust=100.0, tetik=False, stop=95.0, hedef1=None, hedef2=None)
    z = S.islem(elle([(100, 101, 99, 100), (100, 101, 99, 100), (90, 92, 89, 91)] + [(91, 92, 90, 91)] * 4), 0, "A4", p)
    assert z["sebep"] == "stop" and z["net"] < -0.095


@pytest.mark.parametrize("n,net,fazla,gecti,canli,bek", [
    (29, .05, .05, True, None, S.IZLE), (500, -.01, .02, False, None, S.ALMA), (500, .03, -.001, False, None, S.ALMA),
    (500, .03, .01, False, None, S.DENEME), (500, .03, .01, True, {"n": 29, "net": 1, "fazla": 1}, S.DENEME),
    (500, .03, .01, False, {"n": 40, "net": .02, "fazla": .02}, S.DENEME),
    (500, .03, .01, True, {"n": 30, "net": .01, "fazla": .01}, S.ONAYLI)])
def test_etiket(n, net, fazla, gecti, canli, bek):
    assert S.etiket({"birlikte": {"n": n, "net": net, "fazla": fazla}, "gecti": gecti}, canli) == bek


def test_etiket_olcum_dosyasiyla_ayni():
    for k, v in S.olcum_oku()["kurulum"].items():
        assert S.etiket(v) == v["etiket"]


def _pazar(dusen=False):
    xu = seri(tohum=99, egim=-0.003 if dusen else 0.002)
    d = seri(tohum=3, egim=0.002)
    i = d.index[-1]
    tepe = d["High"].max() * 1.01
    d.loc[i, ["Open", "High", "Low", "Close", "Volume"]] = [tepe * .99, tepe, tepe * .985, tepe * .995, 9e7]
    d.loc[d.index[-2], ["Open", "High", "Low", "Close"]] = [tepe * .97, tepe * .98, tepe * .965, tepe * .975]
    return {"THYAO.IS": d, "AKBNK.IS": seri(tohum=4)}, xu


def test_yukselen_piyasada_al_cikar_dusende_cikmaz(tmp_path):
    veri, xu = _pazar()
    d = S.tara(veri, xu)
    assert [z["etiket"] for z in d["sinyal"] if z["sembol"] == "THYAO.IS" and z["kod"] == "A5"] == [S.DENEME]
    g = S.gorunum(d, S.olcum_oku())
    assert g["al"][0]["kod"] == "THYAO" and "Henüz kanıtlanmadı" in g["al"][0]["durum"] and g["al"][0]["renk"] == "orange"
    assert "en iyi 10 işlem" in g["al"][0]["gecmis"]
    eski = S.gorunum(d, S.olcum_oku(), pd.Timestamp(d["veri_gunu"]) + pd.Timedelta(days=3))
    assert not eski["al"] and "Liste eski" in eski["uyari"]
    veri, xu = _pazar(dusen=True)
    d2 = S.tara(veri, xu)
    assert d2["rejim"] == "negatif" and not d2["sinyal"]
    assert "Bugün AL sinyali yok" in S.gorunum(d2, S.olcum_oku())["yok"]


def test_endeks_bayatsa_al_yok():
    veri, xu = _pazar()
    d = S.tara(veri, xu.iloc[:-1])
    assert d["rejim"] is None and not d["sinyal"]


def test_defter_yalniz_ekler(tmp_path):
    veri, xu = _pazar()
    d = dict(S.tara(veri, xu), yazildi="2026-12-18 19:10")
    f = tmp_path / "d.csv"
    n = S.deftere_yaz(d, f)
    ilk = f.read_text(encoding="utf-8")
    assert n == len(d["sinyal"]) > 0 and S.deftere_yaz(d, f) == 0 and f.read_text(encoding="utf-8") == ilk
    assert S.canli_karne(veri, xu, f) == {}          # sonuç günü gelmedi


def test_siteye_giden_dosya_denetimi(tmp_path):
    veri, xu = _pazar()
    d = dict(S.tara(veri, xu), yazildi="2026-12-18 19:10", canli={})
    S.yaz(d, tmp_path / "a.json")
    assert S.oku(tmp_path / "a.json") == json.loads(json.dumps(d))
    for kotu in (dict(d, portfoy=[1]), dict(d, sinyal=[dict(d["sinyal"][0], sembol="BENIM")])):
        with pytest.raises(ValueError):
            S.yaz(kotu, tmp_path / "b.json")


def test_bugun_sayfasinda_gorunmez(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest
    import bugun as BG
    veri, xu = _pazar()
    d = dict(S.tara(veri, xu), yazildi="2026-12-18 19:10", canli={})
    S.yaz(d, tmp_path / "a.json")
    monkeypatch.setattr(S, "LISTE", tmp_path / "a.json")
    monkeypatch.setattr(BG, "beklenen_veri_gunu", lambda *a, **k: None)
    at = AppTest.from_string("import yatirim_paneli as P\nP.bugun_sayfasi()", default_timeout=120).run()
    assert not at.exception
    m = " ".join(x.value for x in at.markdown)
    assert "Bugünün AL sinyalleri" not in m and "AL - DENEME" not in m and "BIST 50 taraması" not in m      # 23.12.2026, kullanıcı isteği: önceki motor ekrandan kalktı
    assert "BIST 50 Teknik kararları" in m
