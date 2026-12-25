"""GOREV_10 karnesi 5, 6, 9 ve DUZELTME C/F: bütün ekranlar aynı kararı ve fiyatı gösterir; veri hatası gizlenmez."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import analiz_ekran as AE
import analiz_motoru as AM
from yardimci import sabit_ohlcv

KOK = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def veri():
    ev = {s: d for s in AM.bist50() if (d := AM.onbellek_yukle(s)) is not None}
    e = AM.onbellek_yukle("XU100.IS")
    if len(ev) < AM.GUC_MIN_HISSE or e is None:
        pytest.skip("önbellek yok")
    return ev, e


# ---------------------------------------------------------------- sabit veri ve sabit saat: takvime, ağa ve makinedeki önbelleğe bağlı değil
SABIT_AN = datetime(2026, 12, 11, 20, 0)                         # tests/veri/TUPRS_IS_20261211.csv'nin son günü, kapanıştan sonra


@pytest.fixture(scope="module")
def sabit_fiyatlar():
    """TUPRS gerçek (depodaki kayıt); BIST 100 ve öteki hisseler aynı günlerde, tohumu sabit üretilmiş fiyatlar."""
    t = pd.read_csv(KOK / "tests" / "veri" / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True)
    out = {s: sabit_ohlcv(len(t), seed=i).set_axis(t.index) for i, s in enumerate(["XU100.IS", *AM.bist50()])}
    return {**out, "TUPRS.IS": t}


@pytest.fixture
def sabit_ortam(sabit_fiyatlar, monkeypatch):
    """Fiyatı depodan okutur, motorun saatini SABIT_AN'a alır. Güncellik denetimi açık kalır; dönen işlev saati değiştirir."""
    import streamlit as st

    import kurum.ekran as KE
    import kurum.grafik as KG
    import yatirim_paneli as P
    from kurum import veri_motoru

    def temizle():                                               # motorun önbellek anahtarında saat yok: saat değişince eski analiz dönmesin
        st.cache_data.clear()
        P._evren_onbellek.clear()
        AM.evren_ayarla(None)

    def saat(an):
        temizle()
        monkeypatch.setattr(veri_motoru, "simdi_tr", lambda: an)
        monkeypatch.setattr(KG, "simdi_tr", lambda: an)
    oku = lambda s, canli=True: sabit_fiyatlar[s].copy() if s in sabit_fiyatlar else None
    monkeypatch.setattr(AM, "onbellek_yukle", oku)
    monkeypatch.setattr(P, "ham_fiyat", oku)
    monkeypatch.setattr(P, "benchmark_yukle", oku)
    monkeypatch.setattr(P, "canli_gun", lambda s: None)
    monkeypatch.setattr(P._ens, "beklenen_son_kapanis", lambda *a, **k: SABIT_AN.date())
    monkeypatch.setattr(KE, "_saatlik", lambda s: None)
    monkeypatch.setattr(KE, "_bilanco_gunu", lambda *a: None)
    monkeypatch.setattr(KE, "_temettu_gunu", lambda *a: None)
    saat(SABIT_AN)
    yield saat
    temizle()


# ---------------------------------------------------------------- tek liste: Bugün, tarayıcı, Özet, Analiz
def test_50_hissede_ekranlar_arasi_fark_yok(veri):
    """Bugün ve tarayıcı (5 yıllık veri) ile hisse sayfası (bütün geçmiş) aynı kararı, alım yerini ve iptali gösterir."""
    import motor_liste as ML
    ev, e = veri
    kisa = {s: d.iloc[-1255:] for s, d in ev.items()}
    liste = {z["sembol"]: z for z in ML.olustur(kisa, e.iloc[-1255:])["kararlar"]}
    assert set(liste) == set(ev)
    for s, d in ev.items():
        a = AM.analiz_et(s, d, e, ev, benzer=False)
        z = liste[s]
        assert AE.liste_celiskisi(a, z) == [], (s, AE.liste_celiskisi(a, z))
        assert AE.celiski(a) == [], s
        m = ML.satir_metni(z)
        for metin in (AE.telegram_metni(a), AE.pdf_bolumu(a), AE.karar_karti_html(a), m):
            assert a.karar["giris"] in metin and AM._f(a.karar["iptal_kisa"]) in metin, s
        # E4: fiyatın üstünde iptal yok, yukarı senaryo var, oranı düşük alım yeri yok
        assert a.karar["iptal_kisa"] < a.fiyat and (a.karar["iptal_uzun"] is None or a.karar["iptal_uzun"] < a.fiyat)
        assert AE.senaryolar(a)["yukari"]
        assert all(k["net_ro"] >= AM.RO_MIN for k in a.seviyeler["kapilar"]["uygunlar"])


