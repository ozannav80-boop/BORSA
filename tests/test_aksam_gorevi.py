"""Akşam defteri güvenilirliği (olcum/aksam_gorevi.py) ve ay sonu listesinin kesinleşmesi (31.12.2026 / 04.01.2027).

Ağ gerektirmez: fiyatlar sabit rastgele seriler, git denemeleri geçici klasörde yerel bir 'uzak' depoyla yapılır."""
import json
import shutil
import subprocess
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

import degisim as DG
import siralama as S
from olcum import aksam_gorevi as A
from olcum import gunluk_defter as G
from ozellikler import hazirla

SEMBOLLER = [f"H{i}.IS" for i in range(8)]
TATIL = [pd.Timestamp("2027-01-01")]          # yılbaşı: BIST kapalı


def _gunler(son):
    return pd.bdate_range("2025-06-02", son).difference(pd.DatetimeIndex(TATIL))


def _ohlcv(seed, idx):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0005 * (seed % 4 - 1.5), 0.018, len(idx))))
    o = c * np.exp(rng.normal(0, 0.004, len(idx)))
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.01, "Low": np.minimum(o, c) * 0.99, "Close": c,
                         "Volume": rng.integers(100_000, 900_000, len(idx)).astype(float)}, index=idx)


@pytest.fixture(scope="module")
def piyasa():
    """04.01.2027'ye kadar 8 hisse + endeks (yılbaşı tatili yok)."""
    idx = _gunler("2027-01-04")
    return {s: _ohlcv(i + 1, idx) for i, s in enumerate(SEMBOLLER)}, _ohlcv(99, idx)


def _ozellik_kapanis(piyasa, son):
    h, e = piyasa
    son = pd.Timestamp(son)
    e = e[e.index <= son]
    oz = {s: hazirla(x[x.index <= son], e, seviye=False) for s, x in h.items()}
    kap = {s: x.loc[x.index <= son, "Close"] for s, x in h.items()}
    return oz, kap


# ---------------------------------------------------------------- ay sonu kaydı
def test_31_aralik_aksami_ay_sonu_yazilir(piyasa, tmp_path):
    f = tmp_path / "siralama_defteri.csv"
    oz, kap = _ozellik_kapanis(piyasa, "2026-12-31")
    yaz = G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-31"), f, yazdir=lambda *_: None)
    assert [(f"{t:%Y-%m-%d}", n) for t, n in yaz] == [("2026-12-31", 5)]
    d = pd.read_csv(f, dtype=str, encoding="utf-8-sig")
    assert list(d.columns) == G.SIRALAMA_ALAN                     # yalnızca piyasa verisi + yazılma anı
    assert set(d.columns) <= A.SIRALAMA_KOLON
    assert (d.veri_gunu == "2026-12-31").all() and list(d.sira) == ["1", "2", "3", "4", "5"]
    # ikinci çalışma aynı günü iki kez yazmaz
    assert G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-31"), f, yazdir=lambda *_: None) == []
    assert len(pd.read_csv(f, encoding="utf-8-sig")) == 5


def test_31_aralik_kacirildi_04_ocakta_ayni_liste_tamamlanir(piyasa, tmp_path):
    """31.12 akşamı çalışmadı (bilgisayar kapalı / yarıda kaldı); 04.01.2027 akşamı aynı liste, aynı fiyatla yazılır."""
    zamaninda, gec = tmp_path / "a.csv", tmp_path / "b.csv"
    oz, kap = _ozellik_kapanis(piyasa, "2026-12-31")
    G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-31"), zamaninda, yazdir=lambda *_: None)
    oz2, kap2 = _ozellik_kapanis(piyasa, "2027-01-04")
    assert G.eksik_ay_sonlari(sorted({t for x in oz2.values() for t in x.index}), pd.Timestamp("2027-01-04"), gec) \
        == [pd.Timestamp("2026-12-31")]
    yaz = G.ay_sonlarini_yaz(oz2, kap2, pd.Timestamp("2027-01-04"), gec, yazdir=lambda *_: None)
    assert [(f"{t:%Y-%m-%d}", n) for t, n in yaz] == [("2026-12-31", 5)]
    a = pd.read_csv(zamaninda, dtype=str, encoding="utf-8-sig").drop(columns="kayit")
    b = pd.read_csv(gec, dtype=str, encoding="utf-8-sig").drop(columns="kayit")
    pd.testing.assert_frame_equal(a, b)                             # geleceği görmeden: birebir aynı
    assert G.eksik_ay_sonlari(sorted({t for x in oz2.values() for t in x.index}), pd.Timestamp("2027-01-04"), gec) == []


