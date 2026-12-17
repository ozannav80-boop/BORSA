"""İşlem planı motoru v2 (islem_plani.py, PLAN.md madde 29): TUPRS vakası, kurallar ve geleceği görmeme."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import enstruman as E
import islem_plani as P
from gostergeler import gostergeler
from yardimci import sabit_ohlcv

VERI = Path(__file__).resolve().parent / "veri"


@pytest.fixture(scope="module")
def tuprs():
    from seviyeler import trend_cizgileri
    d = gostergeler(pd.read_csv(VERI / "TUPRS_IS_20261211.csv", index_col=0, parse_dates=True))
    tc = trend_cizgileri(d)
    har = P.ortak_harita(d, tc)
    kh = P.plan_hesapla(d, tc, P.KISA, sembol="TUPRS.IS", harita=har)
    uh = P.plan_hesapla(d, tc, P.UZUN, sembol="TUPRS.IS", harita=har)
    k = P.kart(kh, d, True, "TUPRS.IS", hesap=100_000)
    u = P.kart(uh, d, True, "TUPRS.IS", hesap=100_000)
    return d, k, u, kh, uh


def _yakin(x, hedef, a):
    return x is not None and abs(x - hedef) <= a


# ---------------------------------------------------------------- TUPRS 11.12.2026 (kapanış 317,50, gün −%4,44)
def test_tuprs_veri(tuprs):
    d = tuprs[0]
    s = d.iloc[-1]
    assert (s["Open"], s["High"], s["Low"], s["Close"]) == (324.0, 325.5, 316.0, 317.5)
    assert P.sert_gun(d) == -1                                     # −%4,44: sert satış günü


def test_tuprs_tek_seviye_listesi(tuprs):
    """v2.1: iki vade ve anlatım aynı listeyi kullanır; kırılan destek 329,25–333 rol değişimiyle direnç."""
    d, k, u, kh, uh = tuprs
    assert kh["destekler"] is uh["destekler"] and kh["direncler"] is uh["direncler"]
    assert k["ilk_direnc"] == u["ilk_direnc"] == "323,25–325,50"                 # ilk GÜÇLÜ direnç
    assert k["direnc_listesi"] == u["direnc_listesi"]
    rol = [m for m in kh["direncler"] if "rol" in m["tur"]]
    assert rol and rol[0]["guclu"] and abs(rol[0]["alt"] - 329.25) < 0.2          # kırılan destek artık direnç
    an = P.analist_anlatimi(d, k, u, kh, uh)
    assert "325,50 üstünde" in an["uzun"]["senaryolar"][0][1]                     # anlatımdaki ilk direnç de aynı


def test_tuprs_kisa_vade(tuprs):
    d, k, _, kh, _ = tuprs
    a = k["atr"]
    assert k["yon"] == "aşağı"
    assert k["kirilim"] is not None                                # destek kapanışla aşağı kırıldı → alım yok
    assert k["durum"] not in ("simdi_al", "bekleme_emri", "kirilimda_al")
    t = k["tepki"]                                                   # tepki alımı 313,25: önerilmez
    assert t and _yakin(t["bant"][0], 316, a) and (t["rr"] is None or t["rr"] < P.RR_MIN)
    # açığa satış: önce kırılan desteğin geri testi (329,25 altı), R/Ö ≥ 2 verdiği için o seçildi
    assert k["durum"] == "aciga_satis" and k["ad"] == "AÇIĞA SATIŞ FIRSATI"
    p = k["plan"]
    assert p["geri_test"] and p["bant"] == (325.5, 329.25)
    assert p["stop"] == 332.75 and p["tp1"] == 302.75 and p["rr"] >= P.RR_MIN
    # tetik bandın dış ucunda (fiyat tarafı): kapanış 325,50 altında + dönüş mumu
    assert "günlük kapanış 325,50 altında" in k["metin"]["alim"] and "dönüş mumu" in k["metin"]["alim"]
    assert "geri testi" in k["metin"]["alim"]
    # kısa vade TP2 girişten en fazla 3 ATR: 3 ATR içinde ikinci güçlü destek yok → TP2 yok
    assert p["tp2"] is None and k["metin"]["hedef2"] is None
    assert k["elinde"][0] == "Azalt" and "323,25" in k["elinde"][1] and k["lot"] > 0
    assert any("Brent" in u for u in k["uyarilar"])


def test_satis_geri_test_yetmezse_alttaki_direnc():
    """Kırılan desteğin geri testi R/Ö ≥ 2 vermezse bir alttaki güçlü direnç denenir."""
    x = gostergeler(sabit_ohlcv())
    d = x.iloc[:300]
    a, c = P._atr(d), float(d["Close"].iloc[-1])
    z = lambda lo, hi, tur: {"alt": lo, "ust": hi, "tur": set(tur), "guclu": True, "temas": 3, "dipler": [],
                             "tepeler": [], "hdipler": [], "kaynak": ["x"]}
    ust_rol = z(c + 1.5 * a, c + 1.6 * a, ["rol"])                  # geri test: hedef 2,9 ATR uzakta → plan yok
    alt_dir = z(c + 0.5 * a, c + 0.6 * a, ["pivot", "SMA20"])        # bir alttaki güçlü direnç: hedef ~1,9 ATR
    hedef = z(c - 1.9 * a, c - 1.8 * a, ["pivot", "SMA50"])
    s = P.satis_adayi(d, [alt_dir, ust_rol], [hedef], c, a, P.KISA)
    assert s is not None and not s["geri_test"] and s["bolge"] is alt_dir and s["rr"] >= P.RR_MIN


def test_tuprs_uzun_vade(tuprs):
    """v2.1: tek listede kırılan destek (329,25–333) uzun vadede de direnç; 301,50–305 alımının hedef yolunu kesiyor,
    R/Ö 2'nin altına düşüyor → UZAK DUR (v2'de ŞU OLURSA AL, TP1 345,25, R/Ö 2,2 idi)."""
    d, _, u, _, uh = tuprs
    assert u["yon"] == "yukarı ama bozuluyor"
    assert d["SMA20"].iloc[-1] < d["SMA50"].iloc[-1] < d["SMA100"].iloc[-1] and d["Close"].iloc[-1] > d["SMA200"].iloc[-1]
    assert u["durum"] == "uzak_dur" and "329,25–333,00 (kırılan destek)" in u["neden"]
    assert all(x["rr"] is None or x["rr"] < P.RR_MIN for x in uh["adaylar"])
    assert u["tekrar_bak"] == 325.5
    # öncelikli yukarı senaryonun alım karşılığı: KIRILIMDA AL alt seçeneği
    ks = u["kirilim_secenek"]
    assert ks["giris"] == 325.5 and ks["stop"] < ks["giris"] and ks["tp1"] == 345.25
    assert ks["rr"] < P.RR_MIN and not ks["yeterli"]
    assert "kırılım alımı için R/Ö yetersiz" in P.kirilim_secenek_metni(ks)


def test_tuprs_weinstein(tuprs):
    """Fiyat (317,50) yükselen 150 günlük ortalamanın (≈319,85, 20 günde +%3) hemen altında: evre 2 (geri çekilme),
    evre 1 (taban) DEĞİL. Eski kod eğime bakmadan 'fiyat altında → 1' diyordu."""
    d = tuprs[0]
    assert P.weinstein(d) == 2 and P.haftalik_yapi(d) == "yükselen tepe-dip"


def test_weinstein_evreleri():
    i = pd.bdate_range("2020-01-01", periods=400)
    yap = lambda c: pd.DataFrame({"Close": c}, index=i)
    yuk = np.linspace(100, 200, 400)
    assert P.weinstein(yap(yuk)) == 2
    assert P.weinstein(yap(yuk[::-1].copy())) == 4
    c = yuk.copy(); c[-1] = c[-1] * 0.9                              # yükselen ortalamanın altına sarkma → yine 2
    assert P.weinstein(yap(c)) == 2
    tepe = np.concatenate([np.linspace(100, 200, 200), np.full(200, 200.0)])   # yükselişten sonra yatay → 3
    assert P.weinstein(yap(tepe)) == 3
    taban = np.concatenate([np.linspace(200, 100, 200), np.full(200, 100.0)])  # düşüşten sonra yatay → 1
    assert P.weinstein(yap(taban)) == 1
    taban[-1] = 108.0                                                 # taban fiyatı ortalamanın üstünde de olsa → 1
    assert P.weinstein(yap(taban)) == 1


def test_elinde_tek_yerde_amaca_gore(tuprs):
    d, k, u, kh, uh = tuprs
    e = P.elinde_ortak(k, u)
    assert [a for a, _ in e[:2]] == ["1–5 günlük işlem için aldıysan", "Uzun vadeli tutuyorsan"]
    an = P.analist_anlatimi(d, k, u, kh, uh)
    assert an["elinde"] == e                                       # elinde varsa yalnız kendi kutusunda (anlatımda tekrar yok)
    assert "aldıysan" not in " ".join(an["cumleler"])
    # zarar kes ile elindekinin çıkışı farklıysa nedeni tek cümle (v2 TUPRS: 287 / 297,75)
    sahte = dict(u, durum="bekleme_emri", plan={"bant": (301.5, 305.0), "stop": 287.0}, elinde_seviye=297.75)
    n = P.elinde_ortak(k, sahte)
    assert n[-1][0] == "Neden iki ayrı seviye" and "287,00" in n[-1][1] and "297,75" in n[-1][1]
    assert n[-1][1].count(".") <= 2
    assert len(P.elinde_ortak(k, dict(sahte, elinde_seviye=287.0))) == 2   # aynıysa açıklama yok


def test_kanitli_uyari_aciga_satis_ustunde(tuprs):
    d, k, u, kh, uh = tuprs
    sira = {"sira": 4, "ilk_n": 5, "liste_n": 31}
    m = P.kanitli_uyari(k, sira)
    assert m.startswith("Hisse aylık güç listesinde ilk 5'te") and "açığa satış bu kurala ters ve ölçülmedi" in m
    assert P.kanitli_uyari(k, dict(sira, sira=9)) is None and P.kanitli_uyari(u, sira) is None
    assert P.kanitli_uyari(k, None) is None
    assert P.analist_anlatimi(d, k, u, kh, uh, sira=sira)["kisa"]["uyari"] == m


def test_tuprs_anlatim(tuprs):
    """PLAN.md 43: ne oldu > şu an neredeyiz > (her vade) yukarı > aşağı > ben neyi beklerim > fikir nerede iptal."""
    d, k, u, kh, uh = tuprs
    an = P.analist_anlatimi(d, k, u, kh, uh, baglam="Bağlam: deneme.")
    assert len(an["cumleler"]) <= 10
    assert "Son gün %4,4 düşüşle fiyat şu an 317,50" in an["giris"]                  # kartla aynı fiyat ve değişim
    assert "kilit direnç" in an["giris"] and "harita seviyesi" in an["giris"]
    for v in ("kisa", "uzun"):
        assert [b for b, _ in an[v]["senaryolar"]] == ["Yukarı senaryo", "Aşağı senaryo", "Ben neyi beklerim",
                                                         "Fikir nerede iptal"]
        S = dict(an[v]["senaryolar"])
        assert "ilk hedef" in S["Yukarı senaryo"] and "sonraki hedef" in S["Yukarı senaryo"]
        assert "ilk hedef" in S["Aşağı senaryo"] and "sonraki hedef" in S["Aşağı senaryo"]
    assert "tahmin değil" in an["not"] and "Yatırım tavsiyesi değildir" in an["not"]
    assert P.anlatim_celiskileri(an, k, u, kh, uh) == []


def _sorunlu(an, v, b, yeni):
    x = {**an, v: {**an[v], "senaryolar": [(bb, yeni if bb == b else t) for bb, t in an[v]["senaryolar"]]}}
    x["cumleler"] = P.cumleler(x)
    return x


def test_anlatim_kartla_celisirse_hata(tuprs):
    """Çelişki denetimi gerçekten yakalıyor: kartta olmayan sayı, al önerisi, yanlış iptal, 10'dan fazla cümle."""
    d, k, u, kh, uh = tuprs
    s = P.spot_gorunumu(k, E.profil("TUPRS.IS"))
    an = P.analist_anlatimi(d, s, u, kh, uh)
    assert P.anlatim_celiskileri(an, s, u, kh, uh) == []
    assert P.anlatim_celiskileri(_sorunlu(an, "kisa", "Fikir nerede iptal", "Fikir 999,99 üstünde iptal olur."), s, u, kh, uh)
    assert any("Al /" in x for x in P.anlatim_celiskileri(_sorunlu(an, "kisa", "Ben neyi beklerim",
                                                                     "Ben burada al derim."), s, u, kh, uh))
    uzun_metin = _sorunlu(an, "uzun", "Ben neyi beklerim", "Bir. İki. Üç. Dört. Beş.")
    assert any("cümle" in x for x in P.anlatim_celiskileri(uzun_metin, s, u, kh, uh))
    plan = dict(u, durum="bekleme_emri", plan={"bant": (301.5, 305.0), "giris": 305.0, "stop": 287.0, "tp1": 333.0,
                                               "tp2": None, "rr": 2.1}, tekrar_bak=None)
    an2 = P.analist_anlatimi(d, s, plan, kh, uh)
    assert P.anlatim_celiskileri(an2, s, plan, kh, uh) == []
    assert "287,00 altında haftalık kapanış" in dict(an2["uzun"]["senaryolar"])["Fikir nerede iptal"]
    assert "333,00" in dict(an2["uzun"]["senaryolar"])["Yukarı senaryo"]
    bozuk = _sorunlu(an2, "uzun", "Fikir nerede iptal", "Fikir 301,50 altında iptal olur.")
    assert any("zarar kes" in x for x in P.anlatim_celiskileri(bozuk, s, plan, kh, uh))