def test_piyasa_isigi_butun_ekranlarda_ayni(veri):
    """Bugün sayfası ve tarayıcı trader_kurulum ışığını, motor kendi ışığını gösteriyordu: 750 günün 287'sinde farklıydı."""
    import trader_kurulum as T
    ev, e = veri
    for t in e.index[-500::7]:
        assert AM._piyasa(e, {}, t)["isik"] == T.piyasa_isigi(e[e.index <= t])["durum"], t


def test_guc_onbellegi_veri_degisince_yenilenir(veri):
    ev, e = veri
    s = "TUPRS.IS"
    a = AM.guc_listesi(ev, e, None)[0][s]["puan"]
    ev2 = dict(ev)
    ev2[s] = ev[s].assign(Close=ev[s]["Close"] * pd.Series(range(1, len(ev[s]) + 1), index=ev[s].index).pow(-0.5))
    assert AM.guc_listesi(ev2, e, None)[0][s]["puan"] < a


def test_motor_listesi_dosyasi(tmp_path, veri):
    import motor_liste as ML
    ev, e = veri
    d = ML.olustur({s: ev[s] for s in list(ev)[:25]}, e)
    f = tmp_path / "m.json"
    ML.yaz(d, f)
    assert ML.oku(f) == d and ML.denetle(d) == []
    kotu = json.loads(json.dumps(d))
    kotu["kararlar"][0]["portfoy"] = 1
    assert ML.denetle(kotu)
    with pytest.raises(ValueError):
        ML.yaz(kotu, f)
    with pytest.raises(ValueError):
        ML.yaz(dict(d, kararlar=[]), f)                          # veri gelmeyen akşam dünkü kaydı ezmez
    assert ML.oku(f) == d
    import olcum.aksam_gorevi as A
    assert "olcum/sonuclar/motor_kararlari.json" in A.GONDERILECEK


# ---------------------------------------------------------------- çelişki kilidi
def test_celiski_kilidi_farki_yakalar_ve_kaydeder(veri, tmp_path):
    import motor_liste as ML
    ev, e = veri
    a = AM.analiz_et("TUPRS.IS", ev["TUPRS.IS"], e, ev, benzer=False)
    z = ML.satir(a)
    assert AE.liste_celiskisi(a, z) == []
    assert AE.liste_celiskisi(a, dict(z, giris="ŞARTLAR TAMAM")) and AE.liste_celiskisi(a, dict(z, iptal=z["iptal"] + 5))
    assert AE.liste_celiskisi(a, dict(z, gun="2020-01-01", giris="ŞARTLAR TAMAM")) == []      # başka günün kaydı kıyaslanmaz
    f = tmp_path / "c.jsonl"
    AE.celiski_kaydet(a, ["deneme"], f)
    AE.celiski_kaydet(a, ["deneme 2"], f)
    assert [json.loads(x)["neden"] for x in f.read_text(encoding="utf-8").splitlines()] == [["deneme"], ["deneme 2"]]


# ---------------------------------------------------------------- panel (AppTest, ağsız)
def _ekran(sembol, gorunum, kip):
    import streamlit as st

    import analiz_motoru as M
    import motor_liste as ML
    import yatirim_paneli as P
    d, e = M.onbellek_yukle(sembol), M.onbellek_yukle("XU100.IS")
    if kip == "bayat":
        d = d.iloc[:-15]
        e = e.iloc[:-15]
    P.yukle_varlik = lambda s: (d, {"info": {"earningsTimestamp": 1793836800, "exDividendDate": 1790899200, "currency": "TRY"},
                                  "fin": None, "bs": None, "cf": None})
    P.benchmark_yukle = lambda s: e
    P.haberleri_yukle = lambda s: []
    P.google_haber = lambda *a, **k: []
    P.saatlik_yukle = lambda s: None
    P.canli_gun = lambda s: None
    son = M.onbellek_yukle(sembol).index[-1].date()
    P._ens.beklenen_son_kapanis = lambda *a, **k: son
    if kip == "celiski":
        ML.oku = lambda *a, **k: {"surum": ML.SURUM, "veri_gunu": str(son), "kararlar": [
            {"sembol": sembol, "gun": str(son), "hisse": "ZAYIF", "giris": "ŞARTLAR TAMAM", "iptal": 1.0, "alim": []}]}
        import analiz_ekran as A_
        A_.celiski_kaydet = lambda *a, **k: None
    else:
        ML.oku = lambda *a, **k: None
    st.session_state.setdefault("sembol_girdi", sembol.replace(".IS", ""))
    st.session_state.setdefault("gorunum", gorunum)
    P.main()


