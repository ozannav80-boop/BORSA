"""GOREV_10 karnesi 7: kodu görmeyen okuyucunun bulduğu çelişki türleri (19.12.2026, 12 analizde 54 bulgu) geri gelmesin.
Metinlerin tamamı 31 hisse × 4 tarihte denetlenir; hisseye özel beklenti yoktur."""
import re

import pytest

import analiz_ekran as AE
import analiz_motoru as AM
import anlatim_motoru as AN

TARIHLER = ("2026-03-31", "2026-06-30", "2026-09-30", "2026-12-18")


@pytest.fixture(scope="module")
def analizler():
    from olcum.evren import BIST
    ev, e = AM.evren_yukle(canli=False), AM.onbellek_yukle("XU100.IS", canli=False)
    if e is None or not ev:
        pytest.skip("önbellek yok")
    return [a for s in BIST for t in TARIHLER if (a := AM.analiz_et(s, ev[s], e, ev, tarih=t, benzer=False))]


def _koc(a):
    return " ".join(b["metin"] for b in AE.koc_bolumleri(a))


def _ad(a):
    return f"{a.sembol} {a.tarih:%Y-%m-%d}"


def test_direnc_dayanak_diye_yazilmaz(analizler):
    """'dayanak 358,00' denen yer fiyatın üstündeki dirençti."""
    for a in analizler:
        m = next(s["metin"] for s in a.karar["sartlar"] if s["ad"] == "Seviye")
        assert "dayanak" not in m, _ad(a)
        kp = a.seviyeler["kapilar"]
        b = (kp["aktif"] or (kp["geri_cekilme"] if kp["geri_cekilme"]["dayanak"] else kp["kirilim"]))["bolge"]
        if b is not None and b["alt"] > a.fiyat and "uzaklaştı" not in m:
            assert "direnç" in m, (_ad(a), m)


def test_getiri_sayilari_ayni_gune_ait(analizler):
    """Hisse/sektör × sektör/endeks = hisse/endeks olmalı; ay sonu sayıları tarihsiz yazılmaz."""
    for a in analizler:
        if not a.sektor.get("yeterli") or not a.guc.get("puan"):
            continue
        for k, g in (("1a", "rs1"), ("3a", "rs3")):
            z = a.sektor[k]
            assert (1 + z["hisse_sektore"]) * (1 + z["sektor_xu100"]) - 1 == pytest.approx(a.guc["guncel"][g], abs=1e-6), _ad(a)
        assert f"{AM._t(a.guc['liste_tarihi'])} itibarıyla" in a.guc["metin"] and "Bugün itibarıyla" in a.guc["metin"]
        assert "bugün itibarıyla" in a.sektor["metin"]
        zn = AN._zayif_nokta(a)
        if "getirisi endeksin" in zn:
            k = next(k for k, v in AN.GUC_SOZ.items() if v in zn)
            assert AN._yuzde(a.guc["guncel"][k]) in zn and a.guc["guncel"][k] < 0, (_ad(a), zn)


def test_plan_seviyeleri_merdivende_ve_kullanilmaz_denmez(analizler):
    """GARAN: alım yeri 147,70 merdivende yoktu; 'karar için kullanılmaz' denen 157,80 hedefti."""
    for a in analizler:
        if a.karar["giris"] not in ("BEKLE", "ŞARTLAR TAMAM"):
            continue
        yer = " ".join(z[1] for z in AE.merdiven(a)) + " ".join(AE.seviye_notlari(a))
        assert "kullanılmaz" not in yer
        for z in a.seviyeler["kapilar"]["uygunlar"]:
            for b in (z["bolge"], z["hedef_bolge"]):
                assert AM._f(b["ana"]) in yer, (_ad(a), AM._f(b["ana"]))


def test_denenmemis_seviyeye_destek_denmez(analizler):
    """TUPRS: 324,50 'destek olarak henüz denenmedi' iken iptal satırı '324,50 desteğinin altı' diyordu."""
    for a in analizler:
        for b in a.seviyeler["hepsi"]:
            if b["rol"] != "destek" and b["ust"] < a.fiyat:
                assert f"{AM._f(b['ana'])} desteğinin" not in _koc(a) + " ".join(a.anlatim), (_ad(a), b["ana"])


def test_uzak_dur_plan_seviyesi_yazmaz(analizler):
    """KCHOL: karar UZAK DUR iken 'giriş ile hedef arasında' notu çıkıyordu; plan yoksa giriş de yoktur."""
    for a in analizler:
        if a.karar["giris"] in ("UZAK DUR", "VERİ YETERSİZ"):
            assert "Giriş ile hedef" not in " ".join(AE.seviye_notlari(a)), _ad(a)


def test_zarar_kes_kime_ait_belli(analizler):
    """Aynı kartta iki zarar kes: biri beklenen alımın, biri elinde olanın. Oran yazılan kapıda zarar kes de yazılır."""
    for a in analizler:
        h = AE.karar_karti_html(a)
        assert "ELİNDE VARSA" in h
        if a.seviyeler["kapilar"]["uygunlar"] and a.karar["giris"] in ("BEKLE", "ŞARTLAR TAMAM"):
            assert "Bu alımın zarar kesi" in h, _ad(a)
        n = a.seviyeler["kapilar"]["geri_cekilme"]["neden"]
        assert "oranı" not in n or "zarar kes " in n, (_ad(a), n)


