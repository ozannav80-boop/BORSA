"""KURUM motoru: zorunlu tutarlılık testleri (şartname bölüm 14). Yapay seriler yalnız mantığı sınar, kazanç kanıtı değildir."""
from __future__ import annotations

from datetime import datetime

import re
import numpy as np
import pandas as pd
import pytest

from kurum import grafik, motor, olasilik, veri_motoru, yapi, yorum
from olcum.kurum_tarama import denetle

SIMDI = datetime(2026, 12, 21, 20, 0)


def seri(tur: str = "yukselen", n: int = 700, tohum: int = 1, hacim: float = 5e6) -> pd.DataFrame:
    r = np.random.default_rng(tohum)
    kay = {"yukselen": .0018, "dusen": -.0015, "yatay": 0.0, "oynak": .0003, "dusuk_hacim": .0004}[tur]
    sig = {"oynak": .045}.get(tur, .015)
    g = r.normal(kay, sig, n)
    c = 100 * np.exp(np.cumsum(g - (g.mean() if tur == "yatay" else 0)))
    if tur == "yatay":
        c = 100 + 8 * np.sin(np.arange(n) / 14) + r.normal(0, 1.0, n)
    o = np.r_[c[0], c[:-1]] * (1 + r.normal(0, sig / 4, n))
    h, l = np.maximum(o, c) * (1 + abs(r.normal(0, sig / 3, n))), np.minimum(o, c) * (1 - abs(r.normal(0, sig / 3, n)))
    v = r.lognormal(0, .4, n) * (2e3 if tur == "dusuk_hacim" else hacim)
    return pd.DataFrame(dict(Open=o, High=h, Low=l, Close=c, Volume=v), index=pd.bdate_range(end="2026-12-21", periods=n))


ENDEKS = seri("yatay", tohum=99)


def coz(d, **k):
    return motor.analiz(d, ENDEKS, None, {"guc": k.pop("guc", 80.0)}, "TEST.IS", simdi=k.pop("simdi", SIMDI), **k)


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak", "dusuk_hacim"])
@pytest.mark.parametrize("tohum", range(1, 9))
def test_yapay_serilerde_celiski_yok(tur, tohum):
    """Seviye sırası, stop yönü, hedef sırası, kazanç/risk, yorumdaki fiyatlar, 16 bölüm, tekrar, yasak ifade: hepsi denetle() içinde."""
    assert denetle(coz(seri(tur, tohum=tohum))) == []


def test_yon_dogru_okunuyor():
    yuk = [coz(seri("yukselen", tohum=t))["okuma"]["ana"] for t in range(1, 9)]
    dus = [coz(seri("dusen", tohum=t))["okuma"]["ana"] for t in range(1, 9)]
    assert np.mean(yuk) > .5 and np.mean(dus) < -.5
    for t in range(1, 9):
        a = coz(seri("dusen", tohum=t))
        assert a["karar"]["karar"] != "AL" and a["karar"]["etiket"] != "AL"


def test_gelecek_gorulmuyor():
    d = seri("oynak", tohum=5)
    t = d.index[560]
    bozuk = d.copy()
    bozuk.iloc[561:] *= 3
    k = dict(simdi=t.to_pydatetime().replace(hour=20))
    a, b = coz(d.iloc[:561], **k), coz(bozuk[bozuk.index <= t], **k)
    assert yorum.kisa(a) == yorum.kisa(b) and a["tarih"] == t
    # yapı olayları sonradan değişmez: kesilmiş veride görülen olay tam veride de aynı günde durur
    kes = [(e["tarih"], e["tur"], e["yon"]) for e in yapi.oku(d.iloc[:561])["gunluk"]["olaylar"]]
    tam = [(e["tarih"], e["tur"], e["yon"]) for e in yapi.oku(d)["gunluk"]["olaylar"] if e["tarih"] <= t]
    ortak = [e for e in kes if e[0] >= max(kes[0][0], tam[0][0])] if kes and tam else []
    assert all(e in tam for e in ortak)


def test_acik_mum_kesin_sinyal_olmaz():
    d = seri("yukselen", tohum=3)
    a = coz(d, simdi=datetime(2026, 12, 21, 13, 0))
    assert a["veri"]["acik_mum"] and a["tarih"] < d.index[-1]


def test_yetersiz_ve_bozuk_veride_cekimser():
    a = coz(seri(n=90))
    assert not a["gecerli"] and a["karar"]["etiket"] == "VERİ YETERSİZ" and yorum.ayrinti(a) == [] and yorum.kisa(a)
    b = seri(tohum=2)
    b.iloc[300, b.columns.get_loc("High")] = np.nan
    b.iloc[301, b.columns.get_loc("Low")] = -5
    b.iloc[302, b.columns.get_loc("Close")] = 0
    b = pd.concat([b, b.iloc[[400]]])
    r = coz(b)
    assert not r["gecerli"] or denetle(r) == []
    assert not coz(b.iloc[:0])["gecerli"]


def test_hacim_yokken_hacim_cikarimi_yok():
    d = seri("yukselen", tohum=4)
    d["Volume"] = 0.0
    a = coz(d)
    if a["gecerli"]:
        m = yorum.kisa(a) + " ".join(q["metin"] for q in yorum.ayrinti(a) if "Hacim" in q["baslik"])
        assert a["profil"] is None and a["vwap"] is None and "hacim" not in a["kanit"]["oylar"]
        assert "yeterli değil" in m and "alış günlerinde" not in m


