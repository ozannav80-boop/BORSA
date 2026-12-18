"""Telegram bildirimi (bildirim.py): olay algılama, mesaj biçimi, günlük 5 sınırı, tekrar engeli, defter, anahtar
güvenliği. Ağ gerektirmez; gerçek gönderim hiçbir testte yapılmaz (gonder_fn sahte)."""
import subprocess
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

import bildirim as B
from olcum import aksam_gorevi as A

KANIT = {"tepki": ("tutmadi", "RAPOR_34"), "kilit": ("tutmadi", "RAPOR_28"), "iptal": ("tutmadi", "RAPOR_28"),
         "K1": ("tutmadi", "RAPOR_TRADER"), "K2": ("tutmadi", "x"), "K3": ("tutmadi", "x"), "K4": ("tutmadi", "x"),
         "tarama": ("tutmadi", "RAPOR_32"), "ilk5": ("kismi", "RAPOR_30")}
SIMDI = datetime(2026, 12, 17, 19, 40)
SAHTE_ANAHTAR = "1234567890:" + "A" * 35


def _d(kapanis, dusuk=None):
    idx = pd.bdate_range("2026-12-01", periods=len(kapanis))
    c = np.array(kapanis, float)
    lo = np.array(dusuk if dusuk is not None else c * 0.99, float)
    return pd.DataFrame({"Open": c, "High": c * 1.01, "Low": lo, "Close": c, "Volume": 1e6, "ATR": 2.0}, index=idx)


def _h(alt, ust, kilit, sonraki="80,00–82,00", plan=True, iptal=None):
    """Özet seviyesi + grafik haritası. plan=True: İPTAL çizgisi `iptal` (yoksa alt); plan=False: iptal = kilit."""
    har = ({"kilit": kilit, "iptal": alt if iptal is None else iptal, "iptal_yon": -1, "plan": True,
            "sonraki": sonraki} if plan else
           {"kilit": kilit, "iptal": kilit, "iptal_yon": 1, "plan": False, "sonraki": sonraki})
    return {"ad": "harita seviyesi", "alt": alt, "ust": ust, "bolge": f"{alt:.2f}–{ust:.2f}".replace(".", ","),
            "kilit": kilit, "iptal": alt, "sonraki": sonraki, "kosul": {"yakin": True, "rr": False, "piyasa": False},
            "harita": har}


def _olay(tur, sembol, anahtar=None, kaynak="takip"):
    return B._olay(tur, sembol, kaynak, "2026-12-17", 100.0, "ne", "giriş", "iptal", 95.0, "hedef", 110.0, 2.0,
                   anahtar or f"{tur}|{sembol}", KANIT.get(tur, ("tutmadi", "x")))


# ---------------------------------------------------------------- olay algılama
def test_kilit_kapanisla_gecildi():
    d = _d([98, 99, 103])
    o = B.seviye_olaylari("BIMAS.IS", d, _h(90, 92, 100), _h(95, 97, 110), KANIT)
    assert [x["tur"] for x in o] == ["kilit"]
    assert o[0]["iptal_sayi"] == 100 and o[0]["hedef_sayi"] == 110 and o[0]["anahtar"] == "kilit|BIMAS.IS|100,00"
    assert o[0]["rr"] is not None and o[0]["rr"] > 0


def test_kilit_dun_zaten_ustundeyse_olay_yok():
    d = _d([98, 101, 103])
    assert B.seviye_olaylari("X.IS", d, _h(90, 92, 100), _h(90, 92, 110), KANIT) == []


def test_iptal_destek_altinda_kapanis():
    d = _d([95, 93, 88])
    o = B.seviye_olaylari("X.IS", d, _h(90, 92, 100), _h(80, 82, 90), KANIT)
    assert [x["tur"] for x in o] == ["iptal"]
    assert o[0]["rr"] is None and "80,00–82,00" in o[0]["hedef"]


def test_destek_bolgesine_gelis_harita_adiyla():
    d = _d([96, 95, 92.5], dusuk=[95, 94, 91])
    o = B.seviye_olaylari("X.IS", d, _h(90, 92, 100), _h(90, 92, 100), KANIT)
    assert [x["tur"] for x in o] == ["tepki"]
    assert o[0]["baslik"] == B.HARITA_AD                      # RAPOR_34 geçmedi: "tepki bölgesi" denmez
    k = dict(KANIT, tepki=("gecti", "RAPOR_34"))
    assert B.seviye_olaylari("X.IS", d, _h(90, 92, 100), None, k)[0]["baslik"] == B.TUR_AD["tepki"]


