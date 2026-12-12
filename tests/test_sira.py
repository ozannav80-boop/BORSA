"""RAPOR_19 (sıra grupları) ve Karar sekmesinin üstündeki portföy kartı."""
import numpy as np
import pandas as pd

import kanit as K
from olcum import sira_testi as T


def test_grup_adi_sinirlari():
    assert T.grup_adi(1) == "1–5" and T.grup_adi(5) == "1–5"
    assert T.grup_adi(6) == "6–10" and T.grup_adi(25) == "21–25"
    assert T.grup_adi(26) == "26+" and T.grup_adi(31) == "26+" and T.grup_adi(40) == "26+"


def test_grup_getirileri_ve_spearman():
    ay = pd.DatetimeIndex(["2024-01-31", "2024-02-29"])
    semboller = [f"H{i}" for i in range(12)]
    # sıra i+1 olan hissenin getirisi -i/100: iyi sıra = yüksek getiri → Spearman -1
    G = pd.DataFrame([[-i / 100 for i in range(12)]] * 2, index=ay, columns=semboller)
    siralar = {a: {s: i + 1 for i, s in enumerate(semboller)} for a in ay}
    xu = pd.Series([0.01, 0.01], index=ay)
    F, rho = T.grup_getirileri(siralar, G, xu)
    assert np.allclose(rho.values, -1.0)
    assert np.isclose(F.loc[ay[0], "1–5"], np.mean([0, -0.01, -0.02, -0.03, -0.04]) - 0.01)
    assert np.isclose(F.loc[ay[0], "11–15"], np.mean([-0.10, -0.11]) - 0.01)
    assert F["26+"].isna().all()


def test_gecer_mi_ucuncu_donem_sart():
    iyi = {"grup": {g: 0.0 for g in T.GRUPLAR}, "rho": -0.1}
    iyi["grup"]["1–5"], iyi["grup"]["26+"] = 0.02, -0.01
    o = {d: dict(iyi) for d in T.DONEMLER}
    assert T.gecer_mi(o)
    kotu = dict(iyi, rho=0.05)
    assert not T.gecer_mi(dict(o, son_sinav=kotu))
    assert not T.gecer_mi({d: o[d] for d in ("gelistirme", "dogrulama")})


def _kayit():
    liste = [{"sembol": f"H{i}.IS", "puan": 100 - i} for i in range(31)]
    return {"gecti": True, "ilk_n": 5, "son": {"tarih": "2026-12-11", "liste": liste}}


def _sira():
    return {"gecti": True, "zayif": True, "gruplar": T.GRUPLAR, "grup_boy": 5,
            "donem": {"dogrulama": {"grup": {"1–5": 0.0193, "6–10": 0.0004, "11–15": -0.0052, "16–20": 0.0077,
                                             "21–25": -0.0059, "26+": -0.0063}}}}


def test_portfoy_ozeti_hisse_yeri():
    k, s = _kayit(), _sira()
    o = K.portfoy_ozeti("H0.IS", k, s)
    assert o["ilk"] == ["H0", "H1", "H2", "H3", "H4"] and o["degisim"] == "31.12.2026" and o["tarih"] == "11.12.2026"
    assert o["sira"] == 1 and o["renk"] == "poz" and "ilk 5'inde" in o["cumle"] and "%+1,93" in o["cumle"]
    o = K.portfoy_ozeti("H12.IS", k, s)
    assert o["sira"] == 13 and o["grup"] == "11–15" and o["renk"] == "ai" and "ortasında" in o["cumle"]
    o = K.portfoy_ozeti("H30.IS", k, s)
    assert o["grup"] == "26+" and o["renk"] == "neg" and "en altında" in o["cumle"]


def test_portfoy_ozeti_liste_disi_ve_abd():
    k, s = _kayit(), _sira()
    assert "listesinde yok" in K.portfoy_ozeti("ZZZ.IS", k, s)["cumle"]
    o = K.portfoy_ozeti("AAPL", k, s, abd_kayit={})
    assert o["sira"] is None and "yalnızca BIST" in o["cumle"]
    o = K.portfoy_ozeti("AAPL", k, s, abd_kayit={"gecti": False, "son": {"tarih": "2026-12-11", "liste": [{"sembol": "AAPL"}]}})
    assert o["sira"] is None and "ABD'de de ölçüldü" in o["cumle"] and "tutmadı" in o["cumle"]


