"""tepki_motoru: geleceği görmez, kurallar sınırların içinde, ölçümü geçmeyen kurulum AL demez."""
import pytest

import analiz_motoru as M
import tepki_motoru as T


def _veri(s="BIMAS.IS"):
    d = M.onbellek_yukle(s)
    if d is None:
        pytest.skip("önbellek yok")
    return M.naif(d)


def test_ayni_veri_ayni_sonuc():
    d = _veri()
    x = d.iloc[:-30]
    a = float(M._atr(x).iloc[-1])
    once = T.kisa_vade(x, a, M.seviyeler(x, a), olcum={})
    tam = d.iloc[:-30].copy()                            # aynı güne kadar kesilmiş veri: sonuç aynı olmalı
    sonra = T.kisa_vade(tam, a, M.seviyeler(tam, a), olcum={})
    assert once["satirlar"] == sonra["satirlar"]


@pytest.mark.parametrize("s", ["BIMAS.IS", "TUPRS.IS", "THYAO.IS", "ASELS.IS"])
def test_sinirlar(s):
    d = _veri(s)
    a = float(M._atr(d).iloc[-1])
    c = float(d["Close"].iloc[-1])
    kv = T.kisa_vade(d, a, M.seviyeler(d, a), olcum={})
    for b in kv["bolgeler"]["alt"] + kv["bolgeler"]["ust"]:
        assert abs(b["orta"] - c) <= T.BAKIS_ATR * a + a          # uzak seviye uydurulmaz
    for p in kv["planlar"]:
        assert p["giris"] - p["zarar_kes"] >= T.ZK_MIN_ATR * a - 0.5   # zarar kes en az 1 ATR (fiyat adımı payı)
        assert p["hedef1"] > p["giris"] and p["hedef2"] >= p["hedef1"]
        if p["kod"] == "tepki":
            assert p["giris"] <= c and c - p["giris"] <= 2 * a + 1
        if p["kod"] == "tetik":
            assert p["giris"] - p["zarar_kes"] <= T.TETIK_ZK_MAX_ATR * a + 1
            assert p["giris"] - c <= 1.5 * a + 1


def test_olcumsuz_al_demez():
    d = _veri()
    a = float(M._atr(d).iloc[-1])
    kv = T.kisa_vade(d, a, M.seviyeler(d, a), olcum={})
    assert all("gözlem" in p["etiket"] for p in kv["planlar"])
    kv = T.kisa_vade(d, a, M.seviyeler(d, a), olcum={"tepki": {"n": 300, "gecti": False}, "tetik": {"n": 10, "gecti": True}})
    assert all("gözlem" in p["etiket"] for p in kv["planlar"])


def test_analiz_nesnesi_ve_ekran():
    import analiz_ekran as AE
    d = _veri()
    a = M.analiz_et("BIMAS.IS", d, benzer=False)
    assert a.kisa_vade and "hata" not in a.kisa_vade
    h = AE.kisa_vade_html(a)
    assert "KISA VADE (1-10 GÜN)" in h and "UZUN VADE" in h and "/10" in h and "Yatırım tavsiyesi değildir" in h
    assert len(AE.koc_kisa(a)) == 5
    tp = AE.teknik_puan(a)
    assert 0 <= tp["toplam"] <= 10 and sum(m for _, _, m, _ in tp["parcalar"]) == 10


@pytest.mark.parametrize("s", ["BIMAS.IS", "THYAO.IS", "TUPRS.IS"])
def test_senaryo_agaci_ve_uzun_vade(s):
    import vade_ekran as V
    import uzun_vade as UV
    d = _veri(s)
    a = M.analiz_et(s, d, benzer=False)
    sa = V.kisa_veri(a)
    for dal in sa["dallar"]:
        assert dal["baslik"] and dal["eylem"]
        if dal["plan"] and dal["adet"]:
            p = dal["plan"]                                  # adet: zarar kese gelirse sermayenin en çok %1'i
            assert dal["adet"] * (p["giris"] - p["zarar_kes"]) <= sa["sermaye"] * sa["risk_orani"] * sa["carpan"] + 1e-6
    h = V.kisa_html(a)
    assert "ŞU OLURSA ŞUNU YAP" in h and "Yatırım tavsiyesi değildir" in h
    u = UV.uzun_vade(d, a)
    assert len(u["sablon"]) == 7 and u["evre"]["evre"] in (1, 2, 3, 4)
    assert "SENARYOLAR (HAFTALIK" in V.uzun_html(a, d)
    tz = d.copy(); tz.index = tz.index.tz_localize("Europe/Istanbul")     # saat dilimli veriyle de çökmez
    assert "hesaplanamadı" not in V.uzun_html(a, tz)


def test_uzun_vade_tamamlanmamis_hafta_yok():
    import uzun_vade as UV
    d = _veri()
    x = d[d.index.weekday != 4].iloc[:-1] if d.index[-1].weekday() == 4 else d
    w = UV.haftalik(x)
    assert w.index[-1] <= x.index[-1] or x.index[-1].weekday() == 4


def test_ozellikler_ekranda_duruyor():
    """Kullanıcı kuralı: hiçbir özellik silinmez, gizlenmez. Hisse sayfası bunların hepsini çağırmaya devam etmeli."""
    import inspect
    import re
    kaynak = open(M.KOK / "yatirim_paneli.py", encoding="utf-8-sig").read()
    govde = kaynak[kaynak.index("def analiz_ilk_bakis"):kaynak.index("def ozet_ekrani")]
    for ad in ("analiz_karti", "grafik_cizgileri", "tepki_cizgileri", "donus_noktalari", "ayrinti_karti_html", "koc_bolumleri",
               "kendi_plani", "puan_html", "kisa_html", "uzun_html", "analist_html", "uzun_analist_html",
               "grafik_sade", "donus_yazisi"):
        assert ad in govde, f"ekrandan düştü: {ad}"
    assert "Trader koçu" in govde
    import analiz_ekran as AE
    import vade_ekran as V
    for ad in ("koc_bolumleri", "koc_kisa", "kisa_vade_html", "teknik_puan", "tepki_cizgileri", "karar_karti_html", "alim_satirlari"):
        assert callable(getattr(AE, ad, None)), ad
    assert "koc_kisa" in inspect.getsource(V.kisa_html)


def test_fiyatlar_fiyat_adiminda():
    import re
    import vade_ekran as V
    a = M.analiz_et("BIMAS.IS", _veri(), benzer=False)
    for p in re.findall(r"(\d{2,4}),(\d{2})", V.kisa_html(a)):
        kurus = int(p[1])
        if int(p[0]) >= 250:                                  # 250-500 TL arası adım 0,25
            assert kurus % 25 == 0, p


def test_sade_grafik_en_cok_4_etiket_ve_cakismaz():
    import vade_ekran as V
    for s in ("BIMAS.IS", "TUPRS.IS", "THYAO.IS", "ASELS.IS"):
        a = M.analiz_et(s, _veri(s), benzer=False)
        cz = V.grafik_sade(a)
        et = [c for c in cz if c[1]]
        assert len(et) <= 4, (s, cz)
        for i, c in enumerate(et):
            for d in et[i + 1:]:
                assert abs(c[0] - d[0]) >= 0.35 * a.atr, (s, c, d)
        assert "Momentum:" in V.analist_html(a)