def test_veri_gecikirse_30_aralik_ay_sonu_sayilmaz_sonra_tamamlanir(piyasa, tmp_path):
    f = tmp_path / "s.csv"
    oz, kap = _ozellik_kapanis(piyasa, "2026-12-30")                # 31.12 mumu henüz gelmedi
    assert G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-30"), f, yazdir=lambda *_: None) == []
    oz, kap = _ozellik_kapanis(piyasa, "2026-12-31")                # 01.01 (tatil) akşamı yeniden: 31.12 yazılır
    assert len(G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-31"), f, yazdir=lambda *_: None)) == 1


def test_canli_baslangictan_onceki_ay_sonlari_doldurulmaz(piyasa, tmp_path):
    oz, _ = _ozellik_kapanis(piyasa, "2026-12-15")
    assert G.eksik_ay_sonlari(sorted({t for x in oz.values() for t in x.index}), pd.Timestamp("2026-12-15"),
                              tmp_path / "yok.csv") == []          # Kasım ve öncesi canlı değil


def test_eski_bicimli_deftere_kolon_eklenmez(tmp_path):
    f = tmp_path / "eski.csv"
    f.write_text("veri_gunu,sira,sembol,puan,fiyat\n2026-11-30,1,A.IS,80.0,10.0\n", encoding="utf-8-sig")
    assert G.siralama_deftere_yaz(pd.Timestamp("2026-12-31"), [("B.IS", 70.0)], {"B.IS": 5.0}, f) == 1
    d = pd.read_csv(f, encoding="utf-8-sig")
    assert list(d.columns) == ["veri_gunu", "sira", "sembol", "puan", "fiyat"] and len(d) == 2


# ---------------------------------------------------------------- panel: liste "kesin" mi
@pytest.mark.parametrize("an", ["2026-12-31 20:15", "2027-01-01 12:00", "2027-01-04 10:00", "2027-01-04 20:00",
                                "2027-01-29 12:00"])
def test_ay_sonu_listesi_kesin_gorunur(piyasa, tmp_path, an):
    f = tmp_path / "siralama_defteri.csv"
    oz, kap = _ozellik_kapanis(piyasa, "2026-12-31")
    G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-31"), f, yazdir=lambda *_: None)
    defter = pd.read_csv(f, dtype={"veri_gunu": str, "sembol": str}, encoding="utf-8-sig")
    g = DG.gecerli_liste(pd.Timestamp(an), {"son": {"tarih": "2026-12-30", "liste": []}}, defter)
    assert g["kesin"] and g["tarih"] == pd.Timestamp("2026-12-31") and len(g["liste"]) == 5
    assert g["degisim"] == pd.Timestamp("2027-01-29")


def test_31_aralik_kayit_yokken_onizleme(tmp_path):
    kayit = {"ilk_n": 5, "son": {"tarih": "2026-12-31", "liste": [{"sembol": f"H{i}.IS", "puan": 1} for i in range(5)]}}
    g = DG.gecerli_liste(pd.Timestamp("2026-12-31 15:00"), kayit, None)
    assert not g["kesin"] and g["degisim"] == pd.Timestamp("2026-12-31")


@pytest.fixture
def _panel_geri_al():
    """AppTest betikleri panel modülünü yerinde değiştirir; test bitince eski hâline döner."""
    import yatirim_paneli as P
    eski = {ad: getattr(P, ad) for ad in ("_bugun", "_siralama_defteri", "a3_fiyat_gecmisi")}
    eski_takip = P._dg.takip_oku
    eski_aksam = (P._aksam.durum_oku, P._aksam.istanbul_simdi)
    yield
    for ad, v in eski.items():
        setattr(P, ad, v)
    P._dg.takip_oku = eski_takip
    P._aksam.durum_oku, P._aksam.istanbul_simdi = eski_aksam


def _ekran(defter_yolu, an):
    import pandas as pd

    import yatirim_paneli as P
    P._bugun = lambda: pd.Timestamp(an)
    P._siralama_defteri = lambda: pd.read_csv(defter_yolu, dtype={"veri_gunu": str, "sembol": str}, encoding="utf-8-sig")
    P._dg.takip_oku = lambda: pd.DataFrame(columns=P._dg.TAKIP_KOLON)
    idx = pd.bdate_range("2026-12-01", "2026-12-31")
    P.a3_fiyat_gecmisi = lambda s, p: pd.DataFrame({x: 100.0 for x in s}, index=idx)
    P.ay_sonu_goster()


@pytest.mark.parametrize("an", ["2026-12-31 20:15", "2027-01-04 20:00"])
def test_panel_ay_sonu_ekrani_kesin_der(piyasa, tmp_path, an, _panel_geri_al):
    """Sitedeki Araçlar → Ay sonu ekranı: deftere 31.12 kaydı girince 'Bu ayın listesi kesin' yazar."""
    from streamlit.testing.v1 import AppTest
    f = tmp_path / "siralama_defteri.csv"
    oz, kap = _ozellik_kapanis(piyasa, "2026-12-31")
    G.ay_sonlarini_yaz(oz, kap, pd.Timestamp("2026-12-31"), f, yazdir=lambda *_: None)
    at = AppTest.from_function(_ekran, args=(str(f), an), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    metin = " ".join(x.value for x in at.success)
    assert "Bu ayın listesi kesin: 31.12.2026" in metin and "29.01.2027" in metin
    assert not any("önizleme" in x.value for x in at.info)
    tablo = at.dataframe[0].value
    assert set(tablo["Hisse"]) == {s.replace(".IS", "") for s in pd.read_csv(f, encoding="utf-8-sig")["sembol"]}


# ---------------------------------------------------------------- hedef akşam ve uyarı
@pytest.mark.parametrize("an,beklenen", [
    ("2026-12-15 19:00", "2026-12-15 19:00"),
    ("2026-12-15 18:59", "2026-12-14 19:00"),
    ("2026-12-19 11:00", "2026-12-18 19:00"),     # Cumartesi → Cuma
    ("2026-12-21 09:00", "2026-12-18 19:00"),     # Pazartesi sabah → Cuma
    ("2027-01-01 20:00", "2027-01-01 19:00"),     # tatil de iş günü sayılır (görev çalışır, veri 31.12'de kalır)
])
def test_hedef_slot(an, beklenen):
    assert f"{A.hedef_slot(datetime.fromisoformat(an)):%Y-%m-%d %H:%M}" == beklenen


def _durum(slot, vg="2026-12-15", **k):
    return {"slot": slot, "son_basari": slot[:11] + "19:05", "veri_gunu": vg, **k}


def test_uyari_guncelken_yok_gerideyken_son_kayit_tarihi():
    d = _durum("2026-12-15 19:00")
    assert A.aksam_uyarisi(datetime(2026, 12, 15, 21, 0), d) is None
    assert A.aksam_uyarisi(datetime(2026, 12, 16, 21, 59), d) is None      # 16.12 19:00 için 3 saat yeniden deneme payı
    u = A.aksam_uyarisi(datetime(2026, 12, 16, 22, 1), d)
    assert u.startswith("Akşam defteri güncel değil · son kayıt: 15.12.2026")
    d2 = dict(d, son_hata="veri alınamadı: 3/41 sembol işlendi", son_hata_zaman="2026-12-16 21:00")
    assert "Son deneme 16.12 21:00: veri alınamadı" in A.aksam_uyarisi(datetime(2026, 12, 17, 9, 0), d2)
    assert A.aksam_uyarisi(datetime(2026, 12, 19, 12, 0), _durum("2026-12-18 19:00", "2026-12-18")) is None   # hafta sonu
    assert A.aksam_uyarisi(datetime(2026, 12, 16, 23, 0), {}) is None                  # dosya yoksa sessiz


def test_bist50_hatirlatma(tmp_path):
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"gecerlilik_son": "2026-12-31"}), encoding="utf-8")
    assert A.bist50_hatirlatma(datetime(2026, 12, 31).date(), f) is None
    h = A.bist50_hatirlatma(datetime(2027, 1, 4).date(), f)
    assert "31.12.2026" in h and "python -m tarayici --liste" in h