def test_iptal_grafikteki_iptal_cizgisinden():
    d = _d([95, 93, 89])                                  # Özet bölgesi 90 altında ama planın İPTAL çizgisi 88,5
    assert B.seviye_olaylari("X.IS", d, _h(90, 92, 100, iptal=88.5), None, KANIT) == []
    o = B.seviye_olaylari("X.IS", _d([95, 93, 88]), _h(90, 92, 100, iptal=88.5), None, KANIT)
    assert [x["tur"] for x in o] == ["iptal"] and o[0]["iptal_sayi"] == 88.5 and "İPTAL çizgisi 88,50" in o[0]["ne"]


def test_plansiz_kartta_iptal_mesaji_yok_kilit_tek_mesaj():
    d = _d([95, 93, 88])                                  # destek altında kapanış: plansız kartta iptal çizgisi yok
    assert B.seviye_olaylari("X.IS", d, _h(90, 92, 100, plan=False), None, KANIT) == []
    o = B.seviye_olaylari("X.IS", _d([98, 99, 103]), _h(90, 92, 100, plan=False), None, KANIT)
    assert [x["tur"] for x in o] == ["kilit"] and "KİLİT DİRENÇ · İPTAL" in o[0]["ne"]


def test_harita_grafik_cizgileriyle_ayni():
    import islem_plani as P
    from gostergeler import gostergeler
    from yardimci import sabit_ohlcv
    d = gostergeler(sabit_ohlcv())
    h = B.seviye(d, "BIMAS.IS")
    m = h["harita"]
    assert m is not None and set(m) >= {"kilit", "iptal", "iptal_yon", "plan"}
    if m["plan"]:
        assert m["iptal_yon"] == -1
    else:
        assert m["iptal"] == m["kilit"] and m["iptal_yon"] == 1


def test_bolgeden_uzak_kapanis_tepki_degil():
    d = _d([96, 95, 94], dusuk=[95, 94, 91])           # gün içi bölgeye indi ama kapanış 92 + 0,5 ATR'nin üstünde
    assert B.seviye_olaylari("X.IS", d, _h(90, 92, 100), None, KANIT) == []


def test_bolgenin_altina_kapanis_tepki_degil():
    d = _d([96, 95, 89], dusuk=[95, 94, 88])
    assert [x["tur"] for x in B.seviye_olaylari("X.IS", d, _h(90, 92, 100), None, KANIT)] == ["iptal"]


def test_kurulum_yalniz_yeni_olusunca(monkeypatch):
    import trader_kurulum as T
    z = {"kod": "K2", "ad": "Sıkışmadan kırılım", "tarih": pd.Timestamp("2026-12-17"), "giris": 100.0, "stop": 95.0,
         "tp1": 110.0, "rr": 2.0, "not": "15 günlük bant"}
    monkeypatch.setattr(T, "kurulumlar_t", lambda hd, t: [z] if t == 5 else [])
    assert [o["tur"] for o in B.kurulum_olaylari("X.IS", None, 5, KANIT)] == ["kurulum"]
    monkeypatch.setattr(T, "kurulumlar_t", lambda hd, t: [z])          # dün de vardı
    assert B.kurulum_olaylari("X.IS", None, 5, KANIT) == []


def test_tarama_uygun_ve_k_kaynagi():
    tr = {"tarih": pd.Timestamp("2026-12-17"), "uygun": [
        {"sembol": "A.IS", "kaynak": "kisa", "giris": 10.0, "stop": 9.5, "tp1": 11.0, "rr": 2.0, "neden": ""},
        {"sembol": "B.IS", "kaynak": "K1", "giris": 20.0, "stop": 19.0, "tp1": 23.0, "rr": 3.0}]}
    o = B.tarama_olaylari(tr, KANIT)
    assert [x["tur"] for x in o] == ["tarama", "kurulum"]
    assert o[1]["anahtar"] == "kurulum|B.IS|K1|19,00"


