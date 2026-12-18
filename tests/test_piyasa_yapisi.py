"""piyasa_yapisi: elle hazırlanmış 6 örnek + gün gün veri eklenince geçmiş olayın değişmemesi (karne [3])."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import piyasa_yapisi as PY


def zig(noktalar, adim=6, iğne=None):
    """Kapanış yolu: noktalar arasında doğrusal, her bacak `adim` gün. H/L kapanışın ±0,1'i (iğne yok).
    iğne: {gün: yüksek} gün içi aşma (kapanış değişmez)."""
    c = [float(noktalar[0])]
    for a, b in zip(noktalar[:-1], noktalar[1:]):
        c += list(np.linspace(a, b, adim + 1)[1:])
    c = np.array(c)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + 0.1
    l = np.minimum(o, c) - 0.1
    if iğne:
        for k, v in iğne.items():
            h[k] = v
    idx = pd.bdate_range("2020-01-06", periods=len(c))
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": 1000.0}, index=idx)


def turler(d):
    ol, _, _ = PY.olaylar(d, "gunluk")
    return [(e["tur"], e["yon"], round(e["seviye"], 1)) for e in ol]


# Örnek 1: yükseliş yapısı kurulduktan sonra son tepenin üstünde kapanış = BOS yukarı.
def test_ornek1_yukseliste_yukari_bos():
    d = zig([10, 20, 15, 25, 20, 30])
    t = turler(d)
    # 20 tepesi kırıldığında henüz iki tepe/iki dip yok → kırılım; 25 kırıldığında yapı yükseliş → BOS
    assert t[-1] == ("BOS", 1, 25.1)
    assert t[0][0] == "KIRILIM"


# Örnek 2: yükseliş yapısında son dibin altında kapanış = CHoCH aşağı (eski motor bunu hiç izlemiyordu).
def test_ornek2_yukseliste_asagi_choch():
    d = zig([10, 20, 15, 25, 20, 30, 18])
    t = turler(d)
    assert ("CHoCH", -1, 19.9) in t
    e = [x for x in t if x[1] == -1][0]
    assert e[0] == "CHoCH"


# Örnek 3: düşüş yapısında son tepenin üstünde ilk kapanış = CHoCH yukarı.
def test_ornek3_duseste_yukari_choch():
    d = zig([30, 20, 25, 15, 20, 10, 22])
    t = turler(d)
    yukari = [x for x in t if x[1] == 1]
    assert yukari and yukari[0][0] == "CHoCH" and yukari[0][2] == 20.1


# Örnek 4: düşüş yapısında son dibin altında kapanış = BOS aşağı.
def test_ornek4_duseste_asagi_bos():
    d = zig([30, 20, 25, 15, 20, 10])
    t = turler(d)
    assert t[-1] == ("BOS", -1, 14.9)


# Örnek 5: kararsız (genişleyen: yükselen tepe + alçalan dip) yapıda kırılım CHoCH değil "KIRILIM".
def test_ornek5_kararsizda_kirilim():
    d = zig([20, 25, 18, 27, 15, 30])
    t = turler(d)
    assert t[-1][0] == "KIRILIM" and t[-1][1] == 1
    assert all(x[0] != "CHoCH" for x in t)


# Örnek 6: yalnız iğne ile tepenin üstüne çıkış (kapanış altta) olay değildir.
def test_ornek6_igne_sayilmaz():
    d = zig([10, 20, 15, 25, 20, 24.5, 21])
    gun = int(np.argmax(d["Close"].to_numpy()[24:])) + 24
    d2 = d.copy()
    d2.iloc[gun, d2.columns.get_loc("High")] = 26.0      # iğne 25,1 tepesinin üstünde
    assert all(abs(x[2] - 25.1) > 0.01 for x in turler(d2))


def test_tur_kirilim_gunu_sabit_sonra_degismez():
    """Örnek 2'de BOS yukarı, ardından gelen aşağı CHoCH'tan sonra da BOS olarak kalır."""
    d = zig([10, 20, 15, 25, 20, 30, 18])
    ol, _, _ = PY.olaylar(d)
    bos = [e for e in ol if e["tur"] == "BOS" and e["yon"] == 1]
    assert bos and bos[-1]["yapi"] == "yukselis"


def _ver(sembol):
    p = Path(__file__).resolve().parents[1] / "olcum" / "onbellek" / f"{sembol}_1d.parquet"
    if not p.exists():
        pytest.skip("önbellek yok")
    return pd.read_parquet(p)


@pytest.mark.parametrize("sembol", ["TUPRS_IS", "BIMAS_IS", "THYAO_IS"])
def test_gun_gun_eklenince_gecmis_olay_degismez(sembol):
    d = _ver(sembol).tail(400)
    tam, _, _ = PY.olaylar(d)
    tam_h, _, _ = PY.olaylar(d, "haftalik")
    for k in range(150, len(d), 7):
        kes, _, _ = PY.olaylar(d.iloc[:k])
        assert len(kes) <= len(tam)
        for a, b in zip(kes, tam):
            assert {f: a[f] for f in PY.DEGISMEZ} == {f: b[f] for f in PY.DEGISMEZ}
            if a["geri_dondu"] is not None:
                assert a["geri_dondu"] == b["geri_dondu"]
        # kesilmiş veride olmayan olay tam veride kesimden sonra olmalı
        for b in tam[len(kes):]:
            assert b["i"] >= k
        kh, _, _ = PY.olaylar(d.iloc[:k], "haftalik")
        for a, b in zip(kh, tam_h):
            assert (a["tur"], a["yon"], a["seviye"], a["tarih"]) == (b["tur"], b["yon"], b["seviye"], b["tarih"])


def test_vade_durumu_bozan_fiyat():
    d = zig([10, 20, 15, 25, 20, 30, 27, 32])
    v = PY.vade_durumu(d)
    assert v["yon"] == "yukselis"
    assert v["bozan_fiyat"] is not None and v["bozan_yon"] == "alti"
    assert "altında" in v["metin"]


def test_grafik_son_uc_olay():
    d = _ver("TUPRS_IS").tail(400)
    g = PY.grafik_olaylari(d, 3)
    assert 1 <= len(g) <= 3
    assert all({"tarih", "seviye", "etiket"} <= set(x) for x in g)