def test_gunluk_limit_giris_fiyatindan(analizler):
    """ASELS: giriş 361,50 iken taban bugünkü 346,50 fiyatından hesaplanmıştı."""
    for a in analizler:
        assert a.risk["taban"] == pytest.approx(AM.yuvarla(a.risk["giris"] * 0.9, True, 1)), _ad(a)


def test_uzak_dur_alim_kurali_anlatmaz(analizler):
    for a in analizler:
        if a.karar["giris"] == "UZAK DUR":
            assert "kırılımda alım" not in a.karar["plan_testi"] and "destekten" not in a.karar["plan_testi"], _ad(a)


def test_ayni_seviye_zit_ya_da_iki_sayiyla_yazilmaz(analizler):
    """KCHOL: 'tam üstünde' / 'alttan dayandı'; FROTO: 63,83 ve 63,85; 'tutunamadı' ile 'hâlâ kırılım tarafında'."""
    for a in analizler:
        m = " ".join(a.anlatim) + " " + _koc(a) + " ".join(AE.son_olay_metni(a))
        assert "tam üstünde bekliyor" not in m, _ad(a)
        assert not re.search(r"tutunamadı\); bugünkü kapanış hâlâ", m), _ad(a)
        assert "yeni kırıldı, sınanmadı" not in m and "destek (yeni aşıldı" not in m, _ad(a)
        ana = [b["ana"] for b in a.seviyeler["hepsi"]]
        for p in [u["seviye"] for u in a.uyarilar if u.get("seviye")] + [
                a.yapi[v]["son_olay"]["seviye"] for v in ("gunluk", "haftalik") if a.yapi[v]["son_olay"]]:
            en = min(ana, key=lambda q: abs(q - p), default=None)
            if en is not None and 1e-9 < abs(en - p) <= AM.fiyat_adimi(p) * 1.01:
                raise AssertionError((_ad(a), p, en))


def test_hacim_cumleleri_celismez(analizler):
    """THYAO: 'uyumsuzluk yok' ile 'OBV uyumsuzluğu'; SASA: 'satış kalabalık' ile 'alıcı ve satıcı dengede' yan yanaydı."""
    for a in analizler:
        m = _koc(a) + " ".join(a.anlatim)
        assert "uyumsuzluk yok" not in m and "dengelenmiş" not in m, _ad(a)
        if a.karar["giris"] == "BEKLE" and a.karar["hisse"] != "VERİ YOK":
            assert a.karar["etiket"], _ad(a)


def test_dusen_hissede_dusus_baslarsa_denmez(analizler):
    for a in analizler:
        if a.yapi["gunluk"]["yon"] == "dusus":
            assert "düşüş başlarsa" not in " ".join(a.anlatim), _ad(a)


def test_alim_bolgesi_yapiyi_bozuyorsa_soylenir(analizler):
    """EREGL: alım bölgesine inilince metnin kendi 'aşağı kırılım' fiyatı da geçilmiş oluyordu."""
    var = 0
    for a in analizler:
        g, t = a.seviyeler["kapilar"]["geri_cekilme"], a.yapi["gunluk"]["tetik_asagi"]
        if a.karar["giris"] == "BEKLE" and g["uygun"] and not g["onay"] and t is not None and g["ust"] < t < a.fiyat:
            var += 1
            assert f"{AM._f(t)} altına da inmiş olur" in AE.karar_karti_html(a), _ad(a)
    assert var or len(analizler) < 50


def test_oran_hangi_fiyattan_hesaplandi(analizler):
    """TCELL: oran bugünkü kapanıştan hesaplanmış, yazıda destek fiyatı geçiyordu. Şart satırı ile kapı nedeni aynı fiyatı söyler."""
    var = 0
    for a in analizler:
        m = next(s["metin"] for s in a.karar["sartlar"] if s["ad"] == "Kazanç / zarar")
        g = a.seviyeler["kapilar"]["geri_cekilme"]
        if "alınsa" in m and g["net_ro"] is not None and g["net_ro"] < AM.RO_MIN and not a.seviyeler["kapilar"]["aktif"]:
            var += 1
            p = AM._f(AM.yuvarla(a.fiyat, True) if g["onay"] else g["bolge"]["ust"])
            assert p in m and p in g["neden"], (_ad(a), m, g["neden"])
    assert var


def test_yasak_denetimi_dayanagi_kendisi_bulur():
    """Karne denetimi: sınanmamış desteğe, kırmızı piyasaya ya da düşük orana dayanan ŞARTLAR TAMAM yakalanır."""
    from types import SimpleNamespace as N
    from olcum.karne_analiz import yasak_mi
    yeni = {"ana": 98.0, "guclu": True, "sinandi": False, "rol": "yeni aşıldı, sınanmadı"}
    eski = {"ana": 95.0, "guclu": True, "sinandi": True, "rol": "destek"}

    def a(bolge, isik="sari", ro=2.0, atr=5.0):
        return N(risk={"ro": ro}, piyasa={"isik": isik}, fiyat=100.0, atr=atr, kurulum={"tur": "geri_cekilme"},
                 seviyeler={"tum_alt": [yeni, eski], "kapilar": {"aktif": {"ad": "geri_cekilme", "onay": True, "bolge": bolge}}})
    assert not yasak_mi(a(eski))
    assert yasak_mi(a(yeni)) and yasak_mi(a(eski, isik="kirmizi")) and yasak_mi(a(eski, ro=1.4)) and yasak_mi(a(eski, atr=3.0))


