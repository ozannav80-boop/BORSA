"""Bugün açılış sayfası: akşam özeti (yalnız piyasa verisi), eskilik, durum cümlesi, aylık ilk-5 ve ekran (AppTest).

Durumlar: dosya yok, eski kayıt, uygun hisse yok, kırmızı piyasa, 3'ten fazla uygun hisse, resmî tatil (eski sayılmaz).
"""
import json
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

import bugun as BG
import tarayici as TR
from olcum import aksam_gorevi as A

LISTE = {"THYAO.IS", "ASELS.IS", "TUPRS.IS", "GARAN.IS", "BIMAS.IS"}


def _xu(n=260, son=10700.0):
    idx = pd.bdate_range(end="2026-12-16", periods=n)
    return pd.DataFrame({"Close": [son] * n, "Open": [son] * n}, index=idx)


def _r(durum="kirmizi", uygun=0, bekle=7, tarih="2026-12-16"):
    """tarayici.tam_tarama sonucunun taklidi (Decimal fiyatlar, neden/koşul metinleriyle)."""
    sem = sorted(LISTE)
    uy = [{"sembol": sem[i % len(sem)], "kaynak": "K1", "giris": Decimal("312.5"), "stop": Decimal("305"),
           "tp1": Decimal("330"), "rr": Decimal("2.33"), "fiyat": 312.4, "neden": "metin", "kosul": "", "atr": 5.0}
          for i in range(uygun)]
    be = [{"sembol": "GARAN.IS", "kosul": "banda gelirse", "neden": "x"} for _ in range(bekle)]
    return {"tarih": pd.Timestamp(tarih), "piyasa": {"durum": durum, "sma200": 13208.8, "metin": "m", "aciklama": "a"},
            "uygun": uy, "bekle": be, "uzak": [{}] * (50 - uygun - bekle), "hatalar": {}, "n_liste": 50,
            "liste_eski": False, "xu": _xu()}


def _durum(slot, veri_gunu=None):
    return {"slot": slot, "son_basari": slot, "veri_gunu": veri_gunu or slot[:10], "islenen": 41, "toplam": 41}


# ---------------------------------------------------------------- özet: yalnız piyasa verisi
def test_ozet_yalniz_izinli_alanlar_ve_en_cok_3_hisse():
    oz = BG.ozet_olustur(_r("yesil", uygun=5, bekle=2), datetime(2026, 12, 16, 19, 30))
    assert set(oz) <= BG.OZET_ANAHTAR and set(oz["piyasa"]) <= BG.PIYASA_ANAHTAR
    assert oz["n_uygun"] == 5 and len(oz["uygun"]) == 3 and oz["n_bekle"] == 2
    assert all(set(z) <= BG.UYGUN_ANAHTAR for z in oz["uygun"])          # neden / koşul / fiyat yazılmaz
    assert oz["uygun"][0]["giris"] == 312.5 and oz["uygun"][0]["rr"] == 2.33
    assert oz["piyasa"]["endeks"] == 10700.0 and oz["piyasa"]["sma50"] == 10700.0
    json.dumps(oz)                                                        # Decimal kalmadı
    assert BG.denetle(oz, LISTE) == []


@pytest.mark.parametrize("bozuk,ne", [
    (lambda o: o.update(portfoy=[1]), "beklenmeyen alan"),
    (lambda o: o["uygun"][0].update(neden="ad soyad"), "beklenmeyen alan"),
    (lambda o: o["uygun"][0].update(sembol="KISISEL"), "olmayan sembol"),
    (lambda o: o["piyasa"].update(kullanici="x"), "piyasa: beklenmeyen"),
    (lambda o: o["uygun"].append(dict(o["uygun"][0])), "en çok 3"),
    (lambda o: o["uygun"][0].update(giris="312,5"), "sayı olmayan"),
    (lambda o: o["piyasa"].update(durum="mor"), "bilinmeyen durum"),
    (lambda o: o.update(n_uygun="2"), "tam sayı değil"),
])
def test_denetim_bozuk_ozeti_yakalar(bozuk, ne):
    oz = BG.ozet_olustur(_r("yesil", uygun=3), datetime(2026, 12, 16, 19, 30))
    bozuk(oz)
    assert any(ne in s for s in BG.denetle(oz, LISTE))
    with pytest.raises(ValueError):
        BG.ozet_yaz(oz, Path("yazilmamali.json"))
    assert not Path("yazilmamali.json").exists()