def test_ilk5_yalniz_kesin_liste_degisince():
    kayit = {"son": {"tarih": "2027-01-04", "liste": [{"sembol": s} for s in "ABCDE"]}, "ilk_n": 5}
    df = pd.DataFrame({"veri_gunu": ["2026-11-30"] * 5 + ["2026-12-31"] * 5, "sira": list(range(1, 6)) * 2,
                       "sembol": list("ABCDE") + list("ABCDF")})
    o = B.ilk5_olayi(pd.Timestamp("2027-01-04"), kayit, df, KANIT)
    assert o["tur"] == "ilk5" and "Giren: F" in o["ne"] and "Çıkan: E" in o["ne"] and o["kanit"][0] == "kismi"
    ayni = df.assign(sembol=list("ABCDE") * 2)
    assert B.ilk5_olayi(pd.Timestamp("2027-01-04"), kayit, ayni, KANIT) is None
    # ay içinde defter kaydı yok → önizleme → olay yok
    assert B.ilk5_olayi(pd.Timestamp("2026-12-17"), kayit, df[df.veri_gunu == "2026-11-30"].iloc[:0], KANIT) is None


# ---------------------------------------------------------------- mesaj
def test_mesaj_alanlari_ve_dil():
    m = B.mesaj(_olay("kilit", "BIMAS.IS"), "kırmızı (yeni alım yok)")
    for s in ("BIMAS · ", "Ne oldu:", "Giriş şartı:", "İptal seviyesi:", "Hedef:", "Risk/ödül: 1 : 2,0",
              "Piyasa ışığı: kırmızı", "Kanıt: tutmadı", B.GOZLEM, "Yatırım tavsiyesi değildir."):
        assert s in m
    assert ".IS" not in m and "kesin kazanç" not in m.lower()
    m5 = B.mesaj(dict(_olay("ilk5", "ILK5"), rr=None), "yeşil")
    assert "Kanıt: kısmi" in m5 and B.GOZLEM not in m5 and "Risk/ödül: uygulanmaz" in m5


# ---------------------------------------------------------------- sınır ve tekrar
def test_gunluk_sinir_ve_oncelik():
    ol = [_olay("tarama", f"T{i}.IS") for i in range(4)] + [_olay("iptal", "Z.IS"), _olay("kilit", "Y.IS"),
                                                             _olay("tepki", "X.IS")]
    gid, kal = B.sec(ol, B.defter_oku("yok.csv"), SIMDI)
    assert len(gid) == 5 and len(kal) == 2
    assert [o["tur"] for o in gid[:3]] == ["iptal", "kilit", "tepki"]


def test_tekrar_engeli_ve_bugun_sayilan():
    df = pd.DataFrame([{"kayit": "2026-12-10 19:30", "anahtar": "kilit|Y.IS", "durum": "kapali"},
                       {"kayit": "2026-12-17 19:30", "anahtar": "a", "durum": "gonderildi"},
                       {"kayit": "2026-12-17 19:31", "anahtar": "b", "durum": "gonderildi"},
                       {"kayit": "2026-12-17 19:32", "anahtar": "c", "durum": "hata"},
                       {"kayit": "2026-10-01 19:30", "anahtar": "iptal|Z.IS", "durum": "gonderildi"}])
    df["tur"], df["sembol"] = "x", "x"
    ol = [_olay("kilit", "Y.IS"), _olay("kilit", "Y.IS"), _olay("iptal", "Z.IS")] + \
         [_olay("tarama", f"T{i}.IS") for i in range(4)]
    gid, kal = B.sec(ol, df, SIMDI)
    assert "kilit|Y.IS" not in {o["anahtar"] for o in gid + kal}        # 7 gün önce: tekrar yok
    assert gid[0]["anahtar"] == "iptal|Z.IS"                             # 77 gün önce: yeniden olabilir
    assert len(gid) == 3 and len(kal) == 2                               # bugün 2 gitti (hata sayılmaz)


# ---------------------------------------------------------------- akşam adımı
def _adim(tmp_path, olaylar, monkeypatch, engel=None, gonder=None):
    monkeypatch.setattr(B, "olaylari_bul", lambda *a, **k: list(olaylar))
    monkeypatch.setattr(B, "sonuclari_guncelle", lambda *a, **k: 0)
    cagri = []

    def g(m):
        cagri.append(m)
        return gonder(m) if gonder else (True, "gönderildi")
    r = B.aksam_adimi({"uygun": []}, SIMDI, yazdir=lambda *_: None, gonder_fn=g, ayar={"gonder": True,
                      "sohbet_no": "1", "takip_ek": []}, kanit=KANIT, dosya=tmp_path / "d.csv", takip=[],
                      veri={}, kayit={}, sira_defter=pd.DataFrame(), engel=engel or "")
    return r, cagri, B.defter_oku(tmp_path / "d.csv")


def test_olay_yoksa_mesaj_ve_satir_yok(tmp_path, monkeypatch):
    r, cagri, df = _adim(tmp_path, [], monkeypatch)
    assert r["olay"] == 0 and cagri == [] and len(df) == 0