def test_kisa_yorum_uzunlugu_ve_degisim():
    d = seri("yukselen", tohum=6)
    a = coz(d)
    e = d.copy()
    e.iloc[-1, :4] *= .88
    b = coz(e)
    assert 38 <= yorum._kelime(yorum.kisa(a)) <= 58
    assert yorum.kisa(a) != yorum.kisa(b) and b["fiyat"] < a["fiyat"]
    assert len({yorum.kisa(coz(seri(t, tohum=q))).split("TEST")[1][:40] for t in ("yukselen", "dusen", "yatay", "oynak") for q in (1, 2, 3)}) >= 4


def test_aile_tek_oy():
    a = coz(seri("yukselen", tohum=7))
    assert set(a["kanit"]["oylar"]) <= {"yapi", "trend", "momentum", "hacim", "goreli"} and all(-1 <= v <= 1 for v in a["kanit"]["oylar"].values())


def test_sinavi_gecmeyen_kural_al_demez(monkeypatch):
    k = dict(karar="AL", kod="yukari", plan={}, neden="bütün şartlar tamam", eksik=[])
    monkeypatch.setattr(olasilik, "kural_gecti", lambda ad: False)
    assert motor._etiketle(k)["etiket"] == "GÖZLEM"
    monkeypatch.setattr(olasilik, "sonuc", lambda: {})
    assert olasilik.once_hangisi(1, 1) is None and olasilik.deginde(2, 1) is None and olasilik.degme(1, 1) is None


def test_duz_seride_formasyon_uydurulmaz():
    """Rastgele yürüyüşte tamamlanmış formasyon ender olmalı."""
    n = sum(any(q["durum"] == "tamamlandı" for q in coz(seri("oynak", tohum=t))["formasyon"]) for t in range(1, 21))
    assert n <= 8


def test_fiyat_adimi():
    for f in (3.337, 27.913, 63.07, 187.31, 1234.7):
        assert veri_motoru.adima_yuvarla(f, -1) <= f + 1e-9 <= veri_motoru.adima_yuvarla(f, 1) + 2e-9


def test_grafik_yalniz_motorun_fiyatlari():
    a = coz(seri("yukselen", tohum=8))
    v = grafik.veri(a)
    assert v["c"][-1] == round(a["fiyat"], 3) and len(v["sev"]) == len(a["seviyeler"]["direnc"]) + len(a["seviyeler"]["destek"])
    h = grafik.html(a)
    assert "__VERI__" not in h and "/*LIB*/" not in h and "<script src" not in h and "<link" not in h          # ağdan bir şey indirmez
    for k in ("Seviyeler", "BOS / CHoCH", "Bollinger", "Hacim profili", "Akıllı para", "Formasyon", "VWAP", "Kanal", "Likidite", "Kaufman 21", "RSI", "MACD", "Trend çizgisi"):
        assert f"'{k}'" in h, k                                                    # hiçbir katman düşmez


def test_ayni_veri_ayni_sonuc():
    d = seri("oynak", tohum=11)
    assert yorum.ayrinti(coz(d)) == yorum.ayrinti(coz(d))


def test_aylik_listeyle_ayrisma_aciklanir():
    from kurum import kiyas
    a = coz(seri("dusen", tohum=3))
    assert a["karar"]["etiket"] == "UZAK DUR"
    a = {**a, "sembol": "X.IS"}
    g = f"{a['tarih']:%Y-%m-%d}"
    sira = {"ilk_n": 5, "son": {"tarih": g, "liste": [{"sembol": "X.IS"}]}}
    assert kiyas.farklar(a, {}) == []
    assert "Aylık ilk 5" in kiyas.farklar(a, sira)[0]
    assert kiyas.farklar(a, {**sira, "son": {**sira["son"], "tarih": "2001-01-01"}}) == []      # eski kayıtla kıyas yok


def test_calisan_plan_tek_stop_gosterir(monkeypatch):
    """Yorumdaki stop ile karttaki stop aynı olmalı (22.12.2026'da TUPRS'ta 334,75 / 332,50 ayrışmıştı)."""
    from kurum import karar as KR, motor
    from kurum.bicim import f
    a = coz(seri("yukselen", tohum=2))
    p = dict(giris=a["fiyat"], stop=a["fiyat"] * .95, h1=a["fiyat"] * 1.1, h2=a["fiyat"] * 1.2, bolge=None)
    monkeypatch.setattr(KR, "karar", lambda *k: dict(karar="AL", kod="yukari", plan=p, neden="bütün şartlar tamam", eksik=[]))
    b = coz(seri("yukselen", tohum=2))
    c = b["senaryo"]["cekilme"]
    assert c["calisti"] == "yukari" and f"stop {f(c['stop'])}" in yorum.kisa(b)
    assert b["karar"]["etiket"] == ("AL" if b["karar"]["kanitli"] else "GÖZLEM")