def test_yaz_oku_ve_dosya_yok(tmp_path):
    f = tmp_path / "tarama_ozeti.json"
    assert BG.ozet_oku(f) is None                                         # dosya yok
    oz = BG.ozet_olustur(_r(), datetime(2026, 12, 16, 19, 30))
    BG.ozet_yaz(oz, f)
    assert BG.ozet_oku(f) == oz and not f.with_suffix(".tmp").exists()
    f.write_text("{bozuk", encoding="utf-8")
    assert BG.ozet_oku(f) is None                                         # bozuk dosya: yanlış bilgi gösterilmez


def test_aksam_calis_ozeti_yazar(tmp_path, monkeypatch):
    monkeypatch.setattr(BG, "OZET", tmp_path / "tarama_ozeti.json")
    monkeypatch.setattr(TR, "tam_tarama", lambda **k: dict(_r(), ozet="50 hisseden hiçbiri uygun değil, 7'si beklemede.",
                                                            veri={}))
    monkeypatch.setattr(TR, "defter_satirlari", lambda r: [])
    monkeypatch.setattr(TR, "deftere_yaz", lambda *a, **k: 0)
    monkeypatch.setattr(TR, "puanla", lambda *a, **k: {})
    monkeypatch.setattr(TR, "canli_json_yaz", lambda *a, **k: None)
    TR.aksam_calis(datetime(2026, 12, 16, 19, 20), yazdir=lambda *_: None)
    oz = json.loads((tmp_path / "tarama_ozeti.json").read_text(encoding="utf-8"))
    assert oz["veri_gunu"] == "2026-12-16" and oz["piyasa"]["durum"] == "kirmizi" and oz["yazildi"] == "2026-12-16 19:20"


# ---------------------------------------------------------------- gönderim ve kişisel veri denetimi
def test_gonderim_listesinde_ve_denetimde(tmp_path):
    assert "olcum/sonuclar/tarama_ozeti.json" in A.GONDERILECEK
    f = tmp_path / "olcum" / "sonuclar" / "tarama_ozeti.json"
    f.parent.mkdir(parents=True)
    oz = BG.ozet_olustur(_r("yesil", uygun=1), datetime(2026, 12, 16, 19, 30))
    oz["uygun"][0]["sembol"] = "THYAO.IS"
    f.write_text(json.dumps(oz), encoding="utf-8")
    assert A.kisisel_veri_denetimi(tmp_path) == []
    oz["portfoy"] = {"THYAO.IS": 100}
    f.write_text(json.dumps(oz), encoding="utf-8")
    assert any("tarama_ozeti.json" in s and "portfoy" in s for s in A.kisisel_veri_denetimi(tmp_path))
    f.write_text("bozuk", encoding="utf-8")
    assert A.kisisel_veri_denetimi(tmp_path) == ["tarama_ozeti.json: okunamadı"]


def test_gercek_ozet_dosyasi_denetimden_gecer():
    if not BG.OZET.exists():
        pytest.skip("tarama özeti henüz yazılmadı")
    assert BG.denetle(json.loads(BG.OZET.read_text(encoding="utf-8"))) == []


# ---------------------------------------------------------------- görünüm: cümle, eskilik
def _oz(durum="kirmizi", veri_gunu="2026-12-16", uygun=0):
    oz = BG.ozet_olustur(_r(durum, uygun=uygun, tarih=veri_gunu), datetime(2026, 12, 16, 19, 30))
    return oz


def test_kirmizi_piyasa_uygun_yok():
    g = BG.gorunum(_oz("kirmizi"), datetime(2026, 12, 16, 21, 0), _durum("2026-12-16 19:00"))
    assert g["cumle"] == "Borsanın uzun vadeli yönü aşağı."
    assert g["uygun_yok"] == "Bugün uygun hisse yok, beklemek de bir karardır."
    assert g["renk"] == "red" and not g["eski"] and "13.209" in g["anlam"]
    assert g["sayim"] == "50 hisseden hiçbiri uygun değil, 7'si beklemede."


def test_dosya_yok_gorunumu():
    g = BG.gorunum(None, datetime(2026, 12, 16, 21, 0))
    assert not g["var"] and g["cumle"] == BG.KAYIT_YOK_CUMLE and g["uygun"] == [] and BG.eski_uyarisi(g) is None