# ---------------------------------------------------------------- çalıştırıcı
def _ozet(son_gun="2026-12-15", veri_yok=(), tarayici=True, ay_sonu=()):
    return {"toplam": 41, "veri_yok": list(veri_yok), "son_gun": son_gun, "ay_sonu": list(ay_sonu), "tarayici": tarayici}


def test_calistir_ayni_aksami_iki_kez_calistirmaz(tmp_path):
    d, k, cagri = tmp_path / "durum.json", tmp_path / "kilit", []
    def main():
        cagri.append(1)
        return _ozet()
    an = datetime(2026, 12, 15, 19, 0, 30)
    assert A.calistir(an, defter_main=main, durum_dosya=d, kilit=k, otomatik=False, yazdir=lambda *_: None) == "basarili"
    for saat in (20, 21, 23):
        assert A.calistir(an.replace(hour=saat), defter_main=main, durum_dosya=d, kilit=k, otomatik=False,
                          yazdir=lambda *_: None) == "zaten"
    assert A.calistir(datetime(2026, 12, 16, 8, 0), defter_main=main, durum_dosya=d, kilit=k, otomatik=False,
                      yazdir=lambda *_: None) == "zaten"
    assert len(cagri) == 1 and not k.exists()
    assert json.loads(d.read_text(encoding="utf-8"))["slot"] == "2026-12-15 19:00"