@pytest.fixture
def ekran(sabit_ortam):
    import analiz_ekran as A_
    import motor_liste as ML
    import yatirim_paneli as P
    ad = ("yukle_varlik", "benchmark_yukle", "haberleri_yukle", "google_haber", "saatlik_yukle", "canli_gun")
    eski = {k: getattr(P, k) for k in ad}
    b, o, c = P._ens.beklenen_son_kapanis, ML.oku, A_.celiski_kaydet

    def ac(sembol="TUPRS.IS", gorunum="Özet", kip=""):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        st.cache_data.clear()
        at = AppTest.from_function(_ekran, args=(sembol, gorunum, kip), default_timeout=600)
        at.run()
        assert not at.exception, at.exception
        return at, " ".join(str(x.value) for t in ("markdown", "caption", "info", "warning", "error") for x in at.get(t)) \
            + " ".join(str(x.label) for x in at.get("expander"))
    yield ac
    for k, v in eski.items():
        setattr(P, k, v)
    P._ens.beklenen_son_kapanis, ML.oku, A_.celiski_kaydet = b, o, c


def test_tek_motor_ve_tek_karar_gorunur(ekran):
    """23.12.2026 kullanıcı isteği: önceki motor ekrandan kalktı. Eski kayıtlı görünüm "Analiz" ise Özet açılır, sekmelerde Analiz yoktur."""
    for g in ("Özet", "Analiz", "Olasılık", "TRADER"):                             # kaldırılan sekmede kalmış oturum Özet'i açar
        at, m = ekran(gorunum=g)
        assert "Ne olursa ne yaparım?" in m and "Kısa plan" in m and "Flaş haberler" in m
        assert "ALIM YERİ" not in m and "Trader koçu" not in m and "Eski Özet" not in m
        assert len([x for x in at.number_input if x.label.startswith("Borsaya ayırdığın")]) == 1
        sek = next(l for l in ([o.content for o in q.proto.options] for q in at.get("button_group")) if "Temel" in l)
        assert sek == ["Özet + Teknik", "Temel", "Araçlar"]                        # 24.12.2026 kullanıcı onayı: Olasılık ve TRADER kaldırıldı


def test_bayat_veride_karar_uretilmez(veri):
    """Eski ekranın koruması yeni motorda da var: 8+ günlük eski veride karar yok, 5 günde uyarı var."""
    from kurum import kutu, motor
    ev, e = veri
    d = ev["TUPRS.IS"]
    simdi = d.index[-1].to_pydatetime().replace(tzinfo=None, hour=20)
    a = motor.analiz(d.iloc[:-15], e, None, {"guc": 90.}, "TUPRS.IS", simdi=simdi)
    assert a["karar"]["etiket"] == "VERİ YETERSİZ" and "güncel değil" in a["karar"]["neden"] and kutu.satirlar(a) == []


def test_eski_fiyat_ekranda_ve_pdfte_reddedilir(ekran, sabit_ortam):
    """Aynı sabit veri, saat 14 gün ileri: ekran da PDF de karar ve plan yazmaz, nedenini söyler. 10 gün sınırdır: karar çıkar ama uyarı yazar."""
    import yatirim_paneli as P
    neden = "Son veri 11.12.2026 tarihli: güncel değil."
    sabit_ortam(SABIT_AN + timedelta(days=14))
    assert P.kurum_teknik("TUPRS.IS", "hisse", ciz=False) == dict(kisa=[f"Analiz yapılamadı: {neden}"], ayrinti=[])
    _, m = ekran()
    assert "Analiz yapılamadı" in m and neden in m and "Kısa plan" not in m and "Ne olursa ne yaparım?" not in m
    sabit_ortam(SABIT_AN + timedelta(days=10))
    a = P.kurum_nesne("TUPRS.IS", "hisse")
    assert a["gecerli"] and neden in a["veri"]["notlar"]
    sabit_ortam(SABIT_AN + timedelta(days=11))
    assert P.kurum_nesne("TUPRS.IS", "hisse")["karar"]["etiket"] == "VERİ YETERSİZ"


def test_pdf_yeni_motoru_yazar(sabit_ortam):
    import yatirim_paneli as P
    t = P.kurum_teknik("TUPRS.IS", "hisse", ciz=False)
    assert t["kisa"][0].startswith("Karar: ") and any(m.startswith("Destek: ") for m in t["kisa"]) and "Yatırım tavsiyesi değildir" in t["kisa"][-1]
    assert len(t["ayrinti"]) > 10 and not any("**" in m for m in t["kisa"])
    k = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    g = k[k.index("    def kapak():"):k.index('    bolum("Kapak", kapak)')]
    assert g.index("if yeni_:") < g.index("return") < g.index("Analiz motoru kararı")