def test_anlatim_durumlari_degisir(tuprs):
    """Cümleler duruma göre değişir: direnç reddi, kırılım, düşüş, sıkışma, geri çekilme (yeni hesap yok)."""
    d, k, u, kh, uh = tuprs
    kr = k["kirilim"]
    tip = {"direnc_reddi": dict(k, kirilim_tur="direnc_donusu"), "kirilim": dict(k, kirilim_tur="destek"),
           "dusus": dict(k, kirilim=None, yon="aşağı"),
           "geri_cekilme": dict(k, kirilim=None, yon="yukarı", durum="bekleme_emri",
                                plan={"bant": (301.5, 305.0), "giris": 305.0, "stop": 297.0, "tp1": 323.25, "tp2": None})}
    giris = {}
    for ad, kk in tip.items():
        assert P.durum_tipi(kk) == ad
        giris[ad] = P._ne_oldu(kk, ad, P.anlatim_seviyeleri(kk, kh["destekler"], kh["direncler"]))
    assert "dirençten dönüş" in giris["direnc_reddi"] and "desteğinin altında kapandı" in giris["kirilim"]
    assert "düşüş" in giris["dusus"] and "geri çekildi" in giris["geri_cekilme"]
    assert len(set(giris.values())) == 4 and kr is not None
    sik = P._ne_oldu(dict(k, kirilim=None), "sikisma", P.anlatim_seviyeleri(k, kh["destekler"], kh["direncler"]))
    assert "sıkıştı" in sik and "yönünü önceden söylemez" in sik
    bek = dict(P.senaryolar(dict(k, kirilim=None, yon="yatay"), kh["destekler"], kh["direncler"], tip="sikisma"))
    assert "yönü tahmin etmem" in bek["Ben neyi beklerim"]