def test_calistir_hata_ve_kesinti_sonra_tamamlanir(tmp_path):
    d, k = tmp_path / "durum.json", tmp_path / "kilit"
    q = lambda *_: None  # noqa: E731
    an = datetime(2026, 12, 15, 19, 0)
    with pytest.raises(KeyboardInterrupt):                     # 15.12'deki gibi ^C
        A.calistir(an, defter_main=lambda: (_ for _ in ()).throw(KeyboardInterrupt()), durum_dosya=d, kilit=k,
                   otomatik=False, yazdir=q)
    z = json.loads(d.read_text(encoding="utf-8"))
    assert "kesildi" in z["son_hata"] and z["deneme"] == 1 and not k.exists()
    assert A.calistir(an.replace(hour=20), defter_main=lambda: _ozet(veri_yok=range(10)), durum_dosya=d, kilit=k,
                      otomatik=False, yazdir=q) == "hata"       # internet yok: 31/41 < %90
    assert A.calistir(an.replace(hour=21), defter_main=lambda: _ozet(tarayici=False), durum_dosya=d, kilit=k,
                      otomatik=False, yazdir=q) == "hata"
    z = json.loads(d.read_text(encoding="utf-8"))
    assert z["deneme"] == 3 and "tarayıcı" in z["son_hata"] and "slot" not in z
    assert "son kayıt: yok" in A.aksam_uyarisi(datetime(2026, 12, 15, 22, 30), z)   # hiç başarılı çalışma yok
    assert A.calistir(an.replace(hour=22), defter_main=_ozet, durum_dosya=d, kilit=k, otomatik=False, yazdir=q) == "basarili"
    z = json.loads(d.read_text(encoding="utf-8"))
    assert z["slot"] == "2026-12-15 19:00" and z["son_hata"] is None and z["deneme"] == 0


def test_bilgisayar_kapaliydi_pazartesi_sabahi_cuma_tamamlanir(tmp_path):
    d, k, q = tmp_path / "durum.json", tmp_path / "kilit", (lambda *_: None)
    A.durum_yaz(_durum("2026-12-17 19:00", "2026-12-17"), d)       # Perşembe tamam, Cuma bilgisayar kapalı
    assert "son kayıt: 17.12.2026" in A.aksam_uyarisi(datetime(2026, 12, 21, 9, 0), A.durum_oku(d))
    assert A.calistir(datetime(2026, 12, 21, 9, 5), defter_main=lambda: _ozet("2026-12-18"), durum_dosya=d, kilit=k,
                      otomatik=False, yazdir=q) == "basarili"
    assert A.aksam_uyarisi(datetime(2026, 12, 21, 9, 6), A.durum_oku(d)) is None
    assert A.calistir(datetime(2026, 12, 21, 19, 0), defter_main=lambda: _ozet("2026-12-21"), durum_dosya=d, kilit=k,
                      otomatik=False, yazdir=q) == "basarili"         # Pazartesi akşamı yine çalışır


def test_kilit_ikinci_kopyayi_durdurur_eski_kilidi_kaldirir(tmp_path):
    k = tmp_path / "kilit"
    an = datetime(2026, 12, 15, 19, 0)
    assert A.kilit_al(k, an) and not A.kilit_al(k, an.replace(minute=30))
    assert A.calistir(an.replace(minute=30), defter_main=_ozet, durum_dosya=tmp_path / "d.json", kilit=k, otomatik=False,
                      yazdir=lambda *_: None) == "kilitli"
    assert A.kilit_al(k, an.replace(hour=21))                       # 2 saatlik kilit kesilmiş çalışmadan kalmıştır
    A.kilit_birak(k)
    assert not k.exists()


def test_otomatik_gonderim_varsayilan_kapali(tmp_path):
    assert A.otomatik_gonder_acik(tmp_path / "yok.json") is False
    cagri = []
    A.calistir(datetime(2026, 12, 15, 19, 0), defter_main=_ozet, durum_dosya=tmp_path / "d.json", kilit=tmp_path / "k",
               gonder_fn=lambda **kw: cagri.append(kw) or (True, ""), otomatik=False, yazdir=lambda *_: None)
    assert cagri == []
    A.otomatik_gonder_ayarla(True, tmp_path / "ayar.json")
    assert A.otomatik_gonder_acik(tmp_path / "ayar.json") is True


