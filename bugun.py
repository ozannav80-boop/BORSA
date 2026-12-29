"""'Bugün' açılış sayfasının hesapları (Streamlit'siz). Panel (yatirim_paneli.bugun_sayfasi) yalnızca gösterir.

Yeni sinyal yoktur; var olan hesaplar okunur:
  - piyasa ışığı ve BIST 50 taraması: tarayici.tam_tarama (PLAN.md 35, kural değişmedi);
  - aylık ilk-5: siralama.json + siralama_defteri.csv, degisim.gecerli_liste (kesin / önizleme).

Sayfa hızlı açılsın diye tarama sitede yapılmaz: akşam görevi (tarayici.aksam_calis) taramanın özetini
olcum/sonuclar/tarama_ozeti.json'a yazar, site onu okur. Dosyada YALNIZ piyasa verisi vardır (tarih, ışık, sayılar,
en çok 3 uygun hissenin giriş/zarar kes/hedef/R-Ö'sü); `denetle` alan adlarını, türleri ve sembolleri denetler, akşam
görevinin kişisel veri denetimi de aynı fonksiyonu çağırır. Yatırım tavsiyesi değildir.
"""
import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path

KOK = Path(__file__).resolve().parent
OZET = KOK / "olcum" / "sonuclar" / "tarama_ozeti.json"
KART_N = 3                       # Bugün sayfasında en çok bu kadar hisse
TAZE_PAYI = timedelta(hours=1)   # akşam görevi 19:00'da başlar, ~30 dakikada biter; 20:00'dan sonra bugünkü kayıt beklenir

OZET_ANAHTAR = {"veri_gunu", "yazildi", "piyasa", "n_liste", "n_uygun", "n_bekle", "n_uzak", "n_veri_yok", "uygun",
                "liste_eski"}
PIYASA_ANAHTAR = {"durum", "endeks", "sma50", "sma200"}
UYGUN_ANAHTAR = {"sembol", "kaynak", "giris", "stop", "tp1", "rr", "rejim"}   # rejim isteğe bağlı (PLAN.md 40)
REJIMLER = ("YUKSELEN", "DUSEN", "YATAY", "OYNAK", None)
DURUMLAR = ("yesil", "sari", "kirmizi", None)

KANIT_NOTU = "Geçmiş testte kanıtlanmadı."
ILK5_NOTU = "Testi geçti ama sonucu yıllara göre değişiyor."
DURUM_CUMLE = {"kirmizi": "Borsanın uzun vadeli yönü aşağı.",
               "sari": "Borsanın uzun vadeli yönü yukarı ama son haftalar zayıf.",
               "yesil": "Borsanın uzun vadeli yönü yukarı.",
               None: "Borsanın yönü hesaplanamadı: endeks verisi alınamadı."}
KAYIT_YOK_CUMLE = "Piyasa durumu bilinmiyor: günlük tarama kaydı henüz yok."
RENK = {"kirmizi": "red", "sari": "orange", "yesil": "green", None: "gray"}


# ---------------------------------------------------------------- biçim
def _sayi(x, nd=0):
    """10897.4 → '10.897' (nd=0) / '312,50' (nd=2)."""
    if x is None:
        return "—"
    return f"{float(x):,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tarih_yaz(g):
    return "—" if g is None else f"{g:%d.%m.%Y}"


def kod(sembol):
    return str(sembol).replace(".IS", "")


# ---------------------------------------------------------------- akşam: özeti oluştur, denetle, yaz
def _f(x):
    """Decimal / numpy / float → float (JSON için); None → None."""
    return None if x is None else round(float(x), 4)