def test_gunluk_fiyat_siniri():
    """%10, önceki kapanıştan, içeri yuvarlanır (Borsa İstanbul)."""
    assert veri_motoru.fiyat_sinirlari(100.0) == (90.0, 110.0)
    alt, ust = veri_motoru.fiyat_sinirlari(347.50)
    assert (alt, ust) == (312.75, 382.25) and alt >= 347.5 * .9 and ust <= 347.5 * 1.1
    d = seri("yukselen", tohum=3)
    c = float(d["Close"].iloc[-2])
    d.iloc[-1, :4] = [c, *(veri_motoru.fiyat_sinirlari(c)[1],) * 1, c, veri_motoru.fiyat_sinirlari(c)[1]]
    a = coz(d)
    assert a["islem"]["kilit"] == 1 and "tavanda kapandı" in next(q["metin"] for q in yorum.ayrinti(a) if q["baslik"] == "Risk değerlendirmesi")


def test_flama_ve_bayrak_ayrilir():
    from kurum import formasyon
    n = 60
    c = np.r_[100 + np.sin(np.arange(40)) * .3, np.linspace(101, 120, 10), np.full(10, 118.5)]
    dar = np.linspace(2.0, .4, 10)
    def kur(yari):
        h, l = c + .3, c - .3
        h[-10:], l[-10:] = c[-10:] + yari, c[-10:] - yari
        h[49], l[49] = 120.3, 119
        return pd.DataFrame(dict(Open=c, High=h, Low=l, Close=c, Volume=1e6), index=pd.bdate_range("2026-01-05", periods=n))
    kod = lambda d: {q["kod"] for q in formasyon.bul(d, 1.5)}
    assert "boga_flamasi" in kod(kur(dar)) and "boga_flamasi" not in kod(kur(np.full(10, .8)))


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak"])
def test_sorulara_cevap_motorla_ayni(tur):
    from kurum import sorular
    from kurum.bicim import f
    for t in range(1, 6):
        a = coz(seri(tur, tohum=t))
        c = dict(sorular.cevaplar(a))
        assert len(c) >= 7 and all(v and not re.search(r"\bNone\b|\bnan\b", v) for v in c.values())
        assert c["Beklemek mi, fırsat kollamak mı?"] == yorum._durus(a)
        if a["gecersizlik"]:
            assert f(a["gecersizlik"]["fiyat"]) in c["Bu görüş ne olursa değişir?"]
        for p in (a["senaryo"]["cekilme"], a["senaryo"]["kirilim"]):
            assert not p or p["h3"] is None or p["h3"] > p["h2"]


def test_kanal_ve_vwap_bandi():
    a = coz(seri("yukselen", tohum=2))
    k, v, g = a["trend"]["kanal"], a["vwap"], grafik.veri(a)
    assert k["alt"] < k["ust"] and (v["alt"] <= v["seri"]).all() and (v["ust"] >= v["seri"]).all()
    assert g["kanal"]["i0"] == len(g["c"]) - 60 and g["profil"]["val"] <= g["profil"]["poc"] <= g["profil"]["vah"]


def test_analist_okumasi_kusurlari():
    """22.12.2026'da TUPRS okunurken bulunan kusurlar geri gelmesin."""
    from kurum import sorular
    from kurum.bicim import bolge, f
    d = seri("oynak", tohum=4)
    d.iloc[-1, :4] = np.array([1.0, 1.095, .998, 1.09]) * float(d["Close"].iloc[-2])
    a = coz(d)
    assert a["okuma"]["atr"] * 1.2 <= .09 * float(d["Close"].iloc[-2]) and "Son gün %9,0 yüksel" in yorum._carpici(a)[0]        # günün haberi önce
    ana = next(q["metin"] for q in yorum.ayrinti({**a, "trend": {**a["trend"], "r2": .9, "kanal": {**a["trend"]["kanal"], "yer": 1.2}}}) if q["baslik"] == "Ana trend")
    assert "üstüne taşmış" in ana
    for tur in ("yukselen", "yatay", "oynak"):
        for t in range(1, 9):
            a = coz(seri(tur, tohum=t))
            kr = a["senaryo"]["kirilim"]
            if kr:
                m = next(q["metin"] for q in yorum.ayrinti(a) if q["baslik"].startswith("Olumlu"))
                for b in a["seviyeler"]["direnc"]:
                    assert not (b["sinif"] == 0 and kr["giris"] < b["alt"] < kr["h2"]) or bolge(b) in m
            ck, c = a["senaryo"]["cekilme"], dict(sorular.cevaplar(a))
            if ck and ck.get("calisti") and ck["ro1"] < 1.5 and a["anlik"]:
                assert f(ck["h2"]) in c["Şu anki fiyat alım için avantajlı mı?"]