def test_tepki_bolgesi_adi_yalniz_testi_gecene():
    m = {"tur": {"pivot", "yuvarlak"}, "guclu": True}
    assert P.destek_adi(m, set()) == "harita seviyesi"
    assert P.destek_adi(m, {"yuvarlak"}) == "tepki bölgesi" and P.destek_adi(m, {"poc"}) == "harita seviyesi"
    assert P.destek_adi(m, {"guclu"}) == "tepki bölgesi" and P.destek_adi(dict(m, guclu=False), {"guclu"}) == "harita seviyesi"


def test_donus_mumu():
    i = pd.bdate_range("2024-01-01", periods=25)
    x = pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.0, "Volume": 1000.0}, index=i)
    x.iloc[-1] = [100.0, 102.0, 96.0, 101.5, 1000.0]                  # yeşil + uzun alt iğne
    assert P.donus_mumu(x, -1, 1) and not P.donus_mumu(x, -1, -1)
    x.iloc[-1] = [100.0, 104.0, 99.5, 99.0 + 0.6, 1500.0]             # kırmızı + uzun üst iğne + hacim
    assert P.donus_mumu(x, -1, -1) and not P.donus_mumu(x, -1, 1)


# ---------------------------------------------------------------- genel kurallar
def test_kart_hic_bos_degil_ve_kurallar():
    x = gostergeler(sabit_ohlcv())
    for t in range(260, len(x), 20):
        d = x.iloc[:t + 1]
        for prm in (P.KISA, P.UZUN):
            s = P.plan_hesapla(d, None, prm, sembol="TUPRS.IS")
            k = P.kart(s, d, True, "TUPRS.IS", olasilik=False)
            assert k["durum"] in P.DURUM_AD and k["metin"]["ozet"] and k["fikir"] and k["elinde"][1]
            p = s["plan"]
            if p is None:
                assert k["durum"] == "uzak_dur" and k["neden"]
                continue
            a = s["atr"]
            yon = -1 if k["durum"] == "aciga_satis" else 1
            risk = (p["giris"] - p["stop"]) * yon
            assert prm["stop_min"] * a - 1e-6 <= risk <= prm["stop_max"] * a + 1e-6
            assert p["rr"] >= P.RR_MIN
            assert abs(p["rr"] - (p["tp1"] - p["giris"]) * yon / risk) < 0.01
            if k["durum"] in ("simdi_al", "bekleme_emri", "kirilimda_al"):
                assert not s["kirilim"]                              # kırılımda alım yok
            if prm["ad"] == "kisa":
                assert prm["tp_min"] * a - 1e-6 <= (p["tp1"] - p["giris"]) * yon <= prm["tp_max"] * a + 1e-6
                assert p["tp2"] is None or (p["tp2"] - p["giris"]) * yon <= prm["tp2_max"] * a + 1e-6