# ---- okuyucu 2. tur (19.12.2026, 4 çelişki)
def test_hala_yalniz_hic_geri_donmediyse_yazilir(analizler):
    """ASELS: kırılım sonrası bir kapanış seviyenin altındaydı ama 'hâlâ kırılım tarafında' yazıyordu."""
    import piyasa_yapisi as PY
    from olcum.evren import BIST
    ev = AM.evren_yukle(canli=False)
    var = 0
    for s in BIST:
        for t in TARIHLER:
            x = AM.kes(AM.naif(ev[s]), t)
            for v in ("gunluk", "haftalik"):
                e = PY.vade_durumu(x, v)["son_olay"]
                if not e or not e["gecerli"]:
                    continue
                y = x if v == "gunluk" else PY.haftalik_veri(x)
                son = y["Close"].to_numpy(float)[e["i"] + 1:]
                dondu = bool((son < e["seviye"]).any() if e["yon"] > 0 else (son > e["seviye"]).any())
                var += dondu
                assert ("hâlâ kırılım" in PY.olay_cumlesi(e)) == (not dondu), (s, t, v)
    assert var


def test_kapanmadi_cumlesi_dogru_fiyati_soyler(analizler):
    """EREGL: 28,90 seviyesi için 'altında kapanmadı' denmişti, 28,68 kapanışı vardı; kastedilen bandın alt ucuydu (28,62)."""
    from olcum.evren import BIST  # noqa: F401
    ev = AM.evren_yukle(canli=False)
    var = 0
    for a in analizler:
        x = AM.kes(AM.naif(ev[a.sembol]), a.tarih)["Close"]
        for m in re.finditer(r"fiyat (\d\d\.\d\d\.\d{4}) günü [\d.,]+ (?:üstüne çıktı|altına indi), geri geldiğinde ([\d.,]+) (altında|üstünde) günlük kapanış yapmadı", _koc(a)):
            var += 1
            p = float(m[2].replace(".", "").replace(",", "."))
            son = x[x.index > AM.pd.to_datetime(m[1], format="%d.%m.%Y")]
            tol = AM.fiyat_adimi(p)
            assert not ((son < p - tol) if m[3] == "altında" else (son > p + tol)).any(), (_ad(a), m[0])
    assert var > 20


def test_guc_cumlesi_tarihli(analizler):
    """KCHOL: 'endeksten güçlü' ay sonu listesinden geliyordu ama bugünkü getiriler endeksin gerisindeydi."""
    for a in analizler:
        if a.guc.get("puan") is None:
            continue
        ay = AN.AY[a.guc["liste_tarihi"].month - 1]
        assert f"{ay} sonu" in " ".join(a.anlatim).lower(), _ad(a)
        assert f"{ay} sonu" in next(s["metin"] for s in a.karar["sartlar"] if s["ad"] == "Hisse gücü"), _ad(a)


# ---- okuyucu 3. tur (19.12.2026, 1 çelişki)
def test_guclu_seviyede_tutunamama_soylenir(analizler):
    """BIMAS 16.12.2026: 388,75 direncini dün aşıp bugün altına dönmüştü ama 'uyarı yok' yazıyordu. Karar değişmez, olay yazılır."""
    from olcum.evren import BIST
    ev, e = AM.evren_yukle(canli=False), AM.onbellek_yukle("XU100.IS", canli=False)
    ornek = [a for s in BIST for t in ("2026-10-16", "2026-11-13") if (a := AM.analiz_et(s, ev[s], e, ev, tarih=t, benzer=False))]
    var = 0
    for a in list(analizler) + ornek:
        x = AM.kes(AM.naif(ev[a.sembol]), a.tarih)["Close"].to_numpy(float)
        for b in a.seviyeler["hepsi"]:
            if not b["guclu"] or b["alt"] <= x[-1]:
                continue
            if any(x[j - 1] <= b["ust"] < x[j] for j in range(len(x) - 4, len(x) - 1)):       # son 3 günde aşıldı, bugün altında
                var += 1
                tur = {u["tur"] for u in a.uyarilar}
                assert tur & {"seviye_tutunamadi", "basarisiz_yukari"}, (_ad(a), b["ana"])
                assert "Uyarı yok" not in _koc(a), _ad(a)
    assert var, "örnek bulunamadı"


def test_seviye_tutunamama_karari_degistirmez(analizler):
    """Ölçülmemiş yeni bir UZAK DUR kuralı eklenmedi: yalnız bu uyarı varsa durumun adı 'başarısız kırılım' olmaz."""
    for a in analizler:
        tur = {u["tur"] for u in a.uyarilar}
        if "seviye_tutunamadi" in tur and "basarisiz_yukari" not in tur:
            assert a.kurulum["tur"] != "basarisiz_kirilim", _ad(a)
            assert "kararı tek başına değiştirmez" in _koc(a), _ad(a)