@pytest.mark.parametrize("veri_gunu,an,durum,durum_gunu,eski", [
    ("2026-12-16", "2026-12-16 21:00", "2026-12-16 19:00", None, False),
    ("2026-12-15", "2026-12-16 19:30", "2026-12-15 19:00", None, False),  # akşam görevi daha bitmedi: dünkü kayıt en yenisi
    ("2026-12-15", "2026-12-16 21:00", "2026-12-15 19:00", None, True),   # bugünkü kayıt bekleniyordu
    ("2026-12-11", "2026-12-16 21:00", None, None, True),                 # durum dosyası yok: yalnız tarihe bakılır
    ("2026-12-18", "2026-12-20 12:00", "2026-12-18 19:00", None, False),  # Pazar: Cuma kaydı güncel
    ("2026-12-31", "2027-01-01 21:00", "2027-01-01 19:00", "2026-12-31", False),  # resmî tatil: görev çalıştı, yeni mum yok
    ("2026-12-11", "2026-12-16 21:00", "2026-12-16 19:00", None, True),   # görev bugünü yazdı ama özet eski kaldı
    ("2026-12-11", "2026-12-16 19:50", "2026-12-16 19:00", None, True),   # 20:00'dan önce de: görev bugünü yazdıysa
])
def test_eskilik(veri_gunu, an, durum, durum_gunu, eski):
    g = BG.gorunum(_oz(veri_gunu=veri_gunu), datetime.fromisoformat(an), _durum(durum, durum_gunu) if durum else None)
    assert g["eski"] is eski
    assert (BG.eski_uyarisi(g) is not None) is eski


def test_eski_uyarisi_gorevin_yazdigi_gunu_bekler():
    g = BG.gorunum(_oz(veri_gunu="2026-12-11"), datetime(2026, 12, 16, 19, 50), _durum("2026-12-16 19:00"))
    assert "16.12.2026 kapanışı bekleniyordu" in BG.eski_uyarisi(g)


def test_eski_uyarisi_tarihi_ve_son_hatayi_soyler():
    g = BG.gorunum(_oz(veri_gunu="2026-12-11"), datetime(2026, 12, 16, 21, 0), _durum("2026-12-11 19:00"))
    m = BG.eski_uyarisi(g, "Akşam defteri güncel değil · son kayıt: 11.12.2026. Son deneme 16.12 20:00: veri alınamadı.")
    assert m.startswith("Kayıt eski: son tarama 11.12.2026 kapanışına ait, 16.12.2026 kapanışı bekleniyordu.")
    assert m.endswith("Son deneme 16.12 20:00: veri alınamadı.")


def test_sari_yarim_boyut_ve_en_cok_uc():
    g = BG.gorunum(_oz("sari", uygun=3), datetime(2026, 12, 16, 21, 0), _durum("2026-12-16 19:00"))
    assert g["cumle"].startswith("Borsanın uzun vadeli yönü yukarı ama") and len(g["uygun"]) == 3 and g["uygun_yok"] is None
    assert all("yarım boyut" in z["neden"] for z in g["uygun"]) and g["uygun"][0]["giris_y"] == "312,50"


# ---------------------------------------------------------------- aylık ilk-5
KAYIT = {"ilk_n": 5, "gecti": True, "son": {"tarih": "2026-12-16",
                                            "liste": [{"sembol": f"H{i}.IS", "puan": 9 - i} for i in range(8)]}}


def test_ilk5_onizleme_ve_kesin():
    p = BG.ilk5(pd.Timestamp("2026-12-16 21:00"), KAYIT, None, datetime(2026, 12, 16, 21, 0), _durum("2026-12-16 19:00"))
    assert p["kodlar"] == ["H0", "H1", "H2", "H3", "H4"] and not p["kesin"] and not p["eski"]
    assert p["degisim"] == pd.Timestamp("2026-12-31") and "önizleme" in p["cumle"]
    defter = pd.DataFrame({"veri_gunu": ["2026-12-31"] * 5, "sira": range(1, 6), "sembol": [f"K{i}.IS" for i in range(5)]})
    k = BG.ilk5(pd.Timestamp("2027-01-04 10:00"), KAYIT, defter)
    assert k["kesin"] and k["kodlar"][0] == "K0" and k["degisim"] == pd.Timestamp("2027-01-29")
    assert k["cumle"].startswith("Bu ayın listesi kesin: 31.12.2026")