def test_guclu_tanimi():
    a = 1.0
    ad = [(100.0, "x", "pivot", "dip", 1), (100.1, "y", "pivot", "dip", 2), (100.2, "z", "pivot", "tepe", 3),
          (110.0, "SMA50", "SMA50", None, None), (110.1, "350", "yuvarlak", None, None),
          (120.0, "a", "pivot", "dip", 4), (120.05, "a", "pivot", "dip", 4), (130.0, "SMA20", "SMA20", None, None)]
    b = P.bolgeler(ad, a)
    g = {round(m["alt"]): m["guclu"] for m in b}
    assert g == {100: True, 110: True, 120: False, 130: False}       # 3 temas / 2 kaynak güçlü; aynı dip iki kez sayılmaz


def test_sert_gun_ve_durulma():
    i = pd.bdate_range("2024-01-01", periods=40)
    c = np.full(40, 100.0)
    x = pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c, "Volume": 1000.0}, index=i)
    x = gostergeler(x)
    x.iloc[-3, x.columns.get_loc("Close")] = 95.0                    # −%5: sert satış
    x.iloc[-3, x.columns.get_loc("Low")] = 94.0
    assert P.sert_gun(x, -3) == -1
    # sonraki iki gün yeni dip yapıyor ve aralık geniş → durulmadı
    for k, lo in ((-2, 92.0), (-1, 90.0)):
        x.iloc[k, x.columns.get_loc("Low")] = lo
        x.iloc[k, x.columns.get_loc("High")] = 101.0
        x.iloc[k, x.columns.get_loc("Close")] = 95.0
    s = P.sert_durum(x)
    assert s["yon"] == -1 and s["gun_once"] == 2 and not s["duruldu"]
    x.iloc[-1, x.columns.get_loc("Low")] = 93.0                       # yeni dip yok → durulma
    assert P.sert_durum(x)["duruldu"]