def test_ara_direnc_gorulur():
    """TUPRS 22.12.2026: 5'er mumluk büyük tepe olmayan ama birkaç kez dönülen 350 çevresi haritada yoktu."""
    from kurum import teknik as T
    n = 320
    c = np.full(n, 100.0) + np.sin(np.arange(n) / 9) * .4
    for i in (250, 262, 275, 288, 301):                                          # iki yanında 2 mumluk ara tepeler: 105'ten dönüş, 3 gün sonra daha yüksek mum
        c[i - 1:i + 2] = 103.2
        c[i] = 104.6
        c[i + 4] = 104.9 if i == 250 else c[i + 4]
    d = pd.DataFrame(dict(Open=c, High=c + .4, Low=c - .6, Close=c, Volume=1e6), index=pd.bdate_range(end="2026-12-21", periods=n))
    x = T.hazirla(d)
    dr, _, _ = T.seviyeler(x, n - 1, T.ESIK[2][0])
    assert any(b["alt"] <= 105.1 and b["ust"] >= 104.9 for b in dr), dr


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak"])
def test_tek_birincil_senaryo(tur):
    for t in range(1, 9):
        a = coz(seri(tur, tohum=t))
        b, k = a["birincil"], a["ikincil"]
        assert b is None or a["okuma"]["ana"] >= 0 or b["yon"] < 0                # ana yön aşağıyken birincil hedef yukarı olamaz
        assert not (b and k) or b["yon"] == -k["yon"]
        assert b is None or b["iptal"] is None or (b["tetik"] - b["iptal"]) * b["yon"] > 0
        v = grafik.veri(a)
        assert (v["birincil"] or {}).get("tetik") == (b or {}).get("tetik") and not v["secili"]


def test_kontrol_listesi_bozugu_yakalar():
    from kurum import saglama
    a = coz(seri("yukselen", tohum=2))
    kal = lambda q, c=None: [z["ad"] for z in saglama.kontrol(q, c) if not z["tamam"]]
    assert kal(a) == [] and len(saglama.kontrol(a)) >= 12
    assert any("Ortalamalar" in z for z in kal({**a, "okuma": {**a["okuma"], "ort": {**a["okuma"]["ort"], "S200": a["fiyat"] * 1.4}}}))
    assert any("Başlıktaki" in z for z in kal(a, dict(gun=a["tarih"].date(), Close=a["fiyat"] * 1.02)))
    p = a["senaryo"]["kirilim"] or a["senaryo"]["cekilme"]
    ad = "kirilim" if a["senaryo"]["kirilim"] else "cekilme"
    assert any("Kazanç / risk" in z for z in kal({**a, "senaryo": {**a["senaryo"], ad: {**p, "ro": p["ro"] + 1}}}))
    assert any("Sıra" in z for z in kal({**a, "senaryo": {**a["senaryo"], ad: {**p, "stop": p["giris"] * 1.01}}}))


def test_anlik_cumle():
    from kurum import anlik
    a = coz(seri("yukselen", tohum=2))
    ertesi = (a["tarih"] + pd.offsets.BDay(1)).date()
    c = lambda p, g=ertesi: dict(gun=g, Close=p, saat="11:20")
    assert anlik.cumle(a, c(a["fiyat"], a["tarih"].date())) is None and anlik.cumle(a, None) is None
    b = a["yollar"].get("kirilim")
    if b:
        m = anlik.cumle({**a, "birincil": b}, c(b["tetik"] * 1.01))
        assert "ancak günlük kapanışla" in m and "11:20" in m


@pytest.mark.parametrize("tur", ["yukselen", "dusen", "yatay", "oynak"])
def test_anlatim_ve_zincir(tur):
    """Anlatım kararla ve göstergelerle çelişmez, aynı veride aynıdır; zincir 13 adım + karardır."""
    from kurum import anlatim
    for t in range(1, 9):
        a = coz(seri(tur, tohum=t))
        m = " ".join(anlatim.anlat(a))
        assert m == " ".join(anlatim.anlat(a)) and 80 <= yorum._kelime(m) <= 200
        assert not ("Güç alıcıda" in m and a["momentum"]["rsi"] < 50) and not ("Güç satıcıda" in m and a["momentum"]["rsi"] > 50)
        assert not ("trend alıcıdan yana" in m and a["okuma"]["ana"] <= 0)
        l = anlatim.merdiven(a)
        assert len(l["ust"]) + len(l["alt"]) == 5 and all(v > a["fiyat"] for _, v in l["ust"]) and all(v <= a["fiyat"] for _, v in l["alt"])
        z = anlatim.zincir(a)
        assert [q["ad"] for q in z][:3] == ["Veri kalitesi", "Piyasa rejimi", "Üst zaman dilimi"] and len(z) == 14 and a["karar"]["etiket"] in z[-1]["bulgu"]


def test_eski_seviye_yeni_dipte_bulunur():
    """EUPWR 10.12.2026: hisse bir yılın dibindeyken analistin çizdiği 27,60 görülmüyordu; daha eski dönüşlere bakılır."""
    from kurum import seviye, teknik as T
    n = 900
    c = np.r_[100 + 10 * np.sin(np.arange(400) / 12), np.linspace(100, 160, 100), 160 + 5 * np.sin(np.arange(300) / 9), np.linspace(160, 118, 100)]
    d = pd.DataFrame(dict(Open=c, High=c + 1, Low=c - 1, Close=c, Volume=1e6), index=pd.bdate_range(end="2026-12-21", periods=n))
    h = seviye.harita(T.hazirla(d))
    e = [b for b in h["destek"] if b["eski"]]
    assert e and all(b["sinif"] == 0 and b["ust"] < 118 and "bir yıldan eski" in b["neden"][0] for b in e)
    assert any(b["alt"] <= 111.5 and b["ust"] >= 109 for b in e), [(b["alt"], b["ust"]) for b in e]