def test_portfoy_ozeti_abd_gectiyse():
    abd = {"gecti": True, "ilk_n": 5, "dogrulama": {"fazla_xu": 0.004},
           "son": {"tarih": "2026-12-11", "liste": [{"sembol": x} for x in ["V", "MA", "AAPL", "KO", "PG", "XOM", "JPM"]]}}
    o = K.portfoy_ozeti("AAPL", _kayit(), _sira(), abd_kayit=abd)
    assert o["piyasa"] == "ABD" and o["sira"] == 3 and o["renk"] == "poz" and "%+0,40" in o["cumle"]
    o = K.portfoy_ozeti("JPM", _kayit(), _sira(), abd_kayit=abd)
    assert o["sira"] == 7 and o["renk"] == "ai"
    assert "yok" in K.portfoy_ozeti("TSLA", _kayit(), _sira(), abd_kayit=abd)["cumle"]
    assert K.portfoy_ozeti("H0.IS", {"gecti": True}, _sira()) is None


def test_portfoy_ozeti_sira_dosyasi_yoksa():
    o = K.portfoy_ozeti("H0.IS", _kayit(), {})
    assert o["sira"] == 1 and o["grup"] is None and "Geçmişte" not in o["cumle"]


def test_siralama_denemeleri_notu():
    iyi = {"karar": {"artik": {"gecti": False}, "uyari": {"gecti": False}, "tampon": {"gecti": False}}, "secilen": None}
    abd = {"gecti": False, "donem": {d: {"fazla_idx": x} for d, x in
                                     (("gelistirme", 0.0), ("dogrulama", 0.0047), ("son_sinav", -0.0026))}}
    n = K.siralama_denemeleri_notu(iyi, abd)
    assert "RAPOR_20" in n and "kural değişmedi" in n and "RAPOR_21" in n and "tutmadı" in n and "%+0,47" in n
    iyi["karar"]["artik"]["gecti"], iyi["secilen"] = True, "artik"
    assert "kurala eklenen: piyasadan arındırılmış momentum" in K.siralama_denemeleri_notu(iyi, {}, {})
    assert K.siralama_denemeleri_notu({}, {}, {}) == ""


def test_saglamlik_cumlesi():
    k = {"gecti": True, "yol": 5000, "donem": {d: {"yuzdelik": x} for d, x in
                                               (("gelistirme", 0.996), ("dogrulama", 0.986), ("son_sinav", 0.993))}}
    c = K.saglamlik_cumlesi(k)
    assert "%99,6 / %98,6 / %99,3" in c and "seçimden geliyor" in c
    k["gecti"] = False
    assert "belirgin ayrılmıyor" in K.saglamlik_cumlesi(k)
    assert K.saglamlik_cumlesi({}) == ""


def test_denemeler_notu_sektor():
    sek = {"gecti": False, "donem": {d: {"fazla_idx": -0.001} for d in ("gelistirme", "dogrulama", "son_sinav")}}
    n = K.siralama_denemeleri_notu({}, {}, sek)
    assert "RAPOR_23" in n and "tutmadı" in n and "%-0,10" in n


def _aylar():
    return {"aylar": [
        {"secim_gunu": "2026-10-30", "secim": ["A", "B"], "getiri": 0.05, "endeks": 0.01, "fark": 0.04, "tamam": True, "son_gun": "2026-12-01"},
        {"secim_gunu": "2026-05-26", "secim": ["C"], "getiri": -0.10, "endeks": 0.03, "fark": -0.13, "tamam": True, "son_gun": "2026-07-01"},
        {"secim_gunu": "2026-11-30", "secim": ["K", "T"], "getiri": 0.012, "endeks": 0.004, "fark": 0.008, "tamam": False, "son_gun": "2026-12-11"}]}


def test_tutma_ayi():
    assert K.tutma_ayi("2026-11-30") == "Aralık 2026"
    assert K.tutma_ayi("2026-12-31") == "Ocak 2027"
    assert K.tutma_ayi("2026-05-26") == "Haziran 2026"


def test_aylar_satirlari_ve_suren_ay():
    satir, ozet = K.aylar_satirlari(_aylar())
    assert satir[0]["Ay"].startswith("Aralık 2026 (sürüyor") and satir[-1]["Ay"] == "Kasım 2026"
    assert "2 tamamlanan ayda" in ozet and "1 ayda geçti" in ozet and "%-13,00" in ozet and "%-4,50" in ozet
    c = K.suren_ay_cumlesi(_aylar())
    assert "30.11.2026" in c and "K, T" in c and "%+1,20" in c and "11.12.2026" in c
    assert K.aylar_satirlari({}) == ([], "") and K.suren_ay_cumlesi({}) == ""