def test_kirilim():
    i = pd.bdate_range("2024-01-01", periods=10)
    d = pd.DataFrame({"Close": [105, 104, 103, 101, 99.0]}, index=i[:5])
    assert P.kirilim(d, {1: (100.0, 102.0)}) == (100.0, 102.0, 0)
    d2 = pd.DataFrame({"Close": [105, 104, 101, 99, 103.0]}, index=i[:5])      # geri alındı
    assert P.kirilim(d2, {2: (100.0, 102.0)}) is None


# ---------------------------------------------------------------- PLAN.md 42: destek mi, dirençten dönüş mü?
BOLGE = (392.25, 394.34)
ORNEK = [374.0, 378.0, 386.0, 393.25, 382.75]          # kullanıcının örneği (BIMAS 16.12.2026)


def _seri(son, bas, bit, n=145):
    """n gün bas→bit düz seyir + son kapanışlar; gösterge kolonlu OHLCV (ağ yok)."""
    c = np.r_[np.linspace(bas, bit, n), son]
    i = pd.bdate_range("2026-05-01", periods=len(c), name="Date")
    o = np.r_[c[0], c[:-1]]
    x = pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.004, "Low": np.minimum(o, c) * 0.996, "Close": c,
                      "Volume": 1_000_000.0}, index=i)
    return gostergeler(x)


def test_kirilim_alttan_girip_donmek_destek_kirilimi_degil():
    """Fiyat bölgeye alttan girip ertesi gün geri düştü: bölge destek değil, 'dirençten dönüş'. Alım yine kapalı."""
    d = pd.DataFrame({"Close": ORNEK})
    z = P.kirilim(d, {1: BOLGE})
    assert z == (BOLGE[0], BOLGE[1], 0)                            # alım kapısı aynı: bölge geri alınmadan alım yok
    assert P.kirilim_turu(d, z) == "direnc_donusu"