# ---------------------------------------------------------------- GitHub'a gönderim (yerel sahte uzak depo)
def _g(cwd, *a):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


@pytest.fixture
def depo(tmp_path):
    if not shutil.which("git"):
        pytest.skip("git yok")
    uzak, yerel = tmp_path / "uzak.git", tmp_path / "yerel"
    _g(tmp_path, "init", "--bare", "-b", "main", str(uzak))
    _g(tmp_path, "clone", str(uzak), str(yerel))
    for a in (("config", "user.email", "t@t"), ("config", "user.name", "t"), ("symbolic-ref", "HEAD", "refs/heads/main")):
        _g(yerel, *a)
    (yerel / ".gitignore").write_text("takip.csv\nportfoy*.csv\ntahmin_defteri.csv\n", encoding="utf-8")
    (yerel / "olcum" / "sonuclar").mkdir(parents=True)
    (yerel / "olcum" / "sonuclar" / "siralama.json").write_text("{}", encoding="utf-8")
    (yerel / "kod.py").write_text("x = 1\n", encoding="utf-8")
    _g(yerel, "add", ".")
    _g(yerel, "commit", "-m", "ilk")
    _g(yerel, "push", "-u", "origin", "main")
    return uzak, yerel


def test_gonder_yalnizca_listedeki_dosyalar_gider(depo):
    uzak, yerel = depo
    git = lambda a: A._git(a, yerel)  # noqa: E731
    (yerel / "takip.csv").write_text("tarih,sembol,adet\n2026-12-01,THYAO.IS,10\n", encoding="utf-8")
    (yerel / "portfoy.csv").write_text("gizli\n", encoding="utf-8")
    (yerel / "kod.py").write_text("x = 2  # kaydedilmemiş kod değişikliği\n", encoding="utf-8")
    (yerel / "baska.txt").write_text("izlenmeyen dosya\n", encoding="utf-8")
    _g(yerel, "add", "baska.txt")                                   # başka bir şey hazırlanmış (staged) olsa bile
    (yerel / "siralama_defteri.csv").write_text("veri_gunu,sira,sembol,puan,fiyat,kayit\n2026-12-31,1,A.IS,80,1,x\n",
                                                encoding="utf-8-sig")
    (yerel / "olcum" / "sonuclar" / "siralama.json").write_text('{"son": 1}', encoding="utf-8")
    A.durum_yaz(_durum("2026-12-31 19:00", "2026-12-31"), yerel / "olcum" / "sonuclar" / "aksam_durum.json")
    import bugun
    bugun.ozet_yaz({"veri_gunu": "2026-12-31", "yazildi": "2026-12-31 19:20", "n_liste": 50, "n_uygun": 0, "n_bekle": 3,
                    "n_uzak": 47, "n_veri_yok": 0, "uygun": [], "liste_eski": False,
                    "piyasa": {"durum": "kirmizi", "endeks": 10700.0, "sma50": 11300.0, "sma200": 13200.0}},
                   yerel / "olcum" / "sonuclar" / "tarama_ozeti.json")
    import al_sinyali
    al_sinyali.yaz({"veri_gunu": "2026-12-31", "rejim": "negatif", "endeks": 10700.0, "sma200": 13200.0, "n_hisse": 50,
                    "sinyal": [], "yakin": [], "yazildi": "2026-12-31 19:20", "canli": {}},
                   yerel / "olcum" / "sonuclar" / "al_listesi.json")
    import motor_liste                                              # BIST 50 kararları da siteye gider (GOREV_10 / DUZELTME F1)
    motor_liste.yaz({"surum": motor_liste.SURUM, "veri_gunu": "2026-12-31", "yazildi": "2026-12-31 19:20", "isik": "kirmizi",
                     "kararlar": [{"sembol": "THYAO.IS", "gun": "2026-12-31", "fiyat": 300.0, "hisse": "ORTA", "giris": "UZAK DUR",
                                   "sart": 1, "kanit": "ölçülmedi", "iptal": 290.0, "alim": []}]}, yerel / "olcum" / "sonuclar" / "motor_kararlari.json")
    (yerel / "olcum" / "sonuclar" / "kurum_liste.json").write_text(json.dumps(_teknik_liste()), encoding="utf-8")   # Teknik listesi (23.12.2026)
    for ad, icerik in _temel_dosyalar().items():                     # Şirketler sayfasının verisi (26.12.2026)
        (yerel / "olcum" / "sonuclar" / ad).write_text(json.dumps(icerik), encoding="utf-8")
    shutil.copy(A.KOK / "bist50.json", yerel / "bist50.json")        # çeyrek başında değişen liste (28.12.2026)
    ok, m = A.gonder(yerel, git=git, dene=True)
    assert ok and "siralama_defteri.csv" in m and "tarama_ozeti.json" in m and "takip" not in m
    assert _g(yerel, "rev-parse", "HEAD") == _g(uzak, "rev-parse", "main")   # dene: hiçbir şey değişmedi
    ok, m = A.gonder(yerel, git=git, mesaj="Akşam defteri 31.12.2026 (otomatik)")
    assert ok, m
    giden = set(_g(uzak, "show", "--name-only", "--format=", "main").splitlines())
    assert giden == set(A.GONDERILECEK)
    agac = set(_g(uzak, "ls-tree", "-r", "--name-only", "main").splitlines())
    assert not agac & {"takip.csv", "portfoy.csv", "baska.txt"} and _g(uzak, "show", "main:kod.py") == "x = 1"
    assert "baska.txt" in _g(yerel, "diff", "--cached", "--name-only")        # kullanıcının hazırladığı yerinde kaldı
    ok, m = A.gonder(yerel, git=git)
    assert not ok and "değişiklik yok" in m