# ---- teslim öncesi kendi denetimimiz: karar cümlesi (PDF ve Telegram'da) kapı nedeninin yazısında kelime arıyordu
def test_karar_cumlesi_veriyle_tutarli(analizler):
    """TUPRS: anlatımda 360,25 direnci yazarken karar cümlesi 'yukarıda yakında güçlü direnç yok' diyordu."""
    n = {"yok": 0, "dar": 0, "denenmedi": 0, "uzak": 0}
    for a in analizler:
        kp, sv = a.seviyeler["kapilar"], a.seviyeler
        if a.karar["giris"] != "BEKLE" or kp["uygunlar"]:
            continue
        m, g = a.anlatim[-1], kp["geri_cekilme"]
        ust = [b for b in sv["direncler"] if b["guclu"]]
        alt = [b for b in sv["destekler"] if b["guclu"]]
        if "yukarıda yakında güçlü direnç yok" in m:
            n["yok"] += 1
            assert not ust, (_ad(a), m)
        if "aşağıda güçlü destek yok" in m:
            assert not alt, (_ad(a), m)
        assert "direncinden sonra" not in m, (_ad(a), m)                  # OYAKC: fiyat bandın içindeyken bant çizgisi 'yukarıda' sayılıyordu
        if kp["kirilim"]["kod"] == "dar":
            n["dar"] += 1
            p = re.search(r"([\d.,]+) üstünde yer dar", m)[1]              # karttaki gibi bandın üst ucu
            assert p == AM._f(kp["kirilim"]["kod_bolge"]["ust"]) and p in kp["kirilim"]["neden"] and kp["kirilim"]["kod"] == "dar", (_ad(a), m)
        for kod, s in (("denenmedi", "henüz denenmedi"), ("uzak", "uzakta")):
            if g["kod"] == kod:
                n[kod] += 1
                assert s in m, (_ad(a), kod, m)
    assert n["dar"] and n["denenmedi"] and n["uzak"], n


def test_her_kapi_nedeninin_kodu_var(analizler):
    """Cümleler yazıdan kelime aramaz; uygun olmayan her kapı nedenini kodla bildirir."""
    import inspect
    for a in analizler:
        for z in (a.seviyeler["kapilar"]["geri_cekilme"], a.seviyeler["kapilar"]["kirilim"]):
            assert z["uygun"] or z["kod"] in ("yok", "denenmedi", "uzak", "hedefsiz", "dar", "hacimsiz"), (_ad(a), z["neden"])
    assert '["neden"]' not in inspect.getsource(AN._engel)


def test_okuyucu_dosyasi_butun_metinleri_icerir(analizler):
    from olcum.analiz_12 import metin
    for a in analizler[:20]:
        m = metin(a)
        assert all(c in m for c in a.anlatim) and a.ozet in m, _ad(a)


# ---- 5. okuma (PDF anlatımıyla): kesin çelişki 0, ama iki okuyucunun da takıldığı cümleler
def _aylar(b, tur):
    t = sorted(u["tarih"] for u in b["uyeler"] if u["tur"] == tur)
    return AN.aylar(t) if t else None


def test_donusun_yonu_dogru(analizler):
    """ASELS 343,00: 'destek, aralıkta oradan döndü' deniyordu; aralıktaki dönüş tepeydi, yani aşağı yönlü."""
    n = {"dip": 0, "tepe": 0}
    for a in analizler:
        sv = a.seviyeler
        if sv["destekler"]:
            b = sv["destekler"][0]
            for m in (AN.asagi(a), a.anlatim[3]):
                dip = _aylar(b, "dip")
                n["dip" if dip else "tepe"] += 1
                assert (f"{dip}" in m and "yukarı döndü" in m) if dip else (_aylar(b, "tepe") in m and "aşağı dönmüştü" in m), (_ad(a), m)
        ust = [b for b in ([sv["icinde"]] if sv["icinde"] else []) + sv["tum_ust"] if b["guclu"]]
        if ust and ust[0] is not sv["icinde"]:
            m, tepe = AN.yukari(a), _aylar(ust[0], "tepe")
            assert (f"{tepe} aşağı döndüğü" in m) if tepe else (f"{_aylar(ust[0], 'dip')} yukarı döndüğü" in m), (_ad(a), m)
    assert n["dip"] and n["tepe"], n


def test_sektor_sozu_sayiyla_ayni(analizler):
    """GARAN: üç aylık fark %0,4 iken 'sektör üç aydır önde' yazıyordu."""
    for a in analizler:
        f = (a.sektor.get("3a") or {}).get("sektor_xu100") if a.sektor.get("yeterli") else None
        m = AN._guc(a)
        assert "üç aydır" not in m
        if f is not None and "sektörü" in m:
            assert ("başa baş" if abs(f) < 0.01 else "önde" if f > 0 else "geride") in m, (_ad(a), f, m)


def test_yukari_senaryo_darligi_saklamaz(analizler):
    """FROTO: kart 'kazanç yeri dar' derken yukarı senaryo hiç uyarmıyordu."""
    n = 0
    for a in analizler:
        kz, sv = a.seviyeler["kapilar"]["kirilim"], a.seviyeler
        ust = [b for b in ([sv["icinde"]] if sv["icinde"] else []) + sv["tum_ust"] if b["guclu"]]
        if kz["kod"] == "dar" and len(ust) > 1 and kz["kod_bolge"] is ust[0]:
            n += 1
            assert "yer" in AN.yukari(a) and "dar" in AN.yukari(a), (_ad(a), AN.yukari(a))
    assert n