def test_kapaliyken_gonderilmez_ama_deftere_yazilir(tmp_path, monkeypatch):
    r, cagri, df = _adim(tmp_path, [_olay("kilit", "Y.IS")], monkeypatch, engel="gönderim kapalı")
    assert cagri == [] and list(df.durum) == ["kapali"] and "Yatırım tavsiyesi değildir." in df.mesaj[0]
    r2, cagri2, df2 = _adim(tmp_path, [_olay("kilit", "Y.IS")], monkeypatch, engel="gönderim kapalı")
    assert r2["secilen"] == 0 and len(df2) == 1                         # ikinci çalışmada tekrar yok


def test_acikken_gonderir_sinir_ve_hata(tmp_path, monkeypatch):
    ol = [_olay("tarama", f"T{i}.IS") for i in range(7)]
    r, cagri, df = _adim(tmp_path, ol, monkeypatch)
    assert len(cagri) == 5 and r["gonderilen"] == 5 and r["sinir"] == 2
    assert sorted(df.durum.value_counts().items()) == [("gonderildi", 5), ("sinir", 2)]
    # hata: anahtar metne karışsa da deftere/ekrana girmez
    (tmp_path / "h").mkdir()
    r, cagri, df = _adim(tmp_path / "h", [_olay("kilit", "Q.IS")], monkeypatch,
                         gonder=lambda m: (False, f"URLError bot{SAHTE_ANAHTAR}/sendMessage"))
    assert "hata" in set(df.durum) and SAHTE_ANAHTAR not in df.to_csv()


# ---------------------------------------------------------------- anahtar güvenliği
def test_temizle_anahtari_siler():
    m = B.temizle(f"https://api.telegram.org/bot{SAHTE_ANAHTAR}/sendMessage hata {SAHTE_ANAHTAR}", SAHTE_ANAHTAR)
    assert SAHTE_ANAHTAR not in m and "***" in m


def test_gonderim_engelleri(tmp_path):
    f = tmp_path / "telegram_anahtar.txt"
    ac = {"gonder": True, "sohbet_no": "42", "takip_ek": []}
    assert "kapalı" in B.gonderim_engeli(dict(ac, gonder=False), f, disinda=True)
    assert "yok" in B.gonderim_engeli(ac, f, disinda=True)
    f.write_text("yanlis\n", encoding="utf-8")
    assert "biçim" in B.gonderim_engeli(ac, f, disinda=True)
    f.write_text(SAHTE_ANAHTAR + "\n", encoding="utf-8")
    e = B.gonderim_engeli(ac, f, disinda=False)
    assert "dışarıda" in e and SAHTE_ANAHTAR not in e
    assert "sohbet" in B.gonderim_engeli(dict(ac, sohbet_no=""), f, disinda=True)
    assert B.gonderim_engeli(ac, f, disinda=True) is None


def test_anahtar_ayar_ve_defter_git_disinda():
    r = subprocess.run(["git", "check-ignore", "telegram_anahtar.txt", "telegram_ayar.json", "bildirim_defteri.csv"],
                       cwd=B.KOK, capture_output=True, text=True)
    assert r.returncode == 0 and len(r.stdout.split()) == 3
    assert {"telegram", "bildirim"} <= set(A.ASLA)
    assert not any("telegram" in d or "bildirim" in d for d in A.GONDERILECEK)


def test_kodda_anahtar_yok():
    metin = (B.KOK / "bildirim.py").read_text(encoding="utf-8")
    assert not B.ANAHTAR_BICIM.search(metin.replace("\n", " ")) and "api.telegram.org/bot{anahtar}" in metin
    import re
    assert not re.search(r"\d{8,10}:[A-Za-z0-9_-]{35}", metin)


# ---------------------------------------------------------------- sonra ne oldu
def test_sonuc_hedef_once_ve_bekleyen():
    idx = pd.bdate_range("2026-12-01", periods=20)
    c = np.linspace(100, 120, 20)
    x = pd.DataFrame({"Open": c, "High": c + 1, "Low": c - 1, "Close": c}, index=idx)
    xu = x.copy()
    r = {"veri_gunu": f"{idx[2]:%Y-%m-%d}", "tur": "kilit", "sembol": "S", "hedef_sayi": "106", "iptal_sayi": "95",
         "liste": ""}
    s = B.sonuc_hesapla(r, {"S": x}, xu)
    assert s["sonuc"].startswith("Önce hedef") and float(s["sonuc_getiri"]) > 0
    assert B.sonuc_hesapla(dict(r, veri_gunu=f"{idx[15]:%Y-%m-%d}"), {"S": x}, xu) is None       # vade dolmadı
    r2 = dict(r, hedef_sayi="200", iptal_sayi="114")
    assert B.sonuc_hesapla(r2, {"S": x[::-1].set_axis(idx)}, xu)["sonuc"].startswith("Önce iptal")