def test_gonder_gonderilmemis_kod_commit_varsa_gondermez(depo):
    uzak, yerel = depo
    git = lambda a: A._git(a, yerel)  # noqa: E731
    (yerel / "kod.py").write_text("x = 3\n", encoding="utf-8")
    _g(yerel, "commit", "-am", "kod")
    (yerel / "siralama_defteri.csv").write_text("veri_gunu,sira,sembol,puan,fiyat,kayit\n", encoding="utf-8-sig")
    ok, m = A.gonder(yerel, git=git)
    assert not ok and "gönderilmemiş 1 commit" in m
    assert _g(uzak, "rev-parse", "main") != _g(yerel, "rev-parse", "HEAD")


def test_gonder_onceki_gonderilemeyen_defter_commiti_sonra_gider(depo):
    uzak, yerel = depo
    git = lambda a: A._git(a, yerel)  # noqa: E731
    (yerel / "siralama_defteri.csv").write_text("veri_gunu,sira,sembol,puan,fiyat,kayit\n", encoding="utf-8-sig")
    _g(yerel, "add", "siralama_defteri.csv")
    _g(yerel, "commit", "-m", "Akşam defteri (otomatik)")           # gönderim o gün başarısız olmuştu
    ok, m = A.gonder(yerel, git=git)
    assert ok, m
    assert _g(uzak, "rev-parse", "main") == _g(yerel, "rev-parse", "HEAD")


def test_kisisel_veri_denetimi(tmp_path):
    (tmp_path / "siralama_defteri.csv").write_text("veri_gunu,sira,sembol,puan,fiyat,adet,maliyet\n", encoding="utf-8-sig")
    s = A.kisisel_veri_denetimi(tmp_path)
    assert s and "adet" in s[0]
    assert A.kisisel_veri_denetimi(tmp_path, ("takip.csv",))[0].startswith("takip.csv")
    assert not any(any(y in d for y in A.ASLA) for d in A.GONDERILECEK)


def _teknik_liste():
    return {"tarih": "2026-12-31", "yazildi": "2026-12-31 19:20", "denetim": {"hisse": 1, "iddia": 20, "sorun": []},
            "kararlar": [{"sembol": "THYAO.IS", "fiyat": 300.0, "etiket": "BEKLE", "neden": "x", "kosul": None, "yon": None,
                          "tetik": None, "hedef": None, "iptal": None, "uygun": False, "ara": False, "dar": False}]}


def test_teknik_listesi_yalniz_piyasa_verisiyle_gider(tmp_path):
    """Sitedeki Bugün sayfası kurum_liste.json'ı okur; gönderilmezse eski günde kalır. Fazla alan girerse gönderim durur."""
    from kurum import liste
    assert "olcum/sonuclar/kurum_liste.json" in A.GONDERILECEK
    f = tmp_path / "olcum" / "sonuclar" / "kurum_liste.json"
    f.parent.mkdir(parents=True)

    def dene(degistir):
        d = _teknik_liste()
        degistir(d)
        f.write_text(json.dumps(d), encoding="utf-8")
        return A.kisisel_veri_denetimi(tmp_path)
    assert dene(lambda d: None) == []
    assert dene(lambda d: d.update(denetim={"hata": "ValueError"})) == []
    assert "adet" in dene(lambda d: d.update(adet=10))[0]
    for boz in (lambda d: d["kararlar"][0].update(maliyet=290.0), lambda d: d["kararlar"][0].update(sembol="AAPL"),
                lambda d: d["kararlar"][0].update(etiket="KESİN AL"), lambda d: d["denetim"].update(portfoy=1),
                lambda d: d["denetim"].update(sorun=[{"sembol": "THYAO.IS", "ne": "x", "lot": 5}])):
        assert len(dene(boz)) == 1 and dene(boz)[0].startswith("kurum_liste.json: ")
    f.write_text("{bozuk", encoding="utf-8")
    assert A.kisisel_veri_denetimi(tmp_path) == ["kurum_liste.json: okunamadı"]
    if liste.oku():                                                           # gerçek dosya da denetimden geçer
        assert liste.denetle(liste.oku()) == []