def test_alim_yeri_son_dibi_kiriyorsa_her_metin_soyler(analizler):
    """EREGL: kart 'o gün karar yeniden hesaplanır' diyordu, tek cümle ile PDF demiyordu."""
    for a in analizler:
        kart = any(b == "Not" and "yeniden hesaplanır" in m for b, m in AE.alim_satirlari(a))
        for m in (a.ozet, a.anlatim[-1]):
            assert ("yeniden hesaplanır" in m) == kart, (_ad(a), m)


def test_denenmemis_direnc_merdivende_yazar(analizler):
    """BIMAS, EREGL, FROTO, PGSUS: merdiven 'N kez döndü', koç 'direnç olarak henüz denenmedi' diyordu."""
    for a in analizler:
        acik = {z[0]: z[2] for z in AE.merdiven(a) if z[3] == "direnc"}
        for b in a.seviyeler["direncler"]:
            assert ("henüz denenmedi" in acik[b["ana"]]) == (b["rol"] != "direnç"), (_ad(a), b["ana"])


def test_aradaki_hareketli_direnc_planda_yazar(analizler):
    """ASELS: giriş 361,50 ile hedef 383,50 arasındaki 365,76 planda sayılmıyordu."""
    for a in analizler:
        r = a.risk
        if not r.get("hedef"):
            continue
        for h in a.seviyeler["hareketli"]:
            if h["yon"] == "direnç" and r["giris"] < h["fiyat"] < r["hedef"]:
                assert AM._f(h["fiyat"]) in r["metin"], (_ad(a), h, r["metin"])


def test_iki_zarar_kesin_nedeni_ve_guc_tarihi_yazar(analizler):
    """BIMAS: 369,00 ile 363,75'in neden farklı olduğu yazmıyordu. KCHOL: karttaki GÜÇLÜ'nün tarihi yoktu."""
    for a in analizler:
        if a.karar["giris"] in ("BEKLE", "ŞARTLAR TAMAM") and any("zarar kes" in m for _, m in AE.alim_satirlari(a)):
            farkli = {z["zarar_kes"] for z in a.seviyeler["kapilar"]["uygunlar"]} != {a.karar["iptal_kisa"]}
            assert ("Yeni alımın zarar kesi" in _koc(a)) == farkli, _ad(a)             # EREGL: ikisi aynıyken fark aratıyordu
        if a.guc.get("liste_tarihi") is not None:
            assert f"HİSSE ({AM.ay_sonu_adi(a.guc['liste_tarihi'])})" in AE.karar_karti_html(a), _ad(a)


def test_direnc_uzakligi_neye_gore_belli_ve_oran_sozu_tek(analizler):
    """TUPRS: '%2,45 yukarıda' 358,00'a değil bandın başladığı 356,00'a göreydi. THYAO: 'hesaplanamadı' ile oran 1,2 yan yana."""
    for a in analizler:
        m = AN._zayif_nokta(a)
        if "ilk güçlü direnç" in m:
            assert "başlıyor" in m, m
        assert not any("hesaplanamadı" in s["metin"] for s in a.karar["sartlar"] if "alım yeri" in s["metin"]), _ad(a)


def test_anlatim_kelime_sinirini_asmaz(analizler):
    """GOREV_10 madde 4: en çok 110 kelime; metin düzeltmeleri anlatımı uzatmasın."""
    son = []
    for canli in (False, True):                                       # YKBNK: yalnız güncel veriyle 111 kelime çıkmıştı
        ev, e = AM.evren_yukle(canli=canli), AM.onbellek_yukle("XU100.IS", canli=canli)
        son += [a for s in ev if (a := AM.analiz_et(s, ev[s], e, ev, benzer=False))]
    uzun = {"TOASO": ("2026-01-13", "2026-01-15", "2026-05-12"), "KCHOL": ("2026-01-22",), "ISCTR": ("2026-11-19",), "GARAN": ("2026-02-05",),
            "FROTO": ("2026-01-19",), "EREGL": ("2026-04-27",), "BRSAN": ("2025-12-31",), "TSKB": ("2026-11-11",)}
    son += [a for s, g in uzun.items() for t in g                      # 12.500 analizin taramasında sınırı aşan günler (111-113 kelime)
            if s + ".IS" in ev and (a := AM.analiz_et(s + ".IS", ev[s + ".IS"], e, ev, tarih=t, benzer=False))]
    for a in analizler + son:
        assert len(" ".join(a.anlatim).split()) <= 110, (_ad(a), len(" ".join(a.anlatim).split()))


def _ekran(a):
    """Hisse sayfasında aynı anda duran metin: kart, ayrıntı ve koç (HTML'siz)."""
    import html
    duz = lambda h: html.unescape(re.sub(r"<[^>]+>", " | ", h))
    return duz(AE.karar_karti_html(a)) + " | " + duz(AE.ayrinti_karti_html(a)) + " | " + " | ".join(b["metin"] for b in AE.koc_bolumleri(a))


