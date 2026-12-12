"""Canlı olay defteri (olcum/gunluk_defter.py): yazma, tekrar yazmama, canlı başlangıç kesimi, puanlama."""
import numpy as np
import pandas as pd

import trader as T
from olcum import gunluk_defter as G

BAS = pd.Timestamp("2026-01-01")


def _ol(tarihler, olaylar):
    """olaylar: {tarih_indeksi: {olay: True}}"""
    idx = pd.DatetimeIndex(tarihler)
    df = pd.DataFrame(False, index=idx, columns=list(T.OLAY_YON))
    for i, o in olaylar.items():
        for k in o:
            df.iloc[i, df.columns.get_loc(k)] = True
    return df


def test_olay_yazma_tekrarsiz_ve_geriye_bakar(tmp_path):
    f = tmp_path / "olay.csv"
    idx = pd.bdate_range("2026-12-07", periods=5)
    c = pd.Series(np.arange(5) + 10.0, index=idx)
    ist = {"geritest_asagi": {"kanitli": True}}
    assert G.olay_deftere_yaz("AAA.IS", _ol(idx, {}), c, ist, f, BAS) == 0
    assert not f.exists()
    # 3 gün önceki olay da yakalanır (veri geç geldiyse)
    assert G.olay_deftere_yaz("AAA.IS", _ol(idx, {1: ["geritest_asagi"], 4: ["supurme_dip"]}), c, ist, f, BAS) == 2
    assert G.olay_deftere_yaz("AAA.IS", _ol(idx, {1: ["geritest_asagi"]}), c, ist, f, BAS) == 0      # tekrar yazılmaz
    df = pd.read_csv(f, encoding="utf-8-sig").set_index("olay")
    assert len(df) == 2
    assert df.loc["geritest_asagi"].yon == -1 and df.loc["geritest_asagi"].kanitli == 1
    assert df.loc["geritest_asagi"].kapanis == 11.0 and df.loc["geritest_asagi"].veri_gunu == "2026-12-08"
    assert df.loc["supurme_dip"].kanitli == 0


def test_canli_baslangic_oncesi_yazilmaz(tmp_path):
    f = tmp_path / "olay.csv"
    idx = pd.bdate_range("2026-12-09", periods=3)          # 09, 10, 11 Aralık: örneklem içi
    c = pd.Series([1.0, 2.0, 3.0], index=idx)
    assert G.olay_deftere_yaz("AAA.IS", _ol(idx, {2: ["geritest_asagi"]}), c, {}, f) == 0
    assert not f.exists()


def test_olay_karnesi(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "OLAY_CANLI_BAS", BAS)
    f = tmp_path / "olay.csv"
    idx = pd.bdate_range("2026-01-01", periods=30)
    dus = pd.Series(np.linspace(100, 90, 30), index=idx)      # uyarı verilen hisse düştü
    yat = pd.Series(np.full(30, 50.0), index=idx)
    endeks = pd.Series(np.linspace(1000, 1010, 30), index=idx)
    ist = {"geritest_asagi": {"kanitli": True}}
    G.olay_deftere_yaz("AAA.IS", _ol(idx[[0]], {0: ["geritest_asagi"]}), dus, ist, f, BAS)
    G.olay_deftere_yaz("AAA.IS", _ol(idx[[25]], {0: ["geritest_asagi"]}), dus, ist, f, BAS)
    kar = G.olay_karnesi({"AAA.IS": dus, "BBB.IS": yat}, {"AAA.IS": endeks, "BBB.IS": endeks}, f)
    z = kar["geritest_asagi"]
    assert z["n"] == 1 and z["bekleyen"] == 1 and z["kanitli"]
    assert z["fazla"] < 0 and z["evrene_gore"] < 0 and z["beklenen_yonde"] == 1.0


def test_siralama_aylari_suren_ve_tamamlanan(tmp_path):
    f = tmp_path / "sira.csv"
    idx = pd.bdate_range("2026-01-01", periods=40)
    yuk = pd.Series(np.linspace(100, 120, 40), index=idx)            # seçilen hisse yükseldi
    endeks = pd.Series(np.full(40, 1000.0), index=idx)              # endeks yatay
    assert G.siralama_deftere_yaz(idx[5], [("AAA.IS", 80.0)], {"AAA.IS": yuk.iloc[5]}, f) == 1
    assert G.siralama_deftere_yaz(idx[5], [("AAA.IS", 80.0)], {"AAA.IS": yuk.iloc[5]}, f) == 0   # aynı gün iki kez yazılmaz
    G.siralama_deftere_yaz(idx[30], [("AAA.IS", 80.0)], {"AAA.IS": yuk.iloc[30]}, f)
    aylar = G.siralama_aylari({"AAA.IS": yuk}, endeks, f, ufuk=21)
    assert [z["tamam"] for z in aylar] == [True, False]               # ilki 21 gün doldu, ikincisi sürüyor
    assert aylar[0]["gun_sayisi"] == 21 and aylar[0]["fark"] > 0 and aylar[0]["endeks"] == 0
    assert aylar[1]["gun_sayisi"] == 9 and aylar[1]["getiri"] > 0     # süren ayda bugüne kadarki getiri
    sk = G.siralama_karnesi({"AAA.IS": yuk}, endeks, f, ufuk=21)
    assert sk["n"] == 1 and sk["kazanan"] == 1.0                     # yalnızca tamamlanan ay sayılır


def test_karne_ozeti_ve_json(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(G, "OLAY_CANLI_BAS", BAS)
    fo, fs, fj = tmp_path / "olay.csv", tmp_path / "sira.csv", tmp_path / "karne.json"
    idx = pd.bdate_range("2026-01-01", periods=30)
    dus = pd.Series(np.linspace(100, 90, 30), index=idx)
    endeks = pd.Series(np.full(30, 1000.0), index=idx)
    G.olay_deftere_yaz("AAA.IS", _ol(idx[[0]], {0: ["geritest_asagi"]}), dus, {"geritest_asagi": {"kanitli": True}}, fo, BAS)
    oz = G.karne_ozeti({"AAA.IS": dus}, endeks, {"AAA.IS": endeks}, {"kisa": {"n": 0}}, fo, fs)
    assert oz["siralama"]["aylar"] == [] and oz["siralama"]["canlida_tuttu"] is None
    o = oz["olay"][0]
    assert o["anahtar"] == "geritest_asagi" and o["n"] == 1 and o["canlida_tuttu"] is None   # 30 kayıt dolmadan karar yok
    G.karne_json_yaz(oz, fj)
    assert json.loads(fj.read_text(encoding="utf-8"))["olay"][0]["olcut_n"] == G.OLCUT_OLAY_N