def _temel_dosyalar():
    s = {"tur": "sanayi", "donem": [2026, 9], "endeksli": True, "fiyat": 300.0, "net": 5, "net_yillar": {"2025": 4}, "ad": "Türk Hava Yolları"}
    return {"temel_evren.json": {"cekim": "2026-12-31", "kaynak": "x", "eksik": ["ISFIN.IS:tablo yok"], "sirket": {"THYAO.IS": s}},
            "temel_evren_abd.json": {"cekim": "2026-12-31", "kaynak": "x", "sirket": {"BRK-B": dict(s, ceyrek="2026-09-30")}},
            "temel_sektor.json": {"cekim": "2026-12-31", "kaynak": "x", "kol": {"THYAO.IS": "Airlines"}},
            "temel_tablo.json": {"THYAO.IS": {"kod": "THYAO", "tur": "sanayi", "son": "2026-09", "cekim": "2026-12-31", "para": "TRY", "kaynak": "x",
                                              "donem": {"2026-09": {"net": 5, "satis": 90}}}},
            "tufe.json": {"kaynak": "x", "adres": "x", "cekim": "2026-12-31", "aylar": {"2026-11": [31.1, 0.9]}},
            "banka_oran.json": {"cekim": "2026-12-31", "kaynak": "x", "donem": [2026, 9], "sektor": {"syr": 0.15}, "banka": {"GARAN.IS": {"syr": 0.16, "tga": 0.03}}},
            "takvim.json": {"cekim": "2026-12-31", "kaynak": "x", "ppk": ["2027-01-21"], "fed": [], "faiz": [["2026-10-23", 36.0]], "tufe": [["2027-01-04", "Aralık 2026"]]},
            "holding_nad.json": {"cekim": "2026-12-31", "SAHOL": {"tarih": "2026-11-30", "kaynak": "x", "pay": {"AKBNK": 0.4}, "diger": 1.0, "nakit": 2.0, "nad": 3.0}}}


def test_sirketler_sayfasinin_verisi_yalniz_sirket_bilgisiyle_gider(tmp_path):
    """Gönderilmezse sitedeki şirket listesi son elle gönderimde donar. Fazla alan, yabancı sembol ya da yarım dosya gönderimi durdurur."""
    from bilanco import denetim
    k = tmp_path / "olcum" / "sonuclar"
    k.mkdir(parents=True)

    def dene(ad=None, degistir=None):
        for a, d in _temel_dosyalar().items():
            if a == ad:
                degistir(d)
            (k / a).write_text(json.dumps(d), encoding="utf-8")
        return A.kisisel_veri_denetimi(tmp_path)
    assert dene() == []
    assert {f"olcum/sonuclar/{a}" for a in denetim.DOSYALAR} <= set(A.GONDERILECEK)
    E, U, S, T, F, O, H, TK = denetim.DOSYALAR
    for ad, boz in ((TK, lambda d: d.update(adet=1)), (TK, lambda d: d["ppk"].append("yarın")), (TK, lambda d: d["tufe"].append(["2027-02-03", "C:/x"])), (E, lambda d: d.update(portfoy=1)), (E, lambda d: d["sirket"]["THYAO.IS"].update(adet=10)), (E, lambda d: d["sirket"]["THYAO.IS"].update(net="not")),
                    (E, lambda d: d["sirket"].update({"Ayşe": {}})), (E, lambda d: d.update(eksik=["C:/Users/x"])), (U, lambda d: d["sirket"]["BRK-B"].update(maliyet=1)),
                    (U, lambda d: d["sirket"].update({"THYAO.IS": {}})), (S, lambda d: d["kol"].update({"THYAO.IS": {"adet": 1}})), (S, lambda d: d.update(adet=1)),
                    (T, lambda d: d["THYAO.IS"].update(adet=1)), (T, lambda d: d["THYAO.IS"]["donem"]["2026-09"].update(maliyetim=1)), (T, lambda d: d.update(portfoy={})),
                    (F, lambda d: d.update(sermayem=1)), (F, lambda d: d["aylar"].update(x=[1, 2])), (F, lambda d: d.pop("aylar")), (O, lambda d: d["banka"]["GARAN.IS"].update(adet=1)), (O, lambda d: d.update(maliyet=1)),
                    (H, lambda d: d["SAHOL"].update(adet=1)), (H, lambda d: d["SAHOL"]["pay"].update(AKBNK="x")), (H, lambda d: d.update(portfoy={}))):
        s = dene(ad, boz)
        assert len(s) == 1 and s[0].startswith(f"{ad}: "), (ad, s)
    dene()
    (k / E).write_text('{"sirket": {', encoding="utf-8")                      # yazılırken kesilmiş dosya
    assert A.kisisel_veri_denetimi(tmp_path) == [f"{E}: okunamadı"]
    for ad in denetim.DOSYALAR:                                               # gerçek dosyalar da denetimden geçer
        yol = A.KOK / "olcum" / "sonuclar" / ad
        assert yol.exists() and denetim.dosya_denetle(yol) == [], ad