def test_kirilim_ustten_gelip_kirilinca_destek():
    d = pd.DataFrame({"Close": [405.0, 402.0, 400.0, 398.0, 396.0, 393.5, 390.0]})
    z = P.kirilim(d, {1: BOLGE})
    assert z == (BOLGE[0], BOLGE[1], 0) and P.kirilim_turu(d, z) == "destek"
    d1 = pd.DataFrame({"Close": [386.0, 388.0, 396.0, 393.5, 390.0]})     # üstte tek kapanış: tutunma yok
    assert P.kirilim_turu(d1, P.kirilim(d1, {1: BOLGE})) == "direnc_donusu"


def test_direncten_donus_metni_ve_alim_kapali():
    """Ekran metni 'Destek kırıldı' demez; alım (şimdi al / bekleme / kırılımda al) yine açılmaz."""
    d = _seri(ORNEK, 350.0, 372.0)
    har = P.ortak_harita(d, None, onceki_k={1: BOLGE}, onceki_u={1: BOLGE})
    assert har["kirilim"]["kisa"][:2] == BOLGE and har["kirilim_tur"]["kisa"] == "direnc_donusu"
    for prm in (P.KISA, P.UZUN):
        s = P.plan_hesapla(d, None, prm, harita=har)
        assert s["kirilim"] and s["kirilim_tur"] == "direnc_donusu"
        assert s["durum"] not in ("simdi_al", "bekleme_emri", "kirilimda_al")
        assert "Destek kırıldı" not in s["neden"] and "Dirençten dönüş" in s["neden"]
        assert s["tekrar_bak"] == BOLGE[1]
        k = P.kart(s, d, True, "")
        assert "Destek kırıldı" not in str(k["metin"]) and "kırılan destek" not in str(k["metin"])
    kh = P.plan_hesapla(d, None, P.KISA, harita=har)
    uh = P.plan_hesapla(d, None, P.UZUN, harita=har)
    k, u = P.kart(kh, d, True, ""), P.kart(uh, d, True, "")
    an = P.analist_anlatimi(d, k, u, kh, uh)
    tum = an["giris"] + " ".join(t for v in ("kisa", "uzun") for _, t in an[v]["senaryolar"])
    assert "desteği kapanışla kırıldı" not in tum and "kırılım sahte" not in tum and "dirençten dönüş" in tum.lower()
    rol = [m for m in har["direncler"] if "rol" in m["tur"]]
    assert rol and not any("kırılan destek" in a for m in rol for a in m["kaynak"])


def test_destek_kirilimi_metni_degismez():
    d = _seri([400.0, 398.0, 396.0, 393.5, 390.0], 430.0, 405.0)
    har = P.ortak_harita(d, None, onceki_k={1: BOLGE}, onceki_u={1: BOLGE})
    assert har["kirilim_tur"]["kisa"] == "destek"
    s = P.plan_hesapla(d, None, P.KISA, harita=har)
    assert s["durum"] not in ("simdi_al", "bekleme_emri", "kirilimda_al") and s["neden"].startswith("Destek kırıldı")


def test_lot_ve_rr():
    assert P.lot(100.0, 95.0, 100_000, 0.01) == 200 and P.lot(100.0, 104.0, 100_000, 0.005) == 125
    assert P._rr(100, 95, 112) == 2.4 and P._rr(100, 104, 92, -1) == 2.0


def test_gelecegi_gormuyor():
    ham = sabit_ohlcv()
    tam = gostergeler(ham)
    for t in (300, 420):
        for prm in (P.KISA, P.UZUN):
            a = P.plan_hesapla(tam.iloc[:t + 1], None, prm, harita=P.ortak_harita(tam.iloc[:t + 1], None, {}, {}))
            b = P.plan_hesapla(gostergeler(ham.iloc[:t + 1]), None, prm,
                               harita=P.ortak_harita(gostergeler(ham.iloc[:t + 1]), None, {}, {}))
            assert a["durum"] == b["durum"] and a["yon"] == b["yon"]
            assert (a["plan"] is None) == (b["plan"] is None)
            if a["plan"]:
                assert all(np.isclose(a["plan"][k], b["plan"][k]) for k in ("giris", "stop", "tp1"))