def test_saatlik_ayrim():
    """Günlük yükselişte saatlik düşüş: bozan fiyatın üstündeyse düzeltme, altındaysa bozulma."""
    a = coz(seri("yukselen", tohum=2))
    k = lambda alt, yon, bozan: motor._ayrim({**a, "zaman": {**a["zaman"], "alt": alt}, "yapi": {**a["yapi"], "gunluk": {**a["yapi"]["gunluk"], "yon": yon, "bozan": bozan}}})
    assert "bir düzeltme: günlük tepe ve dipler hâlâ yükseliyor" in k(-1, 1, a["fiyat"] * .9) and "artık düzeltme değil" in k(-1, 1, a["fiyat"] * 1.1)
    assert "bir tepki: günlük tepe ve dipler hâlâ alçalıyor" in k(1, -1, a["fiyat"] * 1.1) and k(1, 1, 5) is None and k(0, 1, 5) is None


def test_veri_karsilastirmasi():
    d = seri("yukselen", tohum=3).tail(30)
    st = pd.concat([d[["High", "Low", "Close"]].set_axis(d.index + pd.Timedelta(hours=s_)) for s_ in (10, 17)]).sort_index()
    r = veri_motoru.capraz(d, st)
    assert r["gun"] == r["uyusan"] == 20
    st.iloc[-1, 2] *= 1.05
    assert veri_motoru.capraz(d, st)["uyusan"] == 19 and veri_motoru.capraz(d, None) is None


def test_seviye_sayimi_yonune_gore():
    """22.12.2026 KCHOL: direnç alttan 5 kez denenmiş, hiç dönmemişti; motor üstten gelişleri de katıp '17 kez gelmiş, 6 kez dönmüş' yazıyordu."""
    from kurum import seviye
    al, us = 100.0, 101.0
    #        alttan gel, dön       alttan gel, geç          üstten gel, dön (destek gibi)         alttan son gün gel (belli değil)
    c = [95, 100.5, 97, 95, 95, 95, 95, 100.5, 103, 104, 104, 104, 104, 100.5, 104, 105, 105, 105, 105, 95, 95, 95, 95, 95, 95, 95, 100.4]
    d = pd.DataFrame(dict(Open=c, High=[v + .2 for v in c], Low=[v - .2 for v in c], Close=c, Volume=1.0), index=pd.bdate_range("2026-01-05", periods=len(c)))
    r, s_ = seviye._dokunus(d, al, us, 2.0, 1), seviye._dokunus(d, al, us, 2.0, -1)
    assert (r["gelis"], r["tepki"], r["gecti"], r["bekleyen"]) == (3, 1, 1, 1)
    assert (s_["gelis"], s_["tepki"], s_["gecti"]) == (1, 1, 0) and r["ters_gelis"] == 1 and r["rol_degisti"]
    assert r["son"] == d.index[-1]                                               # son günkü geliş de sayılır


def test_kopmadan_geri_yoklama_da_denemedir():
    """YKBNK 27.11–04.12.2026: üstten düşüp 32,96–33,44'ün altında kapandı, bölgeden hiç kopmadan alttan yokladı ve döndü; bu dönüş sayılmıyordu."""
    from kurum import seviye
    h = [34.68, 33.04, 33.30, 33.30, 33.16, 33.38, 32.80, 31.74]
    l = [33.50, 31.26, 32.50, 32.46, 32.32, 32.50, 31.64, 30.90]
    c = [33.52, 32.92, 32.74, 32.78, 32.94, 32.72, 31.64, 30.90]
    d = pd.DataFrame(dict(Open=c, High=h, Low=l, Close=c, Volume=1.0), index=pd.bdate_range("2026-11-26", periods=8))
    r, s_ = seviye._dokunus(d, 32.96, 33.44, .956, 1), seviye._dokunus(d, 32.96, 33.44, .956, -1)
    assert (r["gelis"], r["tepki"], r["gecti"]) == (1, 1, 0) and (s_["gelis"], s_["tepki"], s_["gecti"]) == (1, 0, 1)
    d.loc[d.index[2:6], "Close"] = 33.1                                          # bölgenin içinde oyalanmak yeni deneme değildir
    d.loc[d.index[1], "Close"] = 33.1
    assert seviye._dokunus(d, 32.96, 33.44, .956, 1)["gelis"] == 0


def test_buyuk_resim_ana_yonle_tersse_nedeni_yazar():
    """ASELS 23.12.2026: karar 'ana yön aşağı', zaman uyumu 'büyük resim ile günlük aynı yönde (yukarı)' diyordu; ikisi farklı ortalamalara bakar."""
    say = {True: 0, False: 0}
    for tur in ("yukselen", "dusen", "oynak", "yatay"):
        for t in range(1, 9):
            a = coz(seri(tur, tohum=t))
            m = next(b["metin"] for b in yorum.ayrinti(a) if b["baslik"].startswith("Zaman dilimleri"))
            ters = a["zaman"]["ust"] * a["okuma"]["ana"] < 0
            assert ("Yeni alımda ana yön esastır" in m) == ters and not a.get("cumle_hatasi"), (tur, t)
            say[ters] += 1
    assert say[False]
    for z in (1, -1):                                                            # ters durumu zorla: cümle iki yönde de doğru kurulur, denetçi yanlışını atar
        from kurum import cumle
        m = f"Buradaki büyük resim aylık ve haftalık ortalamalardan okunur ve {'yukarı' if z > 0 else 'aşağı'}; karardaki ana yön 50 ve 200 günlük ortalamadan gelir ve {'aşağı' if z > 0 else 'yukarı'}."
        a = coz(seri("yukselen" if z < 0 else "dusen", tohum=2))
        assert cumle.hatalar(m, a)