def test_gercek_gitignore_kisisel_kayitlari_gizler_defteri_birakir():
    """Projenin .gitignore'u: portföy, takip, işlem kayıtları gizli; sıralama defteri ve durum dosyası depoya girebilir."""
    from pathlib import Path
    kok = Path(A.KOK)
    if not (kok / ".git").exists() or not shutil.which("git"):
        pytest.skip("git deposu yok")
    gizli = ["portfoy.csv", "takip.csv", "islem_gunlugu.csv", "sanal_islemler.csv", "gercek_islemler.csv",
             "analist_cagrilari.csv", "trader_ayar.json", "tahmin_defteri.csv", "aksam_ayar.json", "olcum/aksam.kilit",
             ".streamlit/secrets.toml"]
    for d in gizli:
        assert subprocess.run(["git", "check-ignore", "-q", d], cwd=kok).returncode == 0, d
    for d in A.GONDERILECEK:
        assert subprocess.run(["git", "check-ignore", "-q", d], cwd=kok).returncode == 1, d


def _uyari_ekrani(durum, an):
    from datetime import datetime

    import yatirim_paneli as P
    P._aksam.durum_oku = lambda *a, **k: durum
    P._aksam.istanbul_simdi = lambda: datetime.fromisoformat(an)
    P.aksam_uyarisi_goster()


@pytest.mark.parametrize("an,uyari", [("2026-12-16 21:00", False), ("2026-12-17 10:00", True)])
def test_panel_son_kayit_uyarisi(an, uyari, _panel_geri_al):
    from streamlit.testing.v1 import AppTest
    d = dict(_durum("2026-12-15 19:00"), son_hata="veri alınamadı: 2/41 sembol işlendi", son_hata_zaman="2026-12-16 23:00")
    at = AppTest.from_function(_uyari_ekrani, args=(d, an), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    w = [x.value for x in at.warning]
    if uyari:
        assert len(w) == 1 and "son kayıt: 15.12.2026" in w[0] and "Son deneme 16.12 23:00" in w[0]
    else:
        assert w == []

def test_internet_gelene_kadar_beklenir_gelmezse_neden_acik_yazilir(tmp_path, monkeypatch):
    """28.12.2026 19.20: bilgisayar yeni açılmıştı, internet yoktu; görev 'NoneType' hatasıyla çöküyordu."""
    n, uyku = iter([False, False, True]), []
    assert A.ag_bekle(60, 10, lambda: next(n), uyku.append) and uyku == [10, 10]
    assert not A.ag_bekle(30, 10, lambda: False, uyku.append) and len(uyku) == 5
    monkeypatch.setattr(A, "ag_bekle", lambda: False)
    d = tmp_path / "d.json"
    assert A.calistir(datetime(2026, 12, 28, 19, 20), durum_dosya=d, kilit=tmp_path / "k", otomatik=False, yazdir=lambda *_: None) == "hata"
    assert A.durum_oku(d)["son_hata"] == "internet yok, fiyat kaynağına ulaşılamadı"


def test_bozuk_bist50_listesi_gonderimi_durdurur(tmp_path):
    j = json.loads((A.KOK / "bist50.json").read_text(encoding="utf-8"))
    (tmp_path / "bist50.json").write_text(json.dumps(j), encoding="utf-8")
    assert not [s for s in A.kisisel_veri_denetimi(tmp_path) if "bist50" in s]
    (tmp_path / "bist50.json").write_text(json.dumps({**j, "adet_lot": 5}), encoding="utf-8")
    assert [s for s in A.kisisel_veri_denetimi(tmp_path) if "bist50" in s]