def test_ayni_donus_gunleri_ekranda_iki_kez_yazmaz(analizler):
    """GOREV_10 karnesi 8: '2 kez döndü: 26.08 ve 02.12' hem 6 şartta hem fiyat merdiveninde yazıyordu (300 analizin 232'si)."""
    for a in analizler:
        n = [x.strip() for x in re.findall(r"\d+ kez döndü: [^|;(]+", _ekran(a))]
        assert len(n) == len(set(n)), (_ad(a), n)
        for b in a.seviyeler["destekler"] + a.seviyeler["direncler"]:         # bilgi kaybolmadı: merdivende duruyor
            assert any(b["neden"] in z[2] for z in AE.merdiven(a)), (_ad(a), b["ana"])


def test_denenmedi_notu_kocta_ve_senaryoda_tekrarlanmaz(analizler):
    """TUPRS: 324,50 için 'henüz denenmedi' aşağı senaryoda, merdivende ve koçta, üç kez yazıyordu. Yeri merdiven; kart zaten söylüyorsa kart."""
    for a in analizler:
        assert "henüz denenmedi" not in _koc(a) and "henüz denenmedi" not in AN.asagi(a), _ad(a)
        for b in a.seviyeler["destekler"]:
            merdivende = sum(z[0] == b["ana"] and "henüz denenmedi" in z[2] for z in AE.merdiven(a))
            kartta = AE.karar_karti_html(a).count(f"{AM._f(b['ana'])} üstüne çıkıldı ama destek olarak henüz denenmedi")
            assert merdivende + kartta == (b["rol"] != "destek"), (_ad(a), b["ana"], merdivende, kartta)     # tam bir yerde yazar


def test_dar_giris_payi_kartta_yazar(analizler):
    """ASELS: alım için yalnız 0,25 TL pay vardı; plan neredeyse uygulanamazdı ama bunu yalnız koç bölümü söylüyordu."""
    n = 0
    for a in analizler:
        kart = AE.karar_karti_html(a)
        if a.karar["giris"] not in ("BEKLE", "ŞARTLAR TAMAM"):
            continue
        for z in a.seviyeler["kapilar"]["uygunlar"]:
            dar = z["en_fazla"] - z["giris"] < 0.25 * a.atr
            n += dar
            assert (f"Giriş payı çok dar: {AM._f(z['en_fazla'])} üstünde" in kart) == dar, (_ad(a), z["giris"], z["en_fazla"])
        assert "Giriş payı çok dar" not in _koc(a), _ad(a)                    # aynı uyarı ikinci kez yazılmaz
    assert n


def test_iki_direnc_yakin_sozu_neye_yakin_soyler(analizler):
    """SASA: 'iki direnç çok yakın' fiyata yakın sanılıyordu; oysa birbirlerine yakınlar."""
    for a in analizler:
        assert "iki direnç çok yakın" not in AN.yukari(a), _ad(a)


def test_zayif_nokta_kararin_nedenini_tekrar_etmez(analizler):
    """TCELL: 'haftalık grafikte tepeler ve dipler alçalıyor', PGSUS: 'üstüne çıkış tutmadı' hem zayıf noktada hem kararın nedenindeydi."""
    n = {"dusus": 0, "tutmadi": 0}
    for a in analizler:
        neden, z = " ".join(a.karar["nedenler"]), AN._zayif_nokta(a)
        if a.karar["giris"] != "UZAK DUR":
            continue
        if "tepeler ve dipler alçalıyor" in neden:
            n["dusus"] += 1
            assert "alçalıyor" not in z, (_ad(a), z)
        if "tutunamayıp" in neden:
            n["tutmadi"] += 1
            assert "çıkış tutmadı" not in z, (_ad(a), z)
            u = next((u for u in a.uyarilar if u["tur"] == "basarisiz_yukari"), None)
            assert u is None or AM._f(u["seviye"]) in neden, (_ad(a), neden)          # hangi seviye olduğu kaybolmasın
        if "Hisse endeksten zayıf" in neden:
            assert "endeksten zayıf" not in AN._guc(a) and "borsanın geneli" not in AN._guc(a), (_ad(a), AN._guc(a))
    assert n["dusus"] and n["tutmadi"], n


def test_sart_listesi_guc_ve_piyasa_cumlesini_tekrar_etmez(analizler):
    """Aynı kartta 'borsanın geneli zayıf' ve 'endekse göre güçlü' ikinci kez yazıyordu; şart satırı artık ölçütü söyler."""
    for a in analizler:
        for s in a.karar["sartlar"][:2]:
            assert "borsanın geneli" not in s["metin"] and "endekse göre" not in s["metin"] and s["metin"], (_ad(a), s)


def test_kapanisa_gore_oldugu_yazar(analizler):
    """KCHOL, GARAN, PGSUS: gün içinde seviyenin öbür yanına geçilmişti, 'geri dönmedi' / 'kapanmadı' gün içini de sanıldı."""
    import piyasa_yapisi as PY
    for a in analizler:
        for m in AE.son_olay_metni(a):
            assert "içinde geri dönmedi" not in m and "olay artık geçerli değil" not in m, (_ad(a), m)
        assert not re.search(r"(altında|üstünde) kapanmadı", _koc(a)), _ad(a)


