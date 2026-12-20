"""SARTNAME 3-4: tek motor. Ekran kodu hesap yapmaz, eski motorlar karar için çağrılmaz; karar kuralları (yasaklar)."""
import ast
import inspect
from pathlib import Path

import pandas as pd
import pytest

import analiz_ekran as AE
import analiz_motoru as AM

KOK = Path(__file__).resolve().parents[1]
ESKI = {"trader", "islem_plani", "karar_dili", "yapi_motoru", "harita", "plan_karti", "seviye_ozeti", "motor",
        "trader_kurulum", "senaryo"}


def _importlar(agac):
    out = set()
    for n in ast.walk(agac):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module.split(".")[0])
    return out


@pytest.mark.parametrize("dosya", ["analiz_motoru.py", "analiz_ekran.py", "anlatim_motoru.py", "piyasa_yapisi.py"])
def test_yeni_motor_eski_motorlari_cagirmaz(dosya):
    agac = ast.parse((KOK / dosya).read_text(encoding="utf-8"))
    assert not (_importlar(agac) & ESKI), _importlar(agac) & ESKI


def test_ekran_kodu_hesap_yapmaz():
    """analiz_ekran ve paneldeki ilk bakış fonksiyonu numpy/pandas hesabı ya da eski motor çağrısı içermez."""
    agac = ast.parse((KOK / "analiz_ekran.py").read_text(encoding="utf-8"))
    assert "numpy" not in _importlar(agac)
    import yatirim_paneli as P
    kaynak = inspect.getsource(P.analiz_ilk_bakis)
    for ad in ESKI | {"_trader", "_ip", "_kd", "_ym", "_oz", "np.", "rolling(", "gostergeler("}:
        assert ad + "." not in kaynak and (ad not in kaynak if ad.endswith(("(", ".")) else True), ad


def test_ozet_once_tek_motoru_gosterir():
    import yatirim_paneli as P
    k = inspect.getsource(P.ozet_ekrani)
    assert k.index("analiz_ilk_bakis") < k.index("_ozet_derin")
    assert "Derin analiz" in k


@pytest.fixture(scope="module")
def ornek():
    ev = AM.evren_yukle(canli=False)
    if "TUPRS.IS" not in ev:
        pytest.skip("önbellek yok")
    e = AM.onbellek_yukle("XU100.IS", canli=False)
    out = []
    for s in ("TUPRS.IS", "BIMAS.IS", "THYAO.IS", "GARAN.IS"):
        for t in ("2026-06-30", "2026-11-27"):
            out.append(AM.analiz_et(s, ev[s], e, ev, tarih=t, benzer=False))
    return [a for a in out if a is not None]


def test_tuketiciler_ayni_sayilari_yazar(ornek):
    for a in ornek:
        k = a.karar
        tg, pdf, ib = AE.telegram_metni(a), AE.pdf_bolumu(a), AE.ilk_bakis(a)
        for metin in (tg, pdf, a.ozet):
            assert AM._f(k["iptal_kisa"]) in metin
            assert k["giris"] in metin and k["hisse"] in metin
        assert k["iptal_kisa_metin"] in ib["iptal"]
        cz, yo = AE.grafik_cizgileri(a)
        assert any(abs(p - k["iptal_kisa"]) < 1e-9 for p, _, _ in cz)
        assert yo == a.yapi["grafik"]


def test_karar_yasaklari(ornek):
    for a in ornek:
        k, r = a.karar, a.risk
        if k["giris"] == "ŞARTLAR TAMAM":
            assert a.piyasa.get("isik") != "kirmizi"
            assert r["ro"] is not None and r["ro"] >= AM.RO_MIN
        if k["giris"] == "BEKLE":
            # GOREV_10 madde 3: uygun alım yeri yoksa fiyat uydurulmaz, açıkça "yok" denir; varsa fiyat yazılır.
            uygun = a.seviyeler["kapilar"]["uygunlar"]
            assert (k["beklenen_fiyat"] is not None) == bool(uygun)
            if not uygun:
                assert AM.YOK_METNI in k["beklenen_metin"] and AE.alim_satirlari(a)[0][0] == "Yok"
                assert AM.YOK_METNI in AE.telegram_metni(a) and AM.YOK_METNI in AE.pdf_bolumu(a)
        if k["hisse"] == "GÜÇLÜ" and k["giris"] != "ŞARTLAR TAMAM":
            assert k["etiket"] == "Güçlü hisse, yanlış yer"
        assert len(a.anlatim) <= 8
        assert AM.TAVSIYE_DEGIL in AE.telegram_metni(a)


def test_risk_elle_hesap(ornek):
    import math
    from plan import fiyat_adimi
    for a in ornek:
        r = a.risk
        assert r["giris"] - r["zarar_kes"] >= AM.ZK_MIN_ATR * a.atr - 1e-6
        assert r["lot"] == math.floor(r["sermaye"] * r["risk_orani"] / (r["giris"] - r["zarar_kes"]))
        for p in (r["giris"], r["zarar_kes"]) + ((r["hedef"],) if r["hedef"] else ()):
            adim = fiyat_adimi(p, True)
            assert abs(round(p / adim) * adim - p) < 1e-6
        if r["hedef"]:
            # GOREV_10 madde 4: oran masraf sonrası (her yönde binde 1,5 komisyon + 1 fiyat adımı); brüt oran ayrı alanda.
            al = (r["giris"] + fiyat_adimi(r["giris"], True)) * 1.0015
            sat = lambda p: (p - fiyat_adimi(p, True)) * 0.9985
            assert abs(r["ro"] - (sat(r["hedef"]) - al) / (al - sat(r["zarar_kes"]))) < 1e-9
            assert abs(r["ro_brut"] - (r["hedef"] - r["giris"]) / (r["giris"] - r["zarar_kes"])) < 1e-9
            assert r["ro"] < r["ro_brut"]
            # ilk güçlü engel ile giriş arasında güçlü direnç gizlenmez
            ara = [b for b in a.seviyeler["tum_ust"] if r["giris"] < b["alt"] < r["hedef"] and b["guclu"]]
            assert not ara