def ozet_olustur(r, simdi=None):
    """tarayici.tam_tarama sonucundan Bugün özeti. Yalnız piyasa verisi; neden/koşul metni bile yazılmaz."""
    import pandas as pd
    import tarayici as TR
    simdi = simdi or TR.istanbul_simdi()
    piy = r.get("piyasa") or {}
    xu = r.get("xu")
    endeks = sma50 = None
    if xu is not None and len(xu):
        c = xu["Close"].astype(float)
        endeks = _f(c.iloc[-1])
        sma50 = _f(c.rolling(50).mean().iloc[-1]) if len(c) >= 50 else None
    uygun = [{"sembol": z["sembol"], "kaynak": z.get("kaynak"), "giris": _f(z.get("giris")), "stop": _f(z.get("stop")),
              "tp1": _f(z.get("tp1")), "rr": _f(z.get("rr")), "rejim": z.get("rejim")}
             for z in (r.get("uygun") or [])[:KART_N]]
    return {"veri_gunu": None if r.get("tarih") is None else f"{pd.Timestamp(r['tarih']):%Y-%m-%d}",
            "yazildi": f"{simdi:%Y-%m-%d %H:%M}",
            "piyasa": {"durum": piy.get("durum"), "endeks": endeks, "sma50": sma50, "sma200": _f(piy.get("sma200"))},
            "n_liste": int(r.get("n_liste") or 0), "n_uygun": len(r.get("uygun") or []),
            "n_bekle": len(r.get("bekle") or []), "n_uzak": len(r.get("uzak") or []),
            "n_veri_yok": len(r.get("hatalar") or {}), "uygun": uygun, "liste_eski": bool(r.get("liste_eski"))}


def _liste_sembolleri():
    try:
        return set(json.loads((KOK / "bist50.json").read_text(encoding="utf-8"))["semboller"])
    except Exception:
        return None


def denetle(oz, semboller=None):
    """Özette yalnız beklenen alanlar ve türler var mı? Dönüş: sorun listesi (boşsa temiz).
    semboller: izin verilen hisseler (varsayılan bist50.json); uygun listesinde başka bir şey olamaz."""
    if not isinstance(oz, dict):
        return ["özet sözlük değil"]
    sorun = []
    fazla = set(oz) - OZET_ANAHTAR
    if fazla:
        sorun.append(f"beklenmeyen alan {sorted(fazla)}")
    sayi = (int, float, type(None))
    for k in ("veri_gunu", "yazildi"):
        v = oz.get(k)
        if v is not None and not isinstance(v, str):
            sorun.append(f"{k} metin değil")
    try:
        if oz.get("veri_gunu"):
            date.fromisoformat(oz["veri_gunu"])
        if oz.get("yazildi"):
            datetime.strptime(oz["yazildi"], "%Y-%m-%d %H:%M")
    except ValueError:
        sorun.append("tarih biçimi bozuk")
    for k in ("n_liste", "n_uygun", "n_bekle", "n_uzak", "n_veri_yok"):
        if not isinstance(oz.get(k, 0), int) or isinstance(oz.get(k, 0), bool):
            sorun.append(f"{k} tam sayı değil")
    if not isinstance(oz.get("liste_eski", False), bool):
        sorun.append("liste_eski doğru/yanlış değil")
    p = oz.get("piyasa")
    if p is not None:
        if not isinstance(p, dict):
            sorun.append("piyasa sözlük değil")
        else:
            if set(p) - PIYASA_ANAHTAR:
                sorun.append(f"piyasa: beklenmeyen alan {sorted(set(p) - PIYASA_ANAHTAR)}")
            if p.get("durum") not in DURUMLAR:
                sorun.append("piyasa: bilinmeyen durum")
            if any(not isinstance(p.get(k), sayi) or isinstance(p.get(k), bool) for k in ("endeks", "sma50", "sma200")):
                sorun.append("piyasa: sayı olmayan değer")
    uy = oz.get("uygun") or []
    if not isinstance(uy, list) or len(uy) > KART_N:
        sorun.append(f"uygun listesi en çok {KART_N} hisse olmalı")
        uy = []
    izin = semboller if semboller is not None else _liste_sembolleri()
    import tarayici as TR
    for z in uy:
        if not isinstance(z, dict) or set(z) - UYGUN_ANAHTAR:
            sorun.append(f"uygun: beklenmeyen alan {sorted(set(z) - UYGUN_ANAHTAR) if isinstance(z, dict) else z}")
            continue
        if izin is not None and z.get("sembol") not in izin:
            sorun.append(f"uygun: BIST 50 listesinde olmayan sembol {z.get('sembol')!r}")
        if z.get("kaynak") not in TR.NEDEN_UYGUN:
            sorun.append(f"uygun: bilinmeyen kaynak {z.get('kaynak')!r}")
        if any(not isinstance(z.get(k), sayi) or isinstance(z.get(k), bool) for k in ("giris", "stop", "tp1", "rr")):
            sorun.append("uygun: sayı olmayan değer")
        if z.get("rejim") not in REJIMLER:
            sorun.append(f"uygun: bilinmeyen rejim {z.get('rejim')!r}")
    return sorun