# ---------------------------------------------------------------- veri hataları, bağlam, evren, adlar
def test_veri_hatasi_nedeni_saklanir(monkeypatch):
    import veri as V

    class Bozuk:
        def __init__(self, s):
            pass

        def history(self, **k):
            raise ConnectionError("bağlantı yok")
    monkeypatch.setattr(V.yf, "Ticker", Bozuk)
    V.benchmark_yukle.clear()
    assert V.benchmark_yukle("DENEME.IS") is None
    assert "bağlantı" in V.hata_nedeni("DENEME.IS")
    V.benchmark_yukle.clear()


def test_baglam_bilanco_donemini_aciklanma_tarihi_saymaz(veri):
    ev, _ = veri
    x = ev["TUPRS.IS"]
    ts = lambda g: int(datetime(g.year, g.month, g.day, tzinfo=timezone.utc).timestamp())
    b = AM.baglam("TUPRS.IS", x, {"mostRecentQuarter": ts(date(2026, 9, 30))})
    assert b["bilanco_tepki"] is None and "bilinmiyor" in b["metin"]
    b = AM.baglam("TUPRS.IS", x, {"earningsTimestamp": ts(date(2026, 11, 5)), "mostRecentQuarter": ts(date(2026, 9, 30))})
    i = x.index.searchsorted(pd.Timestamp("2026-11-05"))
    assert b["bilanco_tepki"][5] == pytest.approx(float(x["Close"].iloc[i + 5] / x["Close"].iloc[i - 1] - 1))


def test_site_onbelleksiz_evren_toplu_iner(monkeypatch, veri):
    """Sitede önbellek yok: BIST 50 toplu indirilir; indirme de olmazsa 'VERİ YOK' (sahte 100 GÜÇLÜ yok)."""
    import yatirim_paneli as P
    ev, e = veri
    monkeypatch.setattr(AM, "evren_yukle", lambda *a, **k: {})
    cagri = []
    monkeypatch.setattr(P._tara, "veri_getir", lambda s, *a, **k: (cagri.append(len(s)), ({**ev, "XU100.IS": e}, {}))[1])
    P._evren_onbellek.clear()
    try:
        assert set(P._analiz_evren()) == set(ev) and cagri == [51]
        P._analiz_evren()
        assert cagri == [51]                                     # ikinci kez indirmez
        monkeypatch.setattr(P._tara, "veri_getir", lambda *a, **k: ({}, {}))
        P._evren_onbellek.clear()
        bos = P._analiz_evren()
        a = AM.analiz_et("TUPRS.IS", ev["TUPRS.IS"], e, bos, benzer=False)
        assert a.karar["hisse"] == "VERİ YOK" and a.karar["giris"] != "ŞARTLAR TAMAM"
    finally:
        P._evren_onbellek.clear()
        AM.evren_ayarla(None)


def test_eski_ozellikler_hesaplanamadi_yazmaz(veri):
    import eski_ozellikler as EO
    import yatirim_paneli as P
    from gostergeler import gostergeler
    for s in ("TUPRS.IS", "BIMAS.IS", "THYAO.IS"):
        d = gostergeler(veri[0][s])
        for bas, m in EO.bolumler(d, P.teknik_analiz(d), s, "TRY"):
            assert "Hesaplanamadı" not in m, (s, bas, m)