def test_grafik_cizgileri(tuprs):
    _, k, u, _, _ = tuprs
    ck = P.grafik_cizgileri(k)
    assert [e for _, e, _ in ck][:4] == ["SATIŞ BANDI", "", "İPTAL", "TP1"]          # anlatımla aynı ad (PLAN.md 43)
    cu = P.grafik_cizgileri(u)                                       # uzak dur: kilit direnç = tekrar bakılacak yer
    assert [e for _, e, _ in cu] == ["KİLİT DİRENÇ · İPTAL"]
    d, _, _, kh, uh = tuprs
    an = P.analist_anlatimi(d, k, u, kh, uh)
    cs = {e: f_ for f_, e, _ in P.grafik_cizgileri(u, an["seviye"]["uzun"])}
    assert cs["KİLİT DİRENÇ · İPTAL"] == u["tekrar_bak"] and "HARİTA SEVİYESİ" in cs   # anlatımdaki adlar grafikte
    assert "TEPKİ BÖLGESİ" not in cs                                                    # RAPOR_34: hiçbir tür geçmedi


# ---------------------------------------------------------------- ölçüm betiği (olcum/islem_plani_testi.py)
def test_olcum_planlari_gelecegi_gormuyor():
    from olcum.islem_plani_testi import gunluk_planlar
    x = gostergeler(sabit_ohlcv())
    tam, kes = gunluk_planlar(x.iloc[:300]), gunluk_planlar(x.iloc[:285])
    for v in ("kisa", "uzun"):
        pd.testing.assert_frame_equal(tam[v].iloc[:len(kes[v])], kes[v])


def test_olcum_tetik_gunleri():
    from olcum.islem_plani_testi import tetik_gunleri
    i = pd.date_range("2024-01-01", periods=30, freq="B")
    x = pd.DataFrame({"Low": 100.0, "High": 102.0, "Close": 101.0, "Volume": 1000.0}, index=i)
    x.iloc[5, x.columns.get_loc("Low")] = 95.0                       # bekleme bandına iniş
    x.iloc[25, x.columns.get_loc("Close")] = 110.0                   # hacimli kırılım
    x.iloc[25, x.columns.get_loc("Volume")] = 2000.0
    x.iloc[12, x.columns.get_loc("High")] = 106.0                    # açığa satış bandına tepki
    kart = pd.DataFrame({"durum": ["bekleme_emri", "kirilimda_al", "bekleme_emri", "aciga_satis"],
                         "giris": [96.0, 105.0, 50.0, 105.0], "b_alt": [94.0, np.nan, 40.0, 105.0],
                         "b_ust": [96.0, np.nan, 50.0, 107.0]}, index=[i[2], i[20], i[2], i[9]])
    sg = np.zeros(30, int)
    assert list(tetik_gunleri(x, kart, sg, 5)) == [5, 25, -1, 12]
    sg[5] = -1                                                        # tetik günü sert satış günü → sayılmaz
    assert list(tetik_gunleri(x, kart, sg, 5))[0] == -1


def test_olcum_tetik_v21_dis_uc_ve_donus_mumu():
    """v2.1 (canlı defter): bekleme → bandın ÜST ucu üstünde kapanış + dönüş mumu; açığa satış → bandın ALT ucu altında
    kapanış + dönüş mumu."""
    from olcum.islem_plani_testi import tetik_gunleri
    i = pd.date_range("2024-01-01", periods=40, freq="B")
    x = pd.DataFrame({"Open": 101.0, "High": 102.0, "Low": 100.0, "Close": 101.0, "Volume": 1000.0}, index=i)
    kart = pd.DataFrame({"durum": ["bekleme_emri", "aciga_satis"], "giris": [96.0, 105.0], "b_alt": [94.0, 105.0],
                         "b_ust": [96.0, 107.0]}, index=[i[22], i[22]])
    sg = np.zeros(40, int)
    # 24: banda iniyor, kapanış bant içinde (95,5) → v2'de tetik, v2.1'de değil
    x.iloc[24] = [96.5, 97.0, 94.5, 95.5, 1000.0]
    # 26: banda iniyor, yeşil + uzun alt iğne, kapanış 96,5 > bant üstü → v2.1 tetik
    x.iloc[26] = [95.5, 97.0, 94.0, 96.5, 1000.0]
    # 25: bandına tepki, kırmızı + üst iğne, kapanış 104,5 < bant altı → açığa satış v2.1 tetik
    x.iloc[25] = [104.8, 106.0, 104.0, 104.5, 1000.0]
    assert list(tetik_gunleri(x, kart, sg, 5, kural="v2")) == [24, 25]
    assert list(tetik_gunleri(x, kart, sg, 5, kural="v2.1")) == [26, 25]


