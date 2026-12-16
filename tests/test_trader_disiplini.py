"""PLAN.md 39: trader disiplini katmanı. Tek yapı kaynağı, rejime göre sıkı eşik, piyasa ışığı (tarayıcıyla aynı), kayıp
freni, sabit çıktı sırası, eksik veride güvenli çıktı, grafik ile kutunun aynı planı göstermesi. Al/sat kuralı değişmez;
bu katman yalnız daha temkinli gösterir."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import enstruman as E
import islem_plani as P
import karar_dili as KD
from risk import gunluk as GN

KOK = Path(__file__).resolve().parent.parent
BIST, ABD = E.profil("THYAO.IS"), E.profil("AAPL")


def kart(durum="simdi_al", vade="kisa", yon="yukarı", tp1=109.0, kirilim=None, tekrar=None):
    plan = None if durum == "uzak_dur" else {"giris": 100.0, "stop": 95.0, "tp1": tp1, "tp2": 115.0, "bant": (99.0, 100.0)}
    return {"vade": vade, "durum": durum, "ad": P.DURUM_AD[durum], "plan": plan, "yon": yon, "kirilim": kirilim,
            "tekrar_bak": tekrar, "neden": None, "metin": {"alim": "Alım bandı 99 – 100.", "zarar": "Zarar kes 95."}}


RJ = {k: {"kod": k, "ad": KD.REJIM_AD[k], "esik": KD.REJIM_ESIK.get(k)} for k in ("YUKSELEN", "DUSEN", "YATAY", "OYNAK")}
RJ[None] = {"kod": None, "ad": KD.REJIM_AD[None], "esik": KD.REJIM_ESIK[None]}


# ---------------------------------------------------------------- rejim eşiği (yalnız sıkılaştırır)
def test_rejim_yukselende_eski_esik_yatayda_sikilasir():
    k = kart(tp1=109.0)                                   # R/Ö 1 : 1,8
    assert KD.karar(k, BIST, rejim=RJ["YUKSELEN"])["durum"] == "uygun"
    assert KD.karar(k, BIST)["durum"] == "uygun"           # rejim verilmezse eski davranış
    for r in ("YATAY", "DUSEN", None):
        kd = KD.karar(k, BIST, rejim=RJ[r])
        assert kd["durum"] == "uzak" and kd["esik"] == 2.0 and "eşik 2" in kd["neden"] and not kd["plan_goster"]
    assert KD.karar(kart(tp1=111.0), BIST, rejim=RJ["YATAY"])["durum"] == "uygun"      # 1 : 2,2


def test_asiri_oynakta_kisa_vade_girisi_yok_uzun_vade_etkilenmez():
    kd = KD.karar(kart(tp1=120.0), BIST, rejim=RJ["OYNAK"])
    assert kd["durum"] == "uzak" and "oynak" in kd["neden"].lower()
    ku = KD.karar(kart(vade="uzun", tp1=109.0), BIST, rejim=RJ["OYNAK"])
    assert ku["durum"] == "uygun" and ku["rejim"] is None and ku["esik"] == 1.5


def test_rejim_oku_kisa_ve_bozuk_veride_okunamadi():
    assert KD.rejim_oku(None)["kod"] is None and KD.rejim_oku(None)["esik"] == 2.0
    idx = pd.bdate_range("2020-01-01", periods=300)
    d = pd.DataFrame({"Open": np.nan, "High": np.nan, "Low": np.nan, "Close": np.nan, "Volume": np.nan}, index=idx)
    assert KD.rejim_oku(d)["kod"] is None
    c = pd.Series(np.linspace(100, 200, 300), index=idx)
    d = pd.DataFrame({"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c, "Volume": 1e6})
    assert KD.rejim_oku(d)["kod"] == "YUKSELEN"


# ---------------------------------------------------------------- piyasa ışığı (tarayıcıyla aynı)
def test_kirmizi_piyasada_uygun_teyite_iner_tarayici_cumlesiyle():
    assert KD.PIYASA_KIRMIZI in (KOK / "tarayici.py").read_text(encoding="utf-8")
    kir = {"durum": "kirmizi", "ad": KD.PIYASA_AD["kirmizi"]}
    kd = KD.karar(kart(tp1=112.0), BIST, piyasa=kir)
    assert kd["durum"] == "teyit" and kd["neden"] == KD.PIYASA_KIRMIZI and kd["plan_goster"]
    assert "Piyasa (BIST100): kırmızı" in kd["piyasa_yapi"]
    kt = KD.karar(kart("bekleme_emri", tp1=112.0), BIST, piyasa=kir)
    assert kt["durum"] == "teyit" and KD.PIYASA_KIRMIZI_NOT in kt["neden"]
    assert KD.karar(kart(tp1=112.0), ABD, piyasa=kir)["durum"] == "uygun"           # ABD hissesinde BIST ışığı yok
    assert KD.karar(kart(tp1=112.0, vade="uzun"), BIST, piyasa=kir)["durum"] == "uygun"   # yalnız kısa vade
    assert KD.karar(kart(tp1=112.0), BIST, piyasa={"durum": "yesil", "ad": "yeşil"})["durum"] == "uygun"


def test_piyasa_oku_tarayici_isigiyla_ayni():
    import trader_kurulum as T
    idx = pd.bdate_range("2024-01-01", periods=260)
    c = pd.Series(np.linspace(200, 100, 260), index=idx)           # 200 günlüğün altında → kırmızı
    xu = pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c, "Volume": 1.0})
    assert KD.piyasa_oku(xu)["durum"] == T.piyasa_isigi(xu)["durum"] == "kirmizi"
    assert KD.piyasa_oku(None) == {"durum": None, "ad": "okunamadı"}
    assert KD.piyasa_oku(xu.head(50))["durum"] is None


# ---------------------------------------------------------------- kayıp freni
def _gunluk(cikislar, tarihler):
    n = len(cikislar)
    return pd.DataFrame({"tarih": ["2026-12-01"] * n, "sembol": ["X"] * n, "yon": [1] * n, "giris": [10.0] * n,
                         "stop": [9.0] * n, "cikis": cikislar, "lot": [1] * n, "cikis_tarih": tarihler, "not": [""] * n})


def test_kayip_freni():
    g = _gunluk([9.5, 9.0, 9.5], ["2026-12-10", "2026-12-11", "2026-12-12"])
    f = GN.koruma(g, "2026-12-16")
    assert f["aktif"] and f["ardisik"] == 3 and "üst üste" in f["neden"]
    f = GN.koruma(_gunluk([11.0, 9.5, 9.5], ["2026-12-10", "2026-12-11", "2026-12-12"]), "2026-12-16")
    assert not f["aktif"] and f["ardisik"] == 2
    f = GN.koruma(_gunluk([12.0, 9.0, 9.0], ["2026-12-10", "2026-12-16", "2026-12-16"]), "2026-12-16")
    assert f["aktif"] and f["bugun_R"] == -2.0 and "bugün" in f["neden"]
    g = _gunluk([np.nan, "abc", 9.0], ["2026-12-10", None, "bozuk"])                # açık işlem, bozuk satırlar
    assert not GN.koruma(g, "2026-12-16")["aktif"]
    for bos in (None, pd.DataFrame(columns=GN.KOLON)):
        assert GN.koruma(bos)["aktif"] is False and GN.koruma(bos)["kural"]


def test_fren_acikken_uygun_uzak_dur_olur():
    fr = {"aktif": True, "neden": "Kayıp freni: son 3 işlem üst üste zararla kapandı.", "kural": GN.KORUMA_KURAL}
    kd = KD.karar(kart(tp1=112.0), BIST, fren=fr)
    assert kd["durum"] == "uzak" and kd["neden"].startswith("Kayıp freni") and not kd["plan_goster"]
    assert KD.karar(kart("bekleme_emri", tp1=112.0), BIST, fren=fr)["durum"] == "teyit"


# ---------------------------------------------------------------- tek kaynak, çelişkisiz metin
def test_satis_nedeni_gercek_egilimden():
    assert P.satis_nedeni({"yon": "aşağı"}) == "Kısa vadeli eğilim aşağı: alım şartı yok."
    for k in ({"yon": "yatay", "kirilim": (90.0, 92.0)}, {"yon": "yatay"}, {"yon": "yukarı", "kirilim": (1, 2)}):
        s = P.satis_nedeni(k)
        assert "aşağı" not in s and f"eğilim {k['yon']}" in s
    k = kart("aciga_satis", yon="yatay", kirilim=(90.0, 92.0))
    kd = KD.karar(k, BIST)
    assert kd["durum"] == "uzak" and "Kısa vadeli eğilim (günlük): yatay" in kd["yon_yapi"]
    assert "aşağı" not in kd["neden"] and "VİOP" in kd["neden"]
    sg = P.spot_gorunumu(dict(k, ilk_direnc_bolge=None, adim=0.25), BIST)
    assert "aşağı" not in sg["neden"]


def test_haftalik_yapi_tek_kaynaktan():
    u = dict(kart(vade="uzun"), haftalik_yapi="karışık")
    k = kart()
    kd = KD.karar(k, BIST, uzun=u, yapi={"htf": "yukselis"})
    ku = KD.karar(u, BIST, yapi={"htf": "yukselis"})
    assert kd["htf"] == ku["htf"] == "yukselis"            # yapı motoru islem_plani'nin metninin önüne geçer
    assert "Yapı (haftalık): yükseliş" in kd["yon_yapi"] and "Yapı (haftalık): yükseliş" in ku["yon_yapi"]
    assert "yatay" not in ku["yon_yapi"]
    assert KD.karar(u, BIST, yapi=None)["htf"] == "yatay"  # yapı motoru okunamazsa yedek
    assert KD.karar(k, BIST)["htf_ad"] == "okunamadı"


def _metin(kd):
    return " ".join(x for _, s in KD.cikti(kd) for x in s)


@pytest.mark.parametrize("yon", ["yukarı", "yatay", "yukarı ama bozuluyor"])
@pytest.mark.parametrize("du", ["simdi_al", "bekleme_emri", "uzak_dur", "aciga_satis"])
def test_kisa_kutuda_yon_celiskisi_yok(du, yon):
    """Eğilim aşağı değilken kısa vade kutusunda hiçbir yerde 'eğilim aşağı' / 'yön aşağı' geçmez."""
    k = kart(du, yon=yon, kirilim=(90.0, 92.0) if du == "aciga_satis" else None, tekrar=105.0)
    m = _metin(KD.karar(k, BIST, rejim=RJ["YATAY"], yapi={"htf": "yatay"}))
    assert "eğilim aşağı" not in m and "yön aşağı" not in m and f"eğilim (günlük): {yon}" in m


# ---------------------------------------------------------------- sabit çıktı sırası, güvenli fallback
def test_cikti_sirasi_ve_icerik():
    kd = KD.karar(kart(tp1=112.0), BIST, rejim=RJ["YUKSELEN"], piyasa={"durum": "yesil", "ad": "yeşil"})
    b = KD.cikti(kd, lot="10 lot")
    assert [x for x, _ in b] == ["Durum", "Piyasa ve yapı", "Plan / şartlar", "Kural notu"]
    assert b[0][1][0].startswith("İşlem Koşulu Uygun")
    assert b[1][1][0].startswith(KD.REJIM_ETIKET + ": yükselen trend")
    assert [s.split(":")[0] for s in b[2][1]] == ["Tetikleyici", "Zarar kes / geçersizlik", "Hedefler", "Lot ve kasa riski"]
    assert "TP1 112,00 (R/Ö 1 : 2,4)" in b[2][1][2]
    u = KD.cikti(KD.karar(kart("uzak_dur", tekrar=105.0), BIST))
    assert u[3][0] == "Neden işlem yok" and u[2][1][0].startswith("Plan yok")
    assert any(s.startswith("Ne beklenecek: 105,00 üstünde") for s in u[3][1])
    t = KD.cikti(KD.karar(kart("bekleme_emri", tp1=112.0), BIST))
    assert t[3][0] == "Ne bekleniyor" and t[2][1][0].startswith("Tetikleyici")


def test_gecersiz_senaryo_yeni_kurgu_bekleniyor():
    g = {"durum": "gecersiz", "neden": "Gün içinde TP1 (109,00) görüldü: plan güncellenmeli."}
    kd = KD.karar(kart(tp1=112.0), BIST, gec=g)
    b = KD.cikti(kd)
    assert kd["etiket"] == "Senaryo Geçersiz" and not kd["plan_goster"] and kd["tp1"] is None
    assert KD.GECERSIZ_EK in b[3][1] and b[2][1][0].startswith("Plan yok")


@pytest.mark.parametrize("kd", [None, {}, {"durum": "bilinmez"}, {"durum": "uygun", "plan_goster": True},
                                {"etiket": float("nan"), "neden": float("nan"), "yapi": {"metin": None}},
                                {"durum": "teyit", "yapi": "bozuk", "fren": "bozuk"}])
def test_cikti_bozuk_girdide_hata_vermez(kd):
    b = KD.cikti(kd)
    assert len(b) == 4 and all(isinstance(x, str) and x for _, s in b for x in s)
    assert "nan" not in " ".join(x for _, s in b for x in s).lower().split()


def test_nan_plan_ve_eksik_veri():
    k = kart(tp1=float("nan"))
    kd = KD.karar(k, BIST, rejim=RJ["YUKSELEN"])
    assert kd["durum"] == "uzak" and "hesaplanamadı" in kd["neden"]
    kd = KD.karar(kart(), BIST, veri={"tamam": False, "nedenler": ["Veri kısa (40 gün)."]}, rejim=RJ[None])
    assert kd["durum"] == "uzak" and kd["neden"] == "Veri kısa (40 gün)." and len(KD.cikti(kd)) == 4
    assert KD.karar(None, BIST)["durum"] == "uzak"


# ---------------------------------------------------------------- grafik ile kutu aynı planı gösterir
def test_grafik_cizgileri_kutuyla_ayni():
    def cizgi(k, kd):                                          # panelin ozet_v2_ust'teki çağrısı
        return P.grafik_cizgileri(k if kd["plan_goster"] else dict(k, plan=None))
    k = kart(tp1=109.0, tekrar=None)
    uz = KD.karar(k, BIST, rejim=RJ["YATAY"])                  # eşik altı: kutu plan göstermez
    assert not uz["plan_goster"] and cizgi(k, uz) == []
    ty = KD.karar(kart(tp1=112.0), BIST, piyasa={"durum": "kirmizi", "ad": "kırmızı"})
    c = {e: f for f, e, _ in cizgi(kart(tp1=112.0), ty)}
    assert ty["durum"] == "teyit" and c["ZARAR KES"] == 95.0 and c["TP1"] == ty["tp1"] and c["TP2"] == ty["tp2"]


# ---------------------------------------------------------------- PLAN.md 40: öteki ekranlar
def _oz(z, gun="2026-12-16"):
    return {"veri_gunu": gun, "uygun": [z]}


Z_KISA = {"sembol": "AKBNK.IS", "kaynak": "kisa", "giris": 55.2, "stop": 54.3, "tp1": 56.8, "rr": 1.78, "rejim": "YATAY"}


def test_tarama_notu_ozet_kutusunda():
    n = KD.tarama_notu(_oz(Z_KISA), "AKBNK.IS", pd.Timestamp("2026-12-16"))
    assert n.startswith("BIST 50 taraması bugün bu hisseyi kısa vade planı ile uygun saydı") and "1 : 1,8" in n
    assert KD.tarama_notu(_oz(Z_KISA), "THYAO.IS") is None
    assert KD.tarama_notu(_oz(Z_KISA, "2026-12-15"), "AKBNK.IS", pd.Timestamp("2026-12-16")) is None   # eski tarama
    assert KD.tarama_notu(None, "AKBNK.IS") is None and KD.tarama_notu({"uygun": "bozuk"}, "AKBNK.IS") is None
    k2 = dict(Z_KISA, kaynak="K2")
    assert "Sıkışmadan kırılım kurulumu" in KD.tarama_notu(_oz(k2), "AKBNK.IS")
    kd = KD.karar(kart(tp1=109.0), BIST, rejim=RJ["YATAY"])                        # kutu: Uzak Dur (rejim eşiği)
    kd["tarama"] = n
    b = KD.cikti(kd)
    assert b[3][1][0].startswith("BIST 50 taraması") and any("eşik 2" in s for s in b[3][1])
    kd = KD.karar(kart(tp1=112.0), BIST)
    kd["tarama"] = n
    assert not any("taraması" in s for _, ss in KD.cikti(kd) for s in ss)        # ikisi de uygunsa tekrar yazılmaz


def test_bugun_kart_notu_ve_denetim():
    import bugun as BG
    assert "Uzak Dur" in BG.kart_notu(Z_KISA) and "1 : 2,0" in BG.kart_notu(Z_KISA)
    assert BG.kart_notu(dict(Z_KISA, rejim="YUKSELEN")) is None
    assert BG.kart_notu(dict(Z_KISA, rr=2.4)) is None
    assert "oynak" in BG.kart_notu(dict(Z_KISA, rejim="OYNAK"))
    assert "Geri çekilmede alım" in BG.kart_notu(dict(Z_KISA, kaynak="K1"))
    eski = {k: v for k, v in Z_KISA.items() if k != "rejim"}                      # eski kayıt: rejim alanı yok
    assert BG.kart_notu(eski) is None
    oz = {"veri_gunu": "2026-12-16", "yazildi": "2026-12-16 19:30", "piyasa": {"durum": "yesil", "endeks": 1.0,
          "sma50": 1.0, "sma200": 1.0}, "n_liste": 50, "n_uygun": 1, "n_bekle": 0, "n_uzak": 49, "n_veri_yok": 0,
          "uygun": [Z_KISA], "liste_eski": False}
    izin = {"AKBNK.IS"}
    assert BG.denetle(oz, izin) == [] and BG.denetle(dict(oz, uygun=[eski]), izin) == []
    assert any("rejim" in s for s in BG.denetle(dict(oz, uygun=[dict(Z_KISA, rejim="<script>")]), izin))


def test_tarayici_uygunda_rejim_bilgisi_sonucu_degistirmez(monkeypatch):
    import tarayici as TR
    from yardimci import sabit_ohlcv
    x = sabit_ohlcv(n=400, seed=3)
    sahte = {"sembol": "AAA.IS", "sonuc": TR.UYGUN, "rr": 2.0, "uzaklik_atr": None}
    monkeypatch.setattr(TR, "hisse_tara", lambda d, s, p: dict(sahte, sembol=s))
    r = TR.tara({"AAA.IS": x}, sabit_ohlcv(n=400, seed=5), ["AAA.IS"])
    assert len(r["uygun"]) == 1 and r["uygun"][0]["rejim"] in KD.REJIM_AD and r["uygun"][0]["sonuc"] == TR.UYGUN