def test_tek_cumle_borsa_zayifken_alim_yapilmayacagini_soyler(analizler):
    """GARAN, ASELS, EREGL: yalnız tek cümleyi okuyan, seviye aşılınca alım yapılır sanıyordu."""
    for a in analizler:
        izle = a.karar["giris"] == "BEKLE" and a.seviyeler["kapilar"]["uygunlar"] and a.piyasa.get("isik") == "kirmizi"
        assert ("borsa zayıf, yalnız izlenir" in a.ozet) == bool(izle), (_ad(a), a.ozet)


def test_eksi_sifir_yazilmaz():
    assert AM._y(-0.0001) == AM._y(0.0001) == "%0,0" and AM._y(-0.012) == "%-1,2"


def test_ayni_neden_ekranda_iki_kez_yazmaz(analizler):
    """'Yakında belirgin destek yok' hem aşağı senaryoda hem merdiven notunda, yetersiz oran hem alım yerinde hem 6 şartta yazıyordu."""
    for a in analizler:
        kart = (AE.karar_karti_html(a) + AE.ayrinti_karti_html(a)).lower()
        for m in ("yakında belirgin destek yok", "yakında belirgin direnç yok", "en az 1,5 gerekir"):
            assert kart.count(m) <= 1, (_ad(a), m)


def test_kartta_yazan_neden_ayrintida_yinelenmez(analizler):
    """7. okuma: TUPRS 'yer dar' üç kez, THYAO hacim iki kez, KCHOL aynı seviye iki kez, kararın nedeni şart listesinde yeniden."""
    n = {"dar": 0, "hacimsiz": 0, "dayandi": 0, "neden": 0}
    for a in analizler:
        kart, ay, kz = AE.karar_karti_html(a), AE.ayrinti_karti_html(a).split("FİYAT MERDİVENİ")[0], a.seviyeler["kapilar"]["kirilim"]
        assert "borsanın geneli" not in ay, _ad(a)                                  # ekranda yeri şart listesi (Piyasa)
        if a.karar["giris"] == "BEKLE" and not a.seviyeler["kapilar"]["uygunlar"]:
            n["dar"] += "yeri dar" in kart
            assert not ("yeri dar" in kart and "yer dar" in ay) and (kart + ay).count("kazanç yeri dar") <= 2, (_ad(a), ay)
            if kz["kod"] == "hacimsiz":
                n["hacimsiz"] += 1
                assert "işlem hacmi olağanın" not in AN._zayif_nokta(a), _ad(a)
        z = AN._zayif_nokta(a)
        if "seviyesine dayandı" in z:
            n["dayandi"] += 1
            assert re.search(r"([\d.,]+) seviyesine dayandı", z)[1] not in AN._ne_oldu(a), (_ad(a), z)
        if a.karar["giris"] == "UZAK DUR":
            n["neden"] += "nedeni kartta" in ay
            assert "dusus" in (a.yapi["gunluk"]["yon"], a.yapi["haftalik"]["yon"]) or "günlük yapı düşüş" not in ay
            if "alçalıyor" in kart:
                assert "günlük yapı düşüş, haftalık yapı düşüş" not in ay, _ad(a)
    assert n["dar"] and n["hacimsiz"] and n["neden"], n


def test_donus_tekrari_sayaci_eski_hatayi_yakalar(analizler, monkeypatch):
    """Karnenin sayacı: iki ayrı seviyenin aynı günü tekrar sayılmaz, şart satırının merdiveni yinelemesi sayılır."""
    from olcum.karne_analiz import donus_tekrari

    def say():
        n = 0
        for a in analizler:
            ay = AE.ayrinti_karti_html(a)
            ekran = AE.karar_karti_html(a) + ay + " ".join(b["metin"] for b in AE.koc_bolumleri(a))
            n += donus_tekrari([x.strip() for x in re.findall(r"\d+ kez döndü: [^<;(]+", ekran)], ay)
        return n
    assert say() == 0
    monkeypatch.setattr(AE, "sart_metni", lambda a, s, merd: s["metin"])       # düzeltmeden önceki hâl
    assert say() > len(analizler) / 2


def test_yakinda_destek_yok_bilgisi_bir_kez_yazar(analizler):
    """9. okuma: SASA 'destek yok' üç kez; UZAK DUR ve borsa uyarısı, başarısız kırılımın günü koçta yineleniyordu."""
    n = {"yok": 0, "uzak": 0, "izle": 0, "basarisiz": 0}
    for a in analizler:
        kart, ay, koc = AE.karar_karti_html(a), AE.ayrinti_karti_html(a), _koc(a)
        if not a.seviyeler["destekler"]:
            n["yok"] += 1
            assert ay.count("Yakında belirgin destek yok") == 1, _ad(a)
            for m in ("Yakında güçlü destek yok", "tutunacağı bir yer görünmüyor", "yakında dayanılacak güçlü bir seviye yok"):
                assert m not in ay, (_ad(a), m)
            assert "destek yok" in " ".join(a.anlatim), _ad(a)                       # PDF'te merdiven yok: orada yazmalı
        if a.karar["giris"] == "UZAK DUR":
            n["uzak"] += 1
            assert "alım nedeni değildir" not in koc and "Karar UZAK DUR" not in koc, _ad(a)
        if "alım yapılmaz" in kart:
            n["izle"] += 1
            assert "alım yapılmaz" not in koc, _ad(a)
        if a.kurulum["tur"] == "basarisiz_kirilim" and "Başarısız yukarı kırılım" in koc:
            n["basarisiz"] += 1
            assert "başarısız kırılım (" not in koc, _ad(a)
    assert n["yok"] and n["uzak"] and n["izle"], n