def test_guven_yuzdesi_kazanma_olasiligi_gibi_yazilmaz():
    """F5: 'Güven %63' kazanma olasılığı gibi okunuyordu; adı 'teknik uyum puanı'."""
    k = (KOK / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    assert "(güven %" not in k and "Güven <b" not in k and '"Güven"' not in k and "teknik uyum puanı" in k.lower()


# ---------------------------------------------------------------- grafik
def test_bos_etiketleri_ust_uste_binmez():
    import yatirim_paneli as P
    yer = []
    assert P.olay_etiketi(100, "belowBar", yer) == ("belowBar", True)
    assert P.olay_etiketi(105, "belowBar", yer) == ("aboveBar", True)       # yakın: öbür tarafa geçer
    assert P.olay_etiketi(107, "belowBar", yer) == ("belowBar", False)      # iki taraf da dolu: yalnız ok
    assert P.olay_etiketi(130, "belowBar", yer) == ("belowBar", True)


def test_grafikte_iptal_cizgisi_gizlenmez(veri, monkeypatch):
    """THYAO'da iptal çizgisi desteğe 0,25 ATR'den yakın diye atılıyordu; kartta yazan her fiyat grafikte de durur."""
    import yatirim_paneli as P
    from gostergeler import gostergeler
    ev, e = veri
    sayfa = []
    monkeypatch.setattr(P.st, "iframe", lambda s, **k: sayfa.append(s))
    a = AM.analiz_et("THYAO.IS", ev["THYAO.IS"], e, ev, benzer=False)
    cz, yo = AE.grafik_cizgileri(a)
    P.tv_grafik(gostergeler(ev["THYAO.IS"]), {"atr": a.atr}, None, "THYAO.IS", "TRY", sade=True, ek_cizgi=cz, yapi_olaylari=yo,
                donusler=AE.donus_noktalari(a), donus_yazisi=AE.donus_yazisi(a))
    import re
    cizilen = {round(z["p"], 2) for z in json.loads(re.search(r"const D = (.*);", sayfa[0]).group(1))["cizgi"]}
    assert {round(p, 2) for p, _, _ in cz} <= cizilen


def test_geri_test_kirilimdan_sonra_alttan_yaklasmadir():
    """30.09.2026'da 31 hissenin 24'ünde seviye o gün kırılıp fiyat düşerken 'alttan dayandı' yazıyordu."""
    from olcum.evren import BIST
    ev, e = AM.evren_yukle(canli=False), AM.onbellek_yukle("XU100.IS", canli=False)
    for s in BIST:
        for t in ("2026-03-31", "2026-06-30", "2026-09-30", "2026-11-27"):
            a = AM.analiz_et(s, ev[s], e, ev, tarih=t, benzer=False)
            for u in [z for z in a.uyarilar if z["tur"] == "asagi_geritest"]:
                d = ev[s].loc[:a.tarih]
                gun = pd.to_datetime(u["metin"].split(": ")[1][:10], dayfirst=True)
                sonra = [i for i in range(len(d) - 3, len(d)) if d.index[i] > gun]
                # kırılımdan SONRA bir gün: önceki kapanışın üstüne çıkıp seviyeye yarım ATR'den yakın gelmiş
                assert any(d["High"].iloc[i] > d["Close"].iloc[i - 1] and d["Close"].iloc[i - 1] < u["seviye"]
                           and d["High"].iloc[i] >= u["seviye"] - 0.5 * a.atr - 1e-6 for i in sonra), (s, t, u["metin"])


def test_durumun_adi_onaylanan_kapiyla_ayni():
    """DOAS 05.08.2026: alım kırılım kapısından onaylanmıştı ama durumun adı 'geri çekilme' yazıyordu."""
    ev, e = AM.evren_yukle(canli=False), AM.onbellek_yukle("XU100.IS", canli=False)
    a = AM.analiz_et("DOAS.IS", ev["DOAS.IS"], e, ev, tarih="2026-08-05", benzer=False)
    ak = a.seviyeler["kapilar"]["aktif"]
    assert ak["onay"] and ak["ad"] == a.kurulum["tur"] == "kirilim" and a.kurulum["onay"]


def test_koc_yakinda_seviye_yoksa_soyler(veri):
    """Yakında güçlü seviye yokken koç bunu yazmadan genel açıklamaya geçiyordu."""
    ev, e = veri
    for s in ev:
        a = AM.analiz_et(s, ev[s], e, ev, benzer=False)
        if a is None:
            continue
        m = next(b["metin"] for b in AE.koc_bolumleri(a) if "Seviyeler" in b["baslik"])
        assert ("güçlü direnç yok" in m) == (not a.seviyeler["direncler"]), s
        assert ("güçlü destek yok" in m) == (not a.seviyeler["destekler"]), s


def test_grafikte_her_seviye_tek_cizgi(veri):
    ev, e = veri
    for s in ("TUPRS.IS", "BIMAS.IS", "THYAO.IS", "GARAN.IS", "ASELS.IS", "EREGL.IS"):
        a = AM.analiz_et(s, ev[s], e, ev, benzer=False)
        cz, _ = AE.grafik_cizgileri(a)
        sv = a.seviyeler["destekler"] + a.seviyeler["direncler"]
        assert sum(t in ("DESTEK", "DİRENÇ") for _, t, _ in cz) == len(sv)
        noktalar = {(p, g) for g, p, _, _ in AE.donus_noktalari(a)}
        for b in sv:                                                        # her seviyenin bütün dönüş günleri işaretli
            assert b["tarihler"] and all(any(g == t for _, g in noktalar) for t in b["tarihler"])
            assert all(f"{t:%d.%m}" in " ".join(AE.donus_yazisi(a)) for t in b["tarihler"])
