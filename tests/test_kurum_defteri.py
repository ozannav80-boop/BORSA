"""KURUM canlı defteri: satır yalnız eklenir, sonuç geleceği beklemeden yazılmaz, 30 sonuç olmadan hüküm yok (PLAN.md 48)."""
import numpy as np
import pandas as pd
import pytest

from olcum import kurum_defteri as D


def _d(n=60, egim=.01):
    c = pd.Series(100 * (1 + egim) ** np.arange(n), index=pd.bdate_range("2026-01-05", periods=n))
    return pd.DataFrame(dict(Open=c, High=c * 1.005, Low=c * .995, Close=c, Volume=1e6))


def _r(d, i, **k):
    t = d.index[i]
    return {**{a: "" for a in D.ALAN}, **dict(veri_gunu=f"{t:%Y-%m-%d}", sembol="X.IS", fiyat=f"{d['Close'].iloc[i]:.4f}", etiket="BEKLE", surum=D.SURUM), **k}


def test_satir_yalniz_eklenir(tmp_path):
    d, f = _d(), tmp_path / "k.csv"
    assert D.yaz([_r(d, 5)], f) == 1
    ilk = f.read_bytes()
    assert D.yaz([_r(d, 5, etiket="UZAK DUR"), _r(d, 6)], f) == 1                # aynı günün kaydı değişmez
    assert f.read_bytes().startswith(ilk) and len(D.oku(f)) == 2


def test_karne_elle(tmp_path):
    d, e, f = _d(), _d(egim=0.0), tmp_path / "k.csv"
    c = float(d["Close"].iloc[5])
    p = dict(etiket="GÖZLEM", stop=f"{c * .95:.4f}", hedef1=f"{c * 1.05:.4f}", hedef2=f"{c * 1.10:.4f}")
    D.yaz([_r(d, 5, **p), _r(d, 8, **p), _r(d, 50, **p)], f)                     # 8: önceki işlem sürüyor; 50: 20 gün dolmadı
    k = D.karne({"X.IS": (d, d), D.ENDEKS: (e, e)}, f, None)
    assert k["gozlem"]["n"] == 1 and k["acik"] == 1 and k["gozlem"]["ort_R"] > 0
    assert k["gozlem"]["hukum"] == "karar verilmez"


def test_bedelsiz_olcegi(tmp_path):
    """Kayıttan sonra 2'ye bölünen hissede seviyeler de ölçeklenir; sonuç değişmez."""
    d, e = _d(), _d(egim=0.0)
    c = float(d["Close"].iloc[5])
    p = dict(etiket="GÖZLEM", stop=f"{c * .95:.4f}", hedef1=f"{c * 1.05:.4f}", hedef2=f"{c * 1.10:.4f}")
    f = tmp_path / "k.csv"
    D.yaz([_r(d, 5, **p)], f)
    y = d.copy()
    y[["Open", "High", "Low", "Close"]] /= 2
    a, b = (D.karne({"X.IS": (z, z), D.ENDEKS: (e, e)}, f, None)["gozlem"]["ort_R"] for z in (d, y))
    assert a == pytest.approx(b, rel=.05)


def test_taze_veri_yoksa_yazmaz(tmp_path):
    assert D.calis({}, tmp_path / "k.csv", None, yazdir=lambda *_: None) is None
    assert not (tmp_path / "k.csv").exists()


def test_bugun_listesi(tmp_path):
    """Bugün sayfasının listesi motorla aynı kararı yazar; boş akşam dünkü dosyayı ezmez."""
    from kurum import liste
    from test_kurum_tutarlilik import coz, seri
    a = [{**coz(seri(t, tohum=n)), "sembol": f"X{n}.IS"} for n, t in enumerate(("yukselen", "dusen", "yatay", "oynak"), 1)]
    f = tmp_path / "l.json"
    d = liste.yaz(a, f)
    assert liste.oku(f) == d and {z["sembol"]: z["etiket"] for z in d["kararlar"]} == {q["sembol"]: q["karar"]["etiket"] for q in a}
    for z in d["kararlar"]:
        m = liste.metin(z)
        assert z["etiket"] in m and "None" not in m and "nan" not in m
        assert z["etiket"] != "UZAK DUR" or "İzlenen" not in m
    assert liste.yaz([], f) == {} and liste.oku(f) == d


def test_ilk5_notu():
    from kurum import liste
    d = dict(kararlar=[dict(sembol="KCHOL.IS", etiket="UZAK DUR"), dict(sembol="BIMAS.IS", etiket="BEKLE"), dict(sembol="KRDMD.IS", etiket="UZAK DUR")])
    assert liste.ilk5_notu(["KCHOL", "BIMAS", "KRDMD"], d).startswith("KCHOL ve KRDMD için Teknik kararı UZAK DUR")
    assert liste.ilk5_notu(["BIMAS"], d) is None and liste.ilk5_notu(["KCHOL"], None) is None


def test_eksik_son_gun_tamamlanir(monkeypatch):
    """22.12.2026 sabahı endekste 21.12 vardı, 50 hissenin hiçbirinde yoktu: bütün hisseler eleniyor, defter yazılmıyordu."""
    import veri
    from olcum import analist_defteri as AD
    r = pd.DataFrame(dict(Close=[2., 3.]), index=pd.DatetimeIndex(["2026-12-17", "2026-12-18"], tz="Europe/Istanbul"))
    monkeypatch.setattr(veri, "bosluk_doldur", lambda t: {s: x.assign(dolu=1) for s, x in t.items()})
    assert "dolu" in AD._eksik_gun(r, "X.IS")
    monkeypatch.setattr(veri, "bosluk_doldur", lambda t: 1 / 0)                    # doldurma çökerse kayıt yine eski tabloyla sürer
    assert AD._eksik_gun(r, "X.IS") is r


def test_guc_temettusu_duzeltilmis_fiyatla(monkeypatch):
    """TOASO 22.12.2026: listede UZAK DUR, hisse sayfasında BEKLE yazıyordu; göreli güç iki yerde iki ayrı fiyatla hesaplanıyordu."""
    from kurum import canli
    from olcum import kurum_defteri as KD
    h = pd.DataFrame(dict(Open=[10., 9.], High=[10., 9.], Low=[10., 9.], Close=[10., 9.], Volume=[1., 1.], **{"Adj Close": [9., 9.]}), index=pd.bdate_range("2026-12-17", periods=2))
    assert canli.duzeltilmis(h)["Close"].tolist() == [9.0, 9.0] and canli.duzeltilmis(h.drop(columns="Adj Close"))["Close"].tolist() == [10.0, 9.0]
    gorulen = {}
    monkeypatch.setattr(canli, "guc_puanlari", lambda ev, e: gorulen.update(ev) or {})
    monkeypatch.setattr(canli, "genislik", lambda ev: None)
    v = {f"H{i}.IS": ("ham", "düzeltilmiş") for i in range(22)} | {KD.ENDEKS: (h, h)}
    try:
        KD.calis(v, cikti=None, yazdir=lambda *a: None)
    except Exception:
        pass                                                                       # sahte veriyle motor çalışmaz; yalnız güce hangi fiyatın verildiği sınanır
    assert gorulen and set(gorulen.values()) == {"düzeltilmiş"}