def test_elli_gun_sayisi_ekrandaki_ortalamayla():
    """'N gündür 50 günlük ortalamanın altında' sözü, grafikte görünen basit ortalamayla sayılır (238 cümlenin 97'si yanlıştı)."""
    for t in range(1, 7):
        a = coz(seri("dusen" if t % 2 else "oynak", tohum=t))
        c = a["x"]["Close"]
        u = c > c.rolling(50).mean()
        assert a["trend"]["yas"] == int((u[::-1] == u.iloc[-1]).cumprod().sum()) and a["trend"]["yas_yon"] == (1 if u.iloc[-1] else -1)


def test_ayni_yerdeki_tepe_yukseliyor_denmez():
    dz = lambda t, b: [dict(sinif=t, yon=1), dict(sinif=b, yon=-1)]
    assert "tepeler hep aynı yerde" in yapi.cumle(dz("EŞİT", "HL")) and yapi.cumle(dz("HH", "HL")) == "Günlük tepe ve dipler yükseliyor." and yapi.cumle([]) == ""


def test_bos_karara_ve_uyuma_girmez():
    """BOS / CHoCH tek başına kanıtlanmadı (RAPOR_6): çizilir ve anlatılır, puan vermez."""
    a = coz(seri("yukselen", tohum=2))
    y0 = a["yapi"]
    for e in ({**(y0["gunluk"]["son"] or {}), "yon": -1, "gecerli": True, "basarisiz": False, "gun_once": 1}, None):
        assert motor._yapi_oyu({**y0, "gunluk": {**y0["gunluk"], "son": e}}) == motor._yapi_oyu(y0)
    assert "'BOS / CHoCH'" in grafik.html(a)


def test_birincil_yol_uzakta_kalmaz():
    """Kullanıcı isteği: '%10 altı, %17 altı' gibi uzak yer bugünün senaryosu olmasın. Yakında bir seviye varken birincil koşul en çok 2,5 günlük olağan hareket uzaktadır."""
    n = 0
    for tur in ("yukselen", "oynak", "yatay"):
        for t in range(1, 25):
            a = coz(seri(tur, tohum=t))
            b, f, at = a["birincil"], a["fiyat"], a["okuma"]["atr"]
            if not b or a["okuma"]["ana"] < 0:
                continue
            yakin = [z for z in a["seviyeler"]["direnc"] if z["ust"] - f <= 2.5 * at] + [z for z in a["seviyeler"]["destek"] if f - z["ust"] <= 2.5 * at]
            assert not yakin or abs(b["tetik"] - f) <= 2.5 * at + 1e-6, (tur, t, f, b["tetik"])
            n += b["ara"]
            assert not b["ara"] or (b["ro"] is None and not b["uygun"] and denetle(a) == [])
    assert n >= 1


def test_islenmemis_bolunme_duzeltilir():
    """CVKMD 03.08.2026: Yahoo bedelsizi işlememiş (tek günde %-62); 200 günlük ortalama ve seviyeler yanlış çıkıyordu."""
    d = seri("yatay", tohum=3)
    b = d.copy()
    b.iloc[:-90, :4] *= 2.6                                                      # 90 gün önce 1'e 2,6 bölünme, kaynak düzeltmemiş
    b.iloc[:-90, 4] /= 2.6
    a, k = coz(b), coz(d)
    assert any("bedelsiz" in n for n in a["veri"]["notlar"]) and not any("bedelsiz" in n for n in k["veri"]["notlar"])
    assert a["okuma"]["ort"]["S200"] == pytest.approx(k["okuma"]["ort"]["S200"], rel=.03) and a["okuma"]["ana"] == k["okuma"]["ana"]
    c = d.copy()
    c.iloc[-60, :4] *= .5                                                        # tek günlük hatalı fiyat: ertesi gün geri dönüyor, ölçek değiştirilmez
    assert not any("bedelsiz" in n for n in coz(c)["veri"]["notlar"])


def test_formasyon_kurallari_gercek_veride():
    """Gözle bulunan üç yanlış: eğimli kanala 'yatay' denmesi, öncesinde trend olmayan omuz baş omuz, hedefi görülmüş formasyonun haber gibi yazılması."""
    import numpy as np

    import analiz_motoru as AM
    from kurum import formasyon
    ev = {s: d for s in AM.bist50() if (d := AM.onbellek_yukle(s)) is not None}
    if len(ev) < 20:
        pytest.skip("önbellek yok")
    say = dict(yatay=0, obo=0, hedef=0)
    for s, x in ev.items():
        for j in range(len(x) - 1, 400, -60):
            g = x.iloc[:j + 1]
            at = float((g["High"] - g["Low"]).tail(14).mean())
            for q in formasyon.bul(g, at):
                n = q["noktalar"]
                if q["kod"] == "yatay_kanal":
                    say["yatay"] += 1
                    k0 = n[0][1] - n[2][1]
                    boy = g.index.get_loc(q["bit"]) - g.index.get_loc(q["bas"])
                    t = g.index.get_loc(n[1][0]) - g.index.get_loc(n[0][0])
                    assert abs(n[1][1] - n[0][1]) * boy / t <= .26 * k0 and abs(n[3][1] - n[2][1]) * boy / t <= .26 * k0, (s, j)
                if q["kod"] in ("obo", "tobo"):
                    say["obo"] += 1
                    y_, i = -q["yon"], g.index.get_loc(n[0][0])
                    assert y_ * (n[0][1] - g["Close"].iloc[max(0, i - 30)]) >= 1.99 * at, (s, j)
                if q["hedef_goruldu"]:
                    say["hedef"] += 1
                    z = g.iloc[g.index.get_loc(q["bit"]) + 1:]
                    assert (z["High"].max() >= q["hedef"]) if q["hedef"] > q["boyun"] else (z["Low"].min() <= q["hedef"]), (s, j)
    assert say["obo"] and say["hedef"] and np.isfinite(sum(say.values())), say