def ozet_yaz(oz, dosya=None):
    """Denetimden geçmezse yazmaz (ValueError). Yarım dosya kalmasın diye önce geçici dosyaya yazar."""
    sorun = denetle(oz)
    if sorun:
        raise ValueError("tarama özeti denetimi: " + "; ".join(sorun))
    dosya = Path(dosya or OZET)
    dosya.parent.mkdir(parents=True, exist_ok=True)
    gecici = dosya.with_suffix(".tmp")
    gecici.write_text(json.dumps(oz, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(gecici, dosya)
    return dosya


def ozet_oku(dosya=None):
    """Özet ya da None (dosya yok / bozuk / denetimden geçmiyor: sayfa 'kayıt yok' der, yanlış bilgi göstermez)."""
    try:
        oz = json.loads(Path(dosya or OZET).read_text(encoding="utf-8"))
    except Exception:
        return None
    return oz if not denetle(oz) else None


# ---------------------------------------------------------------- sayfa için görünüm
def beklenen_veri_gunu(simdi, durum=None, veri_gunu=None):
    """Şu an sitede olması gereken son tarama günü: akşam görevinin hedef akşamı (19:00 + 1 saat pay; hafta sonu Cuma).
    Akşam görevi o akşamı tamamladı ve aynı veri gününü yazdıysa (ör. resmî tatil: yeni mum yok) eldeki kayıt zaten en
    yenisidir → None. Görev başka (daha yeni) bir günü yazdıysa kayıt eskidir."""
    from olcum import aksam_gorevi as A
    slot = A.hedef_slot(simdi - TAZE_PAYI)
    bek = slot.date()
    if durum and A.tamamlandi_mi(durum, slot) and durum.get("veri_gunu"):
        dv = date.fromisoformat(durum["veri_gunu"])
        if veri_gunu is None or dv == veri_gunu:
            return None
        bek = max(bek, dv)          # görev daha yeni bir günü yazmış: o gün bekleniyordu
    return bek


def gorunum(oz, simdi, durum=None):
    """Bugün sayfasının ilk iki kutusu. oz: ozet_oku() (None olabilir). durum: aksam_durum.json içeriği.
    Dönüş: {var, eski, veri_gunu, beklenen, cumle, anlam, renk, sayim, uygun, uygun_yok, yazildi, liste_eski}."""
    import tarayici as TR
    if not oz:
        return {"var": False, "eski": False, "veri_gunu": None, "beklenen": None, "cumle": KAYIT_YOK_CUMLE,
                "anlam": "Akşam görevi her iş günü 19:00'dan sonra yazar.", "renk": "gray", "sayim": None,
                "uygun": [], "uygun_yok": None, "yazildi": None, "liste_eski": False}
    vg = date.fromisoformat(oz["veri_gunu"]) if oz.get("veri_gunu") else None
    bek = beklenen_veri_gunu(simdi, durum, vg)
    eski = vg is None or (bek is not None and vg < bek)
    p = oz.get("piyasa") or {}
    d = p.get("durum")
    e, s50, s200 = _sayi(p.get("endeks")), _sayi(p.get("sma50")), _sayi(p.get("sma200"))
    anlam = {"kirmizi": f"BIST100 {e}, 200 günlük ortalamasının ({s200}) altında. "
                        "Hisse kararları aşağıdaki listede.",
             "sari": f"BIST100 {e}: 200 günlük ortalamanın ({s200}) üstünde, ama 50 günlük ({s50}) zayıf. "
                     "Hisse kararları aşağıdaki listede.",
             "yesil": f"BIST100 {e}: 50 günlük ortalamanın ({s50}) üstünde ve ortalama yükseliyor. Bu tek başına "
                      "alım nedeni değildir; hisse kararları aşağıdaki listede.",
             None: "Endeks verisi alınamadı; borsanın geneli için bir şey söylenemez."}[d]
    uygun = []
    for z in oz.get("uygun") or []:
        neden = TR.NEDEN_UYGUN.get(z.get("kaynak"), "") + (" Piyasa temkinli: yarım boyut." if d == "sari" else "")
        uygun.append(dict(z, kod=kod(z["sembol"]), neden=neden, giris_y=_sayi(z["giris"], 2), stop_y=_sayi(z["stop"], 2),
                          tp1_y=_sayi(z["tp1"], 2), rr_y=TR.rr_yaz(z["rr"]), kart_notu=kart_notu(z)))
    yz = oz.get("yazildi")
    return {"var": True, "eski": eski, "veri_gunu": vg, "beklenen": bek, "cumle": DURUM_CUMLE[d], "anlam": anlam,
            "renk": RENK[d], "sma50": p.get("sma50"), "sma200": p.get("sma200"), "sayim": TR.ozet_cumlesi(oz["n_liste"], oz["n_uygun"], oz["n_bekle"]),
            "n_uygun": oz["n_uygun"], "n_bekle": oz["n_bekle"], "uygun": uygun[:KART_N],
            "uygun_yok": None if oz["n_uygun"] else TR.UYGUN_YOK,
            "yazildi": datetime.strptime(yz, "%Y-%m-%d %H:%M") if yz else None, "liste_eski": bool(oz.get("liste_eski"))}


GUN_ESIK = ((.02, "sert yükseldi"), (.005, "yükseldi"), (-.005, "yatay"), (-.02, "düştü"))


def gun_sozu(d):
    """Endeksin o günkü değişimi tek sözle. %2 eşiği alım sebeplerindeki "borsanın geneli güçlü" ile aynıdır (kurum/sebep.PIYASA_GUN)."""
    return "yatay" if abs(d) < .005 else next((s for e, s in GUN_ESIK[:2] if d >= e), None) or ("sert düştü" if d <= -.02 else "düştü")


def sert_gun_gecmisi():
    """Borsa düşüş dönemindeyken gelen sert yükseliş gününün geçmişi, ölçüm dosyasından (RAPOR_55, T27). Dosya yoksa boş."""
    from kurum import olasilik
    r = (olasilik.sebep_sinavi().get("T27") or {}).get("donem")
    if not r:
        return ""
    n = sum(v["n"] for v in r.values())
    k = round(10 * sum(v["n"] * v["kazanan"] for v in r.values()) / n)
    return f"Geçmişte düşüş döneminde gelen böyle {n} günden sonraki 10 günde endeks, 10 kerenin yaklaşık {k} tanesinde yükseldi. Bu, öteki günlerden belirgin farklı değildi; tek gün dönüşü kanıtlamaz."


def canli_gorunum(g, c, simdi):
    """Görünümün başına endeksin o günkü hareketini koyar (29.12.2026, kullanıcı: "BIST bugün çok arttı, açılışta piyasa kırmızı diyor"). g: gorunum(), c: veri.canli_gun("XU100.IS").
    Uzun vadeli yön ikinci cümlede kalır; ikisi ayrı sorudur. Fiyat yoksa ya da kayıttan eskiyse g olduğu gibi döner."""
    if not g or not c or not c.get("onceki") or not c.get("Close") or c["gun"] > simdi.date() or (g["veri_gunu"] and c["gun"] < g["veri_gunu"]):
        return g
    d, f = c["Close"] / c["onceki"] - 1, c["Close"]
    soz, acik = gun_sozu(d), c["gun"] == simdi.date() and (simdi.hour, simdi.minute) < (18, 30)
    ne = "bugün" if c["gun"] == simdi.date() else f"{c['gun']:%d.%m} günü"
    yuzde = f"%{'+' if d >= 0 else '−'}{_sayi(abs(100 * d), 2)}"
    bas = f"Borsa {ne} {'şu ana kadar ' if acik else ''}{soz} ({yuzde})."
    s50, s200 = g.get("sma50"), g.get("sma200")
    if not g["var"] or s200 is None:
        return dict(g, cumle=bas, anlam=g["cumle"], renk="green" if d >= .005 else "red" if d <= -.005 else "gray")
    uzun = "yukarı" if f > s200 else "aşağı"
    ters = (d >= .005 and f <= s200) or (d <= -.005 and f > s200)
    yer = lambda s: "üstünde" if f > s else "altında"
    ort = f"BIST 100 {_sayi(f)}: " + (f"50 günlük ortalamasının ({_sayi(s50)}) {yer(s50)}, " if s50 is not None else "") + f"200 günlük ortalamasının ({_sayi(s200)}) {yer(s200)}."
    return dict(g, cumle=f"{bas} Uzun vadeli yönü {'hâlâ ' if ters else ''}{uzun}.", anlam=ort + (f" {sert_gun_gecmisi()}".rstrip() if d >= .02 and f <= s200 else ""),
                renk="orange" if ters else "green" if f > s200 and (s50 is None or f > s50) else "orange" if f > s200 or abs(d) < .005 and s50 is not None and f > s50 else "red")


def kart_notu(z):
    """PLAN.md 40: taramanın UYGUN dediği hisse Özet kartında başka durumda görünebilir; fark adıyla yazılır, gizlenmez.
    Dönüş: tek cümle ya da None."""
    import karar_dili as KD
    if z.get("kaynak") != "kisa":
        import trader_kurulum as T
        return (f"Bu aday {T.AD.get(z.get('kaynak'), z.get('kaynak'))} kurulumundan; hisse kartındaki kısa vade planı "
                "başka bir okuma, orada farklı durum görebilirsin.")
    rj = z.get("rejim")
    esik = KD.REJIM_ESIK.get(rj, KD.REJIM_ESIK[None]) if "rejim" in z else None
    if rj == "OYNAK":
        return "Hisse aşırı oynak rejimde: hisse kartında yeni kısa vade girişi yok (Uzak Dur)."
    if esik and z.get("rr") is not None and float(z["rr"]) < esik:
        return (f"Rejim {KD.REJIM_AD[rj]}: hisse kartında kısa vade eşiği 1 : {_sayi(esik, 1)}, bu adayın R/Ö'sü altında "
                "kaldığı için orada Uzak Dur.")
    return None


def eski_uyarisi(g, aksam_uyari=None):
    """Kayıt eskiyse tek cümle (tarih açıkça); değilse None. aksam_uyari: aksam_gorevi.aksam_uyarisi() (son hata)."""
    if not g["var"] or not g["eski"]:
        return None
    m = (f"Kayıt eski: son tarama {tarih_yaz(g['veri_gunu'])} kapanışına ait"
         + (f", {tarih_yaz(g['beklenen'])} kapanışı bekleniyordu" if g.get("beklenen") else "") + ". Aşağıdakiler o güne göre.")
    if aksam_uyari and "Son deneme" in aksam_uyari:
        m += " " + aksam_uyari[aksam_uyari.index("Son deneme"):]
    return m


def ilk5(bugun, kayit, defter, simdi=None, durum=None):
    """Aylık ilk-5 (degisim.gecerli_liste ile aynı kural). Dönüş: {kodlar, kesin, tarih, degisim, cumle, eski} ya da None."""
    import degisim as DG
    g = DG.gecerli_liste(bugun, kayit, defter)
    if not g:
        return None
    eski = False
    if not g["kesin"] and simdi is not None:
        bek = beklenen_veri_gunu(simdi, durum, g["tarih"].date())
        eski = bek is not None and g["tarih"].date() < bek
    return {"kodlar": [kod(s) for s in g["liste"]], "kesin": g["kesin"], "tarih": g["tarih"], "degisim": g["degisim"],
            "cumle": ilk5_cumlesi(g), "eski": eski}


def ilk5_cumlesi(g):
    """Kesin / önizleme cümlesi (Bugün ve Araçlar → Ay sonu aynı cümleyi kullanır)."""
    if g["kesin"]:
        return (f"Bu ayın listesi kesin: {tarih_yaz(g['tarih'])} kapanışında seçildi. İşlemler ertesi iş günü açılışta "
                f"yapılır; liste {tarih_yaz(g['degisim'])} kapanışına kadar değişmez.")
    return (f"Bu bir önizleme: liste {tarih_yaz(g['tarih'])} kapanışına göre. Kesin liste {tarih_yaz(g['degisim'])} "
            "kapanışında belirlenir ve ertesi iş günü açılışta uygulanır. O güne kadar liste değişebilir; şimdi işlem yapma.")


ILK5_KANIT = "Kısmi kanıt: 2023-2024'te endeksi geçemedi (RAPOR_30)."
HARITA_BASLIK = "Harita, işlem önerisi değil"


def ilk5_karti(sembol, g):
    """Özet kartları için gösterim önceliği (yeni sinyal değil). g: degisim.gecerli_liste() (Bugün sayfasıyla aynı
    liste ve aynı kesin / önizleme kuralı). Hisse bu listede değilse None.
    Dönüş: {sira, n, kesin, baslik, durum, kanit, elinde}. Önizlemede "al" denmez."""
    if not g or sembol not in g["liste"]:
        return None
    sira = g["liste"].index(sembol) + 1
    n = len(g["liste"])
    if g["kesin"]:
        durum = (f"Liste kesin ({tarih_yaz(g['tarih'])} kapanışında seçildi). Sonraki değişim: "
                 f"{tarih_yaz(g['degisim'])} kapanışı.")
    else:
        durum = (f"Liste önizleme ({tarih_yaz(g['tarih'])} kapanışına göre), değişebilir; şimdi işlem yapma. "
                 f"Sonraki değişim: {tarih_yaz(g['degisim'])} kapanışı.")
    return {"sira": sira, "n": n, "kesin": g["kesin"], "baslik": f"Aylık ilk {n}'te: {sira}. sıra",
            "durum": durum, "kanit": ILK5_KANIT,
            "elinde": ("Aylık kuralla aldıysan", f"Kural: ay sonunda listeden çıkarsa sat. Sonraki bakış: "
                                                 f"{tarih_yaz(g['degisim'])} kapanışı.")}


def ara_kodu(metin):
    """Arama kutusu: ' thyao ' → 'THYAO'; boş ya da anlamsızsa None."""
    m = (metin or "").strip().upper().replace(" ", "")
    return m if m and len(m) <= 20 and all(ch.isalnum() or ch in ".-=^" for ch in m) else None


def main(argv=None):
    """python -m bugun --yaz : taramayı (önbellekli) çalıştırıp yalnızca Bugün özetini yazar (defterlere dokunmaz)."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if "--yaz" in argv:
        import tarayici as TR
        r = TR.tam_tarama()
        print(f"Yazıldı: {ozet_yaz(ozet_olustur(r))} ({r['ozet']})")
        return
    oz = ozet_oku()
    print(json.dumps(oz, ensure_ascii=False, indent=1) if oz else "Tarama özeti yok.")


if __name__ == "__main__":
    main()