def test_seviye_rolleri(ornek):
    for a in ornek:
        for b in a.seviyeler["destekler"]:
            assert b["ust"] < a.fiyat and not (b["alt"] <= a.fiyat <= b["ust"])
            assert b["ust"] - b["alt"] <= AM.GENISLIK_MAX_ATR * a.atr + 1e-9
            assert b["son_tarih"] is not None and b["neden"]
        for b in a.seviyeler["direncler"]:
            assert b["alt"] > a.fiyat
        assert len(a.seviyeler["destekler"]) <= 2 and len(a.seviyeler["direncler"]) <= 2


def test_gelecegi_gormez():
    """t tarihli analiz, t'den sonraki veri eklenince değişmez."""
    ev = AM.evren_yukle(canli=False)
    if "TUPRS.IS" not in ev:
        pytest.skip("önbellek yok")
    e = AM.onbellek_yukle("XU100.IS", canli=False)
    d = ev["TUPRS.IS"]
    t = "2026-09-30"
    a1 = AM.analiz_et("TUPRS.IS", d, e, ev, tarih=t, benzer=True)
    kesik = {s: AM.kes(x, t) for s, x in ev.items()}
    a2 = AM.analiz_et("TUPRS.IS", AM.kes(d, t), AM.kes(e, t), kesik, tarih=None, benzer=True)
    assert a1.kisa() == a2.kisa()
    assert a1.anlatim == a2.anlatim
    assert a1.benzer.get("sayi") == a2.benzer.get("sayi")


def test_tv_grafik_saat_dilimli_veri():
    """Canlı Yahoo verisi saat dilimli gelir; yapı olayı çizimi çökmemeli (18.12.2026 panelde bulunan hata)."""
    import yatirim_paneli as P
    from gostergeler import gostergeler
    d = AM.onbellek_yukle("TUPRS.IS", canli=False)
    if d is None:
        pytest.skip("önbellek yok")
    d = d.tail(400).copy()
    d.index = d.index.tz_localize("Europe/Istanbul")
    g = gostergeler(d)
    a = AM.analiz_et("TUPRS.IS", d[["Open", "High", "Low", "Close", "Volume"]], benzer=False)
    cz, yo = AE.grafik_cizgileri(a)
    P.tv_grafik(g, {"atr": a.atr}, None, "TUPRS.IS", "TRY", sade=True, ek_cizgi=cz, yapi_olaylari=yo)
    P.tv_grafik(g, {"atr": a.atr}, None, "TUPRS.IS", "TRY", sade=True)


def _kusurat_farki(semboller, gunler=(-1, -45)):
    """Yahoo'nun indirişten indirişe küsurat farkı (ölçülen en büyük göreli fark 2,35e-7) kaç analizde neyi değiştiriyor?"""
    import numpy as np
    ev, e = AM.evren_yukle(canli=False), AM.onbellek_yukle("XU100.IS")
    r, n = np.random.default_rng(7), {"deneme": 0, "karar": 0, "iptal": 0, "alim": 0, "seviye": 0}
    for s in semboller:
        for g in gunler:
            t = ev[s].index[g]
            x = ev[s].loc[:t].tail(900)
            y = x.copy()
            f = ["Open", "High", "Low", "Close"]
            y[f] = y[f] * (1 + r.uniform(-2.35e-7, 2.35e-7, (len(y), 4)))
            a, b = (AM.analiz_et(s, d, e, ev, tarih=t, benzer=False) for d in (x, y))
            al = lambda z: [(k["giris"], k["zarar_kes"], k["hedef"]) for k in z.seviyeler["kapilar"]["uygunlar"]]
            sv = lambda z: [b_["ana"] for b_ in z.seviyeler["destekler"] + z.seviyeler["direncler"]]
            n["deneme"] += 1
            n["karar"] += (a.karar["giris"], a.karar["hisse"]) != (b.karar["giris"], b.karar["hisse"])
            n["iptal"] += a.karar["iptal_kisa"] != b.karar["iptal_kisa"]
            n["alim"] += al(a) != al(b)
            n["seviye"] += sv(a) != sv(b)
    return n


@pytest.mark.skipif(not (KOK / "olcum" / "onbellek").exists(), reason="önbellek yok")
def test_kusurat_farki_sonucu_degistirmez(monkeypatch):
    """20.12.2026: aynı günün aynı fiyatıyla site BIMAS iptalini 375,50, Bugün listesi 369,25 yazıyordu. Neden: düzeltilmiş fiyatın
    0,0001 TL'lik indirme farkı. İkinci yarı, yuvarlama olmadan testin hatayı gerçekten yakaladığını gösterir."""
    s = ["AEFES.IS", "AKBNK.IS", "BIMAS.IS", "DOAS.IS", "EREGL.IS", "FROTO.IS", "GARAN.IS", "KCHOL.IS", "TCELL.IS", "THYAO.IS", "TUPRS.IS"]
    n = _kusurat_farki(s)
    assert n["karar"] == n["iptal"] == n["alim"] == n["seviye"] == 0, n
    monkeypatch.setattr(AM, "kurusla", lambda d: d)
    eski = _kusurat_farki(s)
    assert eski["iptal"] + eski["alim"] + eski["seviye"] >= 3, eski