def test_temettu_satis_sayilmaz():
    """TCELL 09.12.2026: %6,6 düşüşün %4,9'u temettüydü; motor satış diye okuyor, endeksle kıyasta hisseyi geride gösteriyordu."""
    from kurum import anlatim
    d = seri("yatay", tohum=5)
    e = seri("yatay", tohum=9)
    p = float(d["Close"].iloc[-2])
    d.iloc[-1, :4] = [p * .95, p * .955, p * .93, p * .935]
    b = d.assign(Dividends=0.0)
    b.iloc[-1, b.columns.get_loc("Dividends")] = p * .05
    k = dict(simdi=SIMDI, puanlar={"guc": 50}, sembol="X.IS")
    a, c = motor.analiz(b, e, None, **{q: v for q, v in k.items()}), motor.analiz(d, e, None, **k)
    assert a["temettu"][0]["oran"] == pytest.approx(.05) and c["temettu"] == []
    assert a["goreli"]["fark"][60] > c["goreli"]["fark"][60] + .03
    assert a["seviyeler"]["destek"][0]["alt"] == c["seviyeler"]["destek"][0]["alt"] and a["karar"]["karar"] == c["karar"]["karar"]      # seviyeler ve karar ekrandaki fiyattan
    assert "%5,0 kadarı temettü" in anlatim.anlat(a)[0] and any(q["baslik"] == "Temettü" for q in yorum.ayrinti(a)) and "temettü" not in " ".join(anlatim.anlat(c))


def test_yuvarlanan_bolgeler_ust_uste_binmez():
    from kurum.seviye import _ayir
    b = lambda a, u: dict(alt=a, ust=u, merkez=0)
    z = lambda l: [(q["alt"], q["ust"]) for q in l]
    assert z(_ayir([b(.44, .46), b(.47, .48), b(.47, .50)], 1)) == [(.44, .46), (.47, .48), (.48, .50)]
    assert z(_ayir([b(.47, .48), b(.47, .48)], 1)) == [(.47, .48)] and z(_ayir([b(.41, .42), b(.40, .42)], -1)) == [(.41, .42), (.40, .41)]
    assert z(_ayir([b(1.0, 1.0), b(1.2, 1.3)], 1)) == [(1.0, 1.0), (1.2, 1.3)]


def test_coken_hissede_plan_uretilmez():
    """RALYH 400 liradan 4 liraya haftalarca tabanla indi; oynaklık ölçüsü eski fiyattan kaldığı için 5,66'lık hissede 165 'direnç', 1,72 stop yazıyordu."""
    d = seri("yatay", tohum=3)
    c = d["Close"].to_numpy().copy()
    for i in range(len(c) - 34, len(c)):
        c[i] = c[i - 1] * .9
    d = d.assign(Close=c, Open=c, High=c * 1.001, Low=c * .999)
    a = coz(d)
    assert not a["gecerli"] and a["karar"]["karar"] == "VERİ YETERSİZ" and "sert değişti" in a["karar"]["neden"] and "sert değişti" in yorum.kisa(a)


def test_bilinmeyen_guc_zayif_sayilmaz():
    """BIST 50 dışındaki hissede göreli güç hesaplanmaz; 'en güçlü üçte birde değil' denmez, AL da verilmez."""
    n = 0
    for t in range(1, 9):
        a = motor.analiz(seri("yukselen", tohum=t), seri("yatay", tohum=30), None, {"guc": None}, "X.IS", simdi=SIMDI)
        k = a["karar"]
        if k["karar"] == "BEKLE":
            n += 1
            assert "üçte birde değil" not in " ".join(k["eksik"]) and "göreli gücü hesaplanmadı" in k["eksik"][-1]
        assert k["karar"] != "AL"
    assert n


def test_seans_ici_gecis_cumlesi():
    from datetime import date

    from kurum import anlik
    from kurum.bicim import f
    a = coz(seri("dusen", tohum=2))
    b = a["birincil"]
    assert b["yon"] < 0
    c = dict(gun=date(2026, 12, 22), saat="11:00", Close=round(b["tetik"] * .998, 2))
    t = anlik.cumle(a, c)
    assert "gün içinde geçti" in t and "günlük kapanışla tamamlanır" in t and ("sonraki destek" in t or "destek yok" in t or b["hedef"][0] >= c["Close"])
    bos = {**a, "birincil": {**b, "hedef": []}, "seviyeler": {**a["seviyeler"], "destek": []}}
    assert "Altında kayıtlı yakın bir destek yok." in anlik.cumle(bos, c)
    yer = dict(alt=c["Close"] * .97, ust=c["Close"] * .98)                          # SISE: "altta ilk yer 30,16" deyip "sonraki destek 29,38" demesin
    iki = anlik.cumle({**bos, "birincil": {**b, "hedef": [c["Close"] * .9]}, "seviyeler": {**a["seviyeler"], "destek": [yer]}}, c)
    assert f"sonraki destek {f(yer['ust'])}" in iki
    assert f(b["tetik"]) in t and anlik.cumle(a, {**c, "gun": a["tarih"].date()}) is None