def test_olcum_uzun_cikis_haftalik_kapanis():
    from olcum.islem_plani_testi import simule_uzun
    i = pd.bdate_range("2024-01-01", periods=30)                      # 01.01.2024 pazartesi
    x = pd.DataFrame({"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.0}, index=i)
    x.iloc[3, x.columns.get_loc("Close")] = 94.0                      # perşembe stop altında kapanış: çıkış yok
    x.iloc[3, x.columns.get_loc("Low")] = 93.0
    x.iloc[4, x.columns.get_loc("Close")] = 94.5                      # cuma (hafta sonu) stop altında → çıkış
    r = simule_uzun(x, [0], [95.0], [120.0], 20, maliyet=0.0)
    assert r["sonuc"].iloc[0] == "stop" and r["gun"].iloc[0] == 4 and np.isclose(r["getiri"].iloc[0], -0.055)
    x.iloc[7, x.columns.get_loc("High")] = 121.0                      # hedef önce gelirse hedef
    r = simule_uzun(x, [5], [95.0], [120.0], 20, maliyet=0.0)
    assert r["sonuc"].iloc[0] == "hedef" and np.isclose(r["getiri"].iloc[0], 0.20)


# ---------------------------------------------------------------- canlı defter (islem_defteri.py)
def test_canli_defter_yaz_ve_puanla(tmp_path):
    import islem_defteri as ID
    ham = sabit_ohlcv(n=420)
    x = gostergeler(ham)
    f = tmp_path / "d.csv"
    n = 0
    for t in range(300, 400, 3):
        n += ID.yaz(ID.kayit("TUPRS.IS", x.iloc[:t + 1]), f, bas=pd.Timestamp("2000-01-01"))
    assert n > 0 and ID.yaz(ID.kayit("TUPRS.IS", x.iloc[:301]), f, bas=pd.Timestamp("2000-01-01")) == 0   # tekrar yazılmaz
    df = pd.read_csv(f, encoding="utf-8-sig")
    assert set(df["vade"]) == {"kisa", "uzun"} and len(df) == n
    endeks = pd.Series(np.linspace(100, 110, len(ham)), index=ham.index)
    k = ID.puanla({"TUPRS.IS": ham}, {"TUPRS.IS": endeks}, f)
    assert k["kayit"] == n
    for v in ("kisa", "uzun"):
        z = k[v]
        assert z["n"] + z["bekleyen"] + z["tetiksiz"] == int((df[df.vade == v].durum.isin(ID.OLCULEN)).sum())
        assert z["gecti"] is None or z["n"] >= ID.MIN_N
    assert "İşlem planı v2 defteri" in ID.karne_cumlesi(k)
    # kayıt yalnızca o güne kadarki veriyle: kesilmiş veriyle aynı satırlar
    assert ID.kayit("X", x.iloc[:351]) == ID.kayit("X", gostergeler(ham.iloc[:351]))


def test_canli_defter_surum_eski_kayitlar_degismez(tmp_path):
    """PLAN.md 42: yeni kayıtlar sürüm kolonuyla ayrı dosyaya; sürüm kolonu olmayan eski dosya değişmez, puanlamada
    v2.1 sayılır; aynı sembol + gün + vade iki dosyada bir kez."""
    import islem_defteri as ID
    x = gostergeler(sabit_ohlcv(n=420))
    eski, yeni = tmp_path / "eski.csv", tmp_path / "yeni.csv"
    sat = ID.kayit("TUPRS.IS", x.iloc[:301])
    assert {r["surum"] for r in sat} == {P.SURUM} and P.SURUM == "v2.2"
    pd.DataFrame([{k: v for k, v in r.items() if k != "surum"} | {"kayit": "2026-12-14 19:00"} for r in sat]).to_csv(
        eski, index=False, encoding="utf-8-sig")
    once = eski.read_bytes()
    assert ID.yaz(sat, eski, bas=pd.Timestamp("2000-01-01")) == -1                  # eski biçimli dosyaya yazılmaz
    assert ID.yaz(sat, yeni, bas=pd.Timestamp("2000-01-01"), eski_dosya=eski) == 0  # aynı gün eski dosyada var
    sat2 = ID.kayit("TUPRS.IS", x.iloc[:302])
    assert ID.yaz(sat2, yeni, bas=pd.Timestamp("2000-01-01"), eski_dosya=eski) == 2
    assert eski.read_bytes() == once                                                  # eski kayıtlar aynen
    k = ID.puanla({"TUPRS.IS": sabit_ohlcv(n=420)}, {}, yeni, eski_dosya=eski)
    assert k["kayit"] == 4 and k["surum"] == {"v2.1": 2, "v2.2": 2}
    assert "v2.1: 2" in ID.karne_cumlesi(k) and "v2.2: 2" in ID.karne_cumlesi(k)