def test_iptal_yeri_ve_kirilmis_destek_acik_yazar(analizler):
    """9. okuma: THYAO iptali 335'in 'altı' deniyordu ama bir günlük hareket uzaktaydı; TCELL desteğinin yeni kırıldığı yazmıyordu."""
    n = {"uzak_iptal": 0, "kirilmis": 0}
    for a in analizler:
        ds, neden = a.seviyeler["destekler"], a.karar["iptal_kisa_neden"]
        if ds and "seviyesinin altı" in neden and ds[0]["alt"] - a.karar["iptal_kisa"] > 0.5 * a.atr:
            n["uzak_iptal"] += 1
            assert "olağan hareket" in neden, (_ad(a), neden)
        e = a.yapi["gunluk"]["son_olay"]
        if ds and e and e["yon"] < 0 and ds[0]["alt"] <= e["seviye"] <= ds[0]["ust"]:
            altinda = e["kapanis"] < ds[0]["alt"]                  # bandın içinde kapanış (EREGL 25.11) 'altında' sayılmaz
            n["kirilmis"] += altinda
            assert ("altında da kapandı" in AN.asagi(a)) == altinda, (_ad(a), AN.asagi(a))
        assert "fiyat yeni tepe yaptı" not in AN._zayif_nokta(a)
    assert n["uzak_iptal"] and n["kirilmis"], n


def test_uc_acik_tekrar_kalmaz(analizler):
    """10. okuma: THYAO 'denenmedi' kartta ve merdivende, AKBNK 'dar' senaryoda ve şartta, ASELS ara direnç merdivende ve koçta;
    TUPRS/BIMAS/FROTO kartta yazan sıradaki direnç senaryoda yeniden."""
    n = {"denenmedi": 0, "dar": 0, "ara": 0, "sirada": 0}
    for a in analizler:
        kart, ay, koc = AE.karar_karti_html(a), AE.ayrinti_karti_html(a), _koc(a)
        g, k = a.seviyeler["kapilar"]["geri_cekilme"], a.seviyeler["kapilar"]["kirilim"]
        if a.karar["giris"] == "BEKLE" and g["kod"] == "denenmedi" and "henüz denenmedi" in kart:
            n["denenmedi"] += 1
            satir = next((z for z in AE.merdiven(a) if z[0] == g["kod_bolge"]["ana"] and z[3] == "destek"), None)
            assert satir is None or "denenmedi" not in satir[2], _ad(a)
        n["dar"] += "yer dar" in ay
        assert not ("yer dar" in ay and "kazanç yeri dar" in ay), _ad(a)
        if "Giriş ile hedef arasında zayıf ara direnç" in ay:
            n["ara"] += 1
            assert "Arada zayıf ara direnç" not in koc, _ad(a)
        if "sıradaki direnç" in kart and k["kod"] == "dar":
            n["sirada"] += 1
            assert "kartta yazan sıradaki dirence gidebilir" in ay, _ad(a)
    assert n["denenmedi"] and n["dar"] and n["ara"] and n["sirada"], n


def test_yeni_bilgi_eklemeyen_satir_kalmaz(analizler):
    """11. okuma: 'destek yok' merdivende ve koçta, 'ölçülmedi' yan yana iki kez, oran şartı yalnız yukarıyı gösteriyordu;
    düşüş yapısını 'bozacak' fiyat kötü haber sanılıyordu."""
    n = {"koc_yok": 0, "dar": 0, "dusus": 0, "ayni_zk": 0}
    for a in analizler:
        kart, ay, koc = AE.karar_karti_html(a), AE.ayrinti_karti_html(a), _koc(a)
        assert kart.lower().count("ölçülmedi") == 1, (_ad(a), kart)
        assert "ölçülmedi" in AE.kanit_satiri(a)
        for yok in ("güçlü destek yok", "güçlü direnç yok"):
            if f"Fiyatın yakınında ({yok})" in koc or f"yakınında {yok}" in koc:
                raise AssertionError((_ad(a), yok))
        if not a.seviyeler["destekler"]:
            n["koc_yok"] += 1
            assert re.search(r"aşağıda [\d.,]+ fiyatına kadar bakıldı, güçlü destek yok", koc, re.I), _ad(a)
        if a.karar["giris"] == "BEKLE" and a.seviyeler["kapilar"]["geri_cekilme"]["kod"] == "dar":
            n["dar"] += 1
            assert "hesabı yukarıda" not in ay and re.search(r"Kazanç / zarar</b>: .*oran", ay), _ad(a)
        for v in ("gunluk", "haftalik"):
            if a.yapi[v]["yon"] == "dusus" and a.yapi[v]["bozan_fiyat"] is not None:
                n["dusus"] += 1
                assert "Düşüş yapısını bozacak fiyat" in a.yapi[v]["metin"], _ad(a)
        zk = {z["zarar_kes"] for z in a.seviyeler["kapilar"]["uygunlar"]}
        if zk == {a.karar["iptal_kisa"]}:
            n["ayni_zk"] += 1
            assert "Yeni alımın zarar kesi bundan farklı" not in koc, _ad(a)
    assert n["koc_yok"] and n["dar"] and n["dusus"], n