def test_destek_kaybi_bolgenin_altinda():
    """DOAS 22.12.2026: fiyat 101,30–103 desteğinin içindeyken '102,90 altında destek kaybı, altında destek yok' yazıyordu."""
    n = 0
    for tur in ("dusen", "yatay", "oynak", "yukselen"):
        for t in range(1, 13):
            a = coz(seri(tur, tohum=t))
            for q in (a["birincil"], a["ikincil"]):
                if q and q["tur"] == "asagi":
                    n += 1
                    assert not [b for b in a["seviyeler"]["destek"] if b["alt"] < q["tetik"] <= b["ust"]], (tur, t, q["tetik"])
                    assert not q["hedef"] or q["hedef"][0] < q["tetik"]
    assert n >= 20


def test_plan_metni_yoldaki_direnci_ve_stop_bolgesini_soyler():
    n = dict(yol=0, stop=0)
    for tur in ("yukselen", "yatay", "oynak", "dusen"):
        for t in range(1, 13):
            a = coz(seri(tur, tohum=t))
            sv = a["seviyeler"]
            for p in (a["senaryo"]["cekilme"], a["senaryo"]["kirilim"]):
                if not p:
                    continue
                m = yorum._plan_metni(p, a)
                if [b for b in sv["direnc"] if b["sinif"] == 0 and p["giris"] < b["alt"] < p["h1"] - 1e-6]:
                    n["yol"] += 1
                    assert "Yolda zayıf dirençler" in m
                ic = [b for b in sv["destek"] + sv["direnc"] if b["alt"] < p["stop"] <= b["ust"] < p["giris"]]
                n["stop"] += bool(ic)
                assert bool(ic) == ("bölgesinin içinde" in m)
    assert n["yol"] and n["stop"], n


def test_seans_icinde_tavan_taban_soylenir():
    """BTCIM 22.12.2026 11:31: %8,6 düşüşle tabana çok yakındı, canlı cümle söylemiyordu."""
    from datetime import date

    from kurum import anlik
    a = coz(seri("yatay", tohum=4))
    tb, tv = a["islem"]["taban"], a["islem"]["tavan"]
    k = lambda p: anlik.cumle(a, dict(gun=date(2026, 12, 22), saat="11:30", Close=p))
    assert tb < a["fiyat"] < tv and "tabanda" in k(tb) and "tavanda" in k(tv)
    assert "(taban)" in k(round(tb * 1.01, 2)) and "(tavan)" in k(round(tv * .99, 2)) and "taban" not in k(a["fiyat"]) and "tavan" not in k(a["fiyat"])


def test_hedefin_kendisi_yolda_sayilmaz():
    """CANTE 22.12.2026: ilk hedef 1,02 iken 'yolda 1,02–1,04' yazıyordu."""
    from kurum.bicim import bolge
    n = 0
    for tur in ("yukselen", "yatay", "oynak", "dusen"):
        for t in range(1, 13):
            a = coz(seri(tur, tohum=t))
            for p in (a["senaryo"]["cekilme"], a["senaryo"]["kirilim"]):
                for b in a["seviyeler"]["direnc"]:
                    if p and abs(b["alt"] - p["h1"]) < 1e-6:
                        n += 1
                        m = yorum._plan_metni(p, a)
                        assert "Yolda" not in m or bolge(b) not in m.split("Yolda")[1].split(".")[0]
    assert n


def test_grafik_kosul_cumlesi_duzgun():
    """22.12.2026: 'ertesi açılış 353,50 üstünde değilse gelirse' ve 'yükselerek kapanış gelirse' yazıyordu."""
    s = lambda tur, k: grafik.sartli(dict(tur=tur, kosul=k))
    assert s("calisan", "ertesi açılış 353,50 üstünde değilse") == "ertesi açılış 353,50 üstünde değilse"
    assert s("cekilme", "330,25 civarına inip o gün yükselerek kapanış") == "330,25 civarına inip o gün yükselerek kapanırsa"
    assert s("asagi", "340 altında günlük kapanış") == "340 altında günlük kapanış gelirse"
    turler = set()
    for tur in ("yukselen", "yatay", "oynak", "dusen"):
        for t in range(1, 9):
            a = coz(seri(tur, tohum=t))
            for plan in (None, "cekilme", "kirilim"):
                for n in (0, 1):
                    q = grafik._yol(a, plan, n)
                    if q:
                        turler.add(q["tur"])
                        assert q["sart"].endswith(("gelirse", "kapanırsa", "değilse")) and "değilse gelirse" not in q["sart"] and "yükselerek kapanış" not in q["sart"]
    assert {"asagi", "kirilim", "cekilme"} <= turler