def test_ilk5_eski():
    p = BG.ilk5(pd.Timestamp("2026-12-18 21:00"), KAYIT, None, datetime(2026, 12, 18, 21, 0), None)
    assert p["eski"]


def test_ilk5_karti_onizlemede_al_demez():
    """Gösterim önceliği: önizlemede sıra, önizleme, sonraki değişim ve "şimdi işlem yapma"; hiçbir yerde "al"."""
    import degisim as DG
    g = DG.gecerli_liste("2026-12-17", KAYIT, None)
    k = BG.ilk5_karti("H1.IS", g)
    assert k["sira"] == 2 and not k["kesin"] and k["baslik"] == "Aylık ilk 5'te: 2. sıra"
    assert "önizleme" in k["durum"] and "31.12.2026" in k["durum"] and "şimdi işlem yapma" in k["durum"]
    metin = " ".join([k["baslik"], k["durum"], k["kanit"], *k["elinde"]]).lower()
    assert " al " not in f" {metin} " and "alın" not in metin and "şimdi al" not in metin
    assert k["kanit"].startswith("Kısmi kanıt: 2023-2024'te endeksi geçemedi")
    assert k["elinde"][1].startswith("Kural: ay sonunda listeden çıkarsa sat") and "Azalt" not in k["elinde"][1]
    assert BG.ilk5_karti("H5.IS", g) is None and BG.ilk5_karti("H1.IS", None) is None   # 6. sıra ilk 5'te değil


def test_ilk5_karti_kesin_liste():
    import degisim as DG
    defter = pd.DataFrame({"veri_gunu": ["2026-11-30"] * 5, "sira": range(1, 6), "sembol": [f"K{i}.IS" for i in range(5)]})
    g = DG.gecerli_liste("2026-12-17", KAYIT, defter)
    k = BG.ilk5_karti("K3.IS", g)
    assert k["kesin"] and k["sira"] == 4 and "kesin (30.11.2026" in k["durum"] and "31.12.2026" in k["durum"]
    assert BG.ilk5_karti("H1.IS", g) is None            # önizleme listesinde olsa da kesin listede yoksa başlık yok


def _harita_ust():
    import html as _html
    import re
    src = (Path(__file__).resolve().parent.parent / "yatirim_paneli.py").read_text(encoding="utf-8-sig")
    parca = re.search(r"def harita_ust.*?\n\n\ndef karar_ozeti", src, re.S).group(0).rsplit("def karar_ozeti", 1)[0]
    g = {"_e": lambda x: _html.escape(str(x)), "UI": {"poz": "#10B981"}, "_bg": BG}
    exec(parca, g)
    return g["harita_ust"]


def test_harita_ust_basliklari():
    """Kısa vade: ana başlık "Harita, işlem önerisi değil", plan etiketi altta. Uzun vade ilk 5'te: başlık sıra ve kanıt."""
    import degisim as DG
    f = _harita_ust()
    h = f("İşlem Koşulu Uygun", "Şimdi al")
    assert h.index("Harita, işlem önerisi değil") < h.index("Harita okuması") < h.index("İşlem Koşulu Uygun")
    i5 = BG.ilk5_karti("H1.IS", DG.gecerli_liste("2026-12-17", KAYIT, None))
    u = f("Uzak Dur", None, i5)
    assert u.index("Aylık ilk 5&#x27;te: 2. sıra") < u.index("önizleme") < u.index("Kısmi kanıt") < u.index("Uzak Dur")
    assert "Harita, işlem önerisi değil" not in u


def test_arama_kodu():
    assert BG.ara_kodu(" thyao ") == "THYAO" and BG.ara_kodu("gc=f") == "GC=F"
    assert BG.ara_kodu("") is None and BG.ara_kodu("<script>") is None


# ---------------------------------------------------------------- ekran (AppTest)
@pytest.fixture
def _geri_al():
    import yatirim_paneli as P
    eski = (P._bg.ozet_oku, P._aksam.durum_oku, P._aksam.istanbul_simdi, P._siralama.son_siralama_oku,
            P._siralama_defteri, P._bugun)
    yield
    (P._bg.ozet_oku, P._aksam.durum_oku, P._aksam.istanbul_simdi, P._siralama.son_siralama_oku,
     P._siralama_defteri, P._bugun) = eski