# ---------------------------------------------------------------- akşam görevi bağlantısı
def test_aksam_gorevi_bildirim_adimi(tmp_path):
    oz = {"toplam": 10, "veri_yok": [], "son_gun": "2026-12-17", "ay_sonu": [], "tarayici": True}
    cagri, yaz = [], []
    assert A.calistir(SIMDI, defter_main=lambda: oz, durum_dosya=tmp_path / "d.json", kilit=tmp_path / "k",
                      otomatik=False, yazdir=yaz.append, bildirim_fn=lambda o, y: cagri.append(o)) == "basarili"
    assert cagri == [oz]

    def patla(o, y):
        raise RuntimeError(f"bot{SAHTE_ANAHTAR}")
    yaz = []
    assert A.calistir(SIMDI, zorla=True, defter_main=lambda: oz, durum_dosya=tmp_path / "d.json",
                      kilit=tmp_path / "k", otomatik=False, yazdir=yaz.append, bildirim_fn=patla) == "basarili"
    assert any("Bildirim adımı atlandı" in s for s in yaz) and not any(SAHTE_ANAHTAR in s for s in yaz)
    assert A._bildirim(oz) is None                                     # taramasız özet: hiçbir şey yapmaz


def test_kanit_oku_gercek_dosyalar():
    k = B.kanit_oku()
    assert k["ilk5"][0] == "kismi" and k["tarama"][0] == "tutmadi" and k["tepki"][0] == "tutmadi"
    assert all(k[x][0] in B.KANIT_AD for x in k)


def test_hissede_gunde_tek_mesaj_ve_tur_arasi():
    ol = [_olay("tepki", "X.IS"), _olay("kilit", "X.IS"), _olay("tepki", "Y.IS", "tepki|Y.IS|yeni-seviye")]
    df = pd.DataFrame([{"kayit": "2026-12-14 19:30", "anahtar": "tepki|Y.IS|eski-seviye", "durum": "kapali",
                        "tur": "tepki", "sembol": "Y.IS"}])
    gid, kal = B.sec(ol, df, SIMDI)
    assert [o["anahtar"] for o in gid] == ["kilit|X.IS"] and kal == []     # X: kilit öncelikli; Y: 3 gün önce tepki
    gid, _ = B.sec(ol, df.assign(kayit="2026-12-05 19:30"), SIMDI)
    assert {o["sembol"] for o in gid} == {"X.IS", "Y.IS"}


# ---------------------------------------------------------------- testi geçmeyen tepki: yalnız defter
def test_tepki_testi_gecmeyince_gonderilmez(tmp_path, monkeypatch):
    ol = [_olay("tepki", "X.IS")] + [_olay("tarama", f"T{i}.IS") for i in range(5)] + [_olay("kilit", "X.IS")]
    r, cagri, df = _adim(tmp_path, ol, monkeypatch)
    assert r["sessiz"] == 1 and len(cagri) == 5 and not any(B.TUR_AD["tepki"] in m for m in cagri)
    assert sorted(df.durum.value_counts().items()) == [("gonderildi", 5), ("sessiz", 1), ("sinir", 1)]
    assert set(df.loc[df.durum == "sessiz", "tur"]) == {"tepki"}
    assert "kilit|X.IS" in set(df.loc[df.durum == "gonderildi", "anahtar"])      # tepki aynı hissenin kilidini engellemez
    r2, cagri2, df2 = _adim(tmp_path, [_olay("tepki", "X.IS")], monkeypatch)
    assert r2["sessiz"] == 0 and cagri2 == [] and len(df2) == len(df)             # aynı tepki 30 gün yeniden yazılmaz


def test_tepki_testi_gecince_gonderilir():
    o = dict(_olay("tepki", "X.IS"), kanit=("gecti", "RAPOR_34"))
    sessiz, aday = B.ayir([o], None, SIMDI)
    assert sessiz == [] and aday == [o]
    assert B.ayir([_olay("tepki", "X.IS")], None, SIMDI)[0] and not B.sessiz_mi(_olay("kilit", "X.IS"))