def _ekran(oz, durum, an, kayit):
    from datetime import datetime

    import pandas as pd

    import yatirim_paneli as P
    P._bg.ozet_oku = lambda *a, **k: oz
    P._aksam.durum_oku = lambda *a, **k: durum
    P._aksam.istanbul_simdi = lambda: datetime.fromisoformat(an)
    P._siralama.son_siralama_oku = lambda *a, **k: kayit
    P._siralama_defteri = lambda: None
    P._bugun = lambda: pd.Timestamp(an)
    P.bugun_sayfasi()


def _calis(oz, durum, an="2026-12-16 21:00", kayit=KAYIT):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_ekran, args=(oz, durum, an, kayit), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    metin = " ".join(str(x.value) for x in [*at.markdown, *at.caption, *at.warning, *at.info])
    return at, metin


def test_ekran_kirmizi_uygun_yok(_geri_al):
    at, m = _calis(_oz("kirmizi"), _durum("2026-12-16 19:00"))
    assert "Borsanın uzun vadeli yönü aşağı." in m
    assert "BIST 50 Teknik kararları" in m and "BIST 50 taraması" not in m and "Eski tarama" not in m and "tarama hiçbir" not in m
    assert "Testi geçti ama sonucu yıllara göre değişiyor." in m
    assert "değişebilir, şimdi işlem yapma" in m                         # önizleme (kesin değil)
    assert "31.12.2026" in m and "Verinin tarihi: piyasa durumu 16.12.2026 kapanışı" in m
    assert not at.warning and at.text_input(key="bg_ara_metin") is not None
    assert list(at.get("button_group")[0].proto.options and [o.content for o in at.get("button_group")[0].proto.options]) \
        == ["1. H0", "2. H1", "3. H2", "4. H3", "5. H4"]


def test_ekran_dosya_yok(_geri_al):
    at, m = _calis(None, None)
    assert BG.KAYIT_YOK_CUMLE in m and "piyasa durumu kaydı yok" in m
    assert "Aylık ilk 5" in m and not at.warning


def test_ekran_eski_kayit(_geri_al):
    at, m = _calis(_oz("kirmizi", veri_gunu="2026-12-11"), _durum("2026-12-11 19:00"))
    w = [x.value for x in at.warning]
    assert len(w) == 1 and "Kayıt eski: son tarama 11.12.2026 kapanışına ait" in w[0]
    assert "16.12.2026 kapanışı bekleniyordu" in w[0] and "piyasa durumu 11.12.2026 kapanışı" in m


def test_ekran_hisse_listeden_acilir(_geri_al, monkeypatch):
    """Eski listedeki 'hisse aç' kutusu yeni Teknik listesinde duruyor; uygun hisse düğmeleri önceki motorla birlikte kalktı."""
    import yatirim_paneli as P
    acilan = []
    monkeypatch.setattr(P, "_bugun_ac", acilan.append)
    at, m = _calis(_oz("yesil", uygun=3), _durum("2026-12-16 19:00"))
    assert "Borsanın uzun vadeli yönü yukarı." in m and not [b for b in at.button if b.key and b.key.startswith("bg_uygun_")]
    at.selectbox(key="kl_sec_bg").select("BIMAS").run()
    at.button(key="kl_ac_bg").click().run()
    assert not at.exception and acilan == ["BIMAS"]


def test_site_aramayla_acilir_ve_hizli():
    """Giriş betiği: varsayılan sayfa arama çubuğu (Analiz), Bugün ikinci sayfa (23.12.2026); ağdan veri indirmeden (AAPL yüklemeden) çizilir."""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(BG.KOK) / "yatirim_paneli.py"), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    t0 = time.perf_counter()
    at.run()                                         # ikinci açılış (modüller yüklü): yalnız dosya okuma
    sure = time.perf_counter() - t0
    m = " ".join([str(x.value) for x in [*at.markdown, *at.caption]] + [str(x.proto.body) for x in at.get("html")])      # durum kartı 26.12.2026'dan beri st.html
    assert "analiz hemen açılır" in m and "BIST 50 Teknik kararları" in m and "Aylık ilk 5" not in m
    assert "Apple" not in m and "AAPL ·" not in m
    assert sure < 5, sure
