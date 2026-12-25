"""Akşam görevinin Telegram bildirimi: kapanmış günlük mumda olan olayları kısa mesajla haber verir.

Kimin için: takip listendeki hisseler (takip.csv'de elde kalanlar + telegram_ayar.json'daki "takip_ek") ve o akşam
BIST 50 taramasında UYGUN çıkanlar. Ayrıca aylık ilk-5 listesi kesinleşip değişince tek mesaj.

Olaylar (yeni kural YOK; panelde zaten görünen seviyeler okunur):
  iptal    Fikir iptal oldu: planlı kartta dünkü İPTAL çizgisinin altında günlük kapanış (grafik ve anlatımdaki sayı).
  ilk5     Aylık ilk 5 listesi değişti: ay sonu kapanışında kesinleşen liste bir öncekinden farklı (degisim.gecerli_liste).
  kilit    Kilit direnç kapanışla geçildi: dün kilit direncin üstünde değilken bugün üstünde kapanış (grafikteki
           KİLİT DİRENÇ; plansız kartta bu çizgi aynı zamanda İPTAL, tek mesaj).
  tepki    Destek bölgesine geldi: dün bölgenin üstündeydi, bugün gün içinde bölgeye indi, kapanış bölgenin altına inmedi.
           RAPOR_34'te hiçbir seviye türü geçmediği için panel bu bölgeye "harita seviyesi" der; mesaj da öyle der.
  kurulum  TRADER kurulumu (K1–K4) bugün oluştu (dün yoktu).
  tarama   BIST 50 taraması hisseyi UYGUN gördü (kısa vade planı; K1–K4 kaynaklıysa "kurulum" sayılır).
Seviyeler: iptal ve kilit, grafik ve anlatımdaki sade harita (bildirim.harita: karar katmanının gösterdiği kart →
islem_plani.anlatim_seviyeleri); tepki, Özet'in dört satırı (seviye_ozeti.hesapla).

Kurallar:
  - Yalnız kapanmış günlük mum (tarayici.kapanmamisi_at: BIST 18:30 öncesi bugünün mumu atılır). İşlem en erken ertesi iş
    günü açılışında yazılır.
  - Testi geçmeyen kuraldan gelen mesaj "gözlem"dir, AL/SAT sinyali değildir; mesajda kanıt seviyesi yazar
    (geçti / kısmi / ölçülmedi / tutmadı).
  - "tepki" olayı, tepki ölçümünü geçen seviye türü yoksa (RAPOR_34: yok) GÖNDERİLMEZ: deftere "sessiz" diye yazılır,
    günlük 5 sınırına sayılmaz, o hissenin başka mesajını da engellemez.
  - Günde en fazla 5 mesaj (öncelik: iptal, ilk5, kilit, tepki, kurulum, tarama). Sığmayanlar deftere "sınır" diye yazılır.
  - Aynı olay (aynı anahtar: tür + hisse + seviye) 30 gün içinde ikinci kez gönderilmez; aynı hissede aynı tür olay
    (seviyeler birbirine yakın olduğu için) 7 gün içinde yeniden gönderilmez; bir hisse için günde tek mesaj (en
    öncelikli olay). Olay yoksa mesaj yok.
  - Her olay bildirim_defteri.csv'ye yazılır (kişisel: takip listesinden türer, .gitignore'da, GitHub'a gitmez);
    10 işlem günü sonra (ilk-5'te 21) "sonra ne oldu" aynı satıra eklenir.

Gizlilik: bot anahtarı YALNIZ yerel telegram_anahtar.txt dosyasında durur (.gitignore: telegram*.txt). Kod, log, defter
ve ekrana yazılmaz; dosya git tarafından dışarıda tutulmuyorsa gönderim yapılmaz. Gönderim varsayılan KAPALI
(telegram_ayar.json → "gonder": false); kapalıyken olaylar yine deftere "kapalı" diye yazılır.

Kullanım:
  python -m bildirim --durum                 ayarlar, anahtar dosyası denetimi (anahtar gösterilmez), bugünkü sayı
  python -m bildirim --ornek BIMAS KCHOL     son 30 günde bu hisselerde çıkacak mesajlar (hiçbir şey göndermez/yazmaz)
  python -m bildirim --sohbet-bul            bota yazdığın mesajdan sohbet numaranı bulur, telegram_ayar.json'a yazar
  python -m bildirim --deneme-mesaji         tek bir deneme mesajı gönderir (gönderim kapalıyken de, yalnız elle)
  python -m bildirim --gonderim ac|kapat     akşam görevinde gerçek gönderimi açar / kapatır
  python -m bildirim --tablo                 "Şarta en yakın hisseler" mesajını gösterir (göndermez)
  python -m bildirim --tablo-gonder          aynı mesajı şimdi gönderir
  python -m bildirim --tablo-gonderim ac|kapat   akşam tablosunu açar / kapatır (olay bildirimlerinden ayrı; varsayılan açık)
  python -m bildirim --sonuc                 defterdeki eski bildirimlerin sonucunu günceller
Yatırım tavsiyesi değildir.
"""
import csv
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

KOK = Path(__file__).resolve().parent
DEFTER = KOK / "bildirim_defteri.csv"
ANAHTAR = KOK / "telegram_anahtar.txt"      # .gitignore: telegram*.txt
AYAR = KOK / "telegram_ayar.json"           # .gitignore: telegram*.json
TABLO_DURUM = KOK / "telegram_tablo.json"   # .gitignore: telegram*.json; en son hangi günün tablosu gitti
TAKIP = KOK / "takip.csv"
XU = "XU100.IS"

GUNLUK_SINIR = 5
TEKRAR_GUN = 30           # aynı anahtar bu kadar gün içinde yeniden gönderilmez
TUR_ARA_GUN = 7           # aynı hissede aynı tür olay (seviye biraz kaysa da) bu kadar gün içinde yeniden gönderilmez
YAKIN_ATR = 0.5           # destek bölgesine geliş: kapanış bölgenin üstünden en çok bu kadar ATR (Özet ile aynı)
SONUC_GUN = 10            # hisse olaylarında "sonra ne oldu" ufku (işlem günü)
ILK5_SONUC_GUN = 21       # aylık liste: bir ay
MIN_GUN = 260             # islem_plani / K1–K4 için en az bu kadar gün (tarayıcı ile aynı)
TAVSIYE = "Yatırım tavsiyesi değildir."
GOZLEM = "Bu bir gözlem, AL/SAT sinyali değil."

TUR_AD = {"iptal": "Fikir iptal oldu", "ilk5": "Aylık ilk 5 listesi değişti", "kilit": "Kilit direnç kapanışla geçildi",
          "tepki": "Tepki bölgesine geldi", "kurulum": "TRADER kurulumu oluştu",
          "tarama": "BIST 50 taramasında uygun"}
HARITA_AD = "Destek bölgesine geldi (harita seviyesi)"
ONCELIK = {"iptal": 0, "ilk5": 1, "kilit": 2, "tepki": 3, "kurulum": 4, "tarama": 5}
KANIT_AD = {"gecti": "geçti", "kismi": "kısmi", "olculmedi": "ölçülmedi", "tutmadi": "tutmadı"}
KAYNAK_AD = {"takip": "takip listende", "tarama": "BIST 50 taraması", "liste": "aylık sıralama"}

# defter durumları: gonderildi | kapali (gönderim kapalı, gönderilecekti) | sinir (günlük 5 doldu) | hata (gönderilemedi)
#                   | sessiz (testi geçmeyen tepki: hiç gönderilmez, yalnız kayıt)
SESSIZ = "sessiz"
ENGELLEYEN = ("gonderildi", "kapali", "sinir")      # bunlardan biri varsa aynı anahtar 30 gün yeniden gönderilmez
SAYILAN = ("gonderildi", "kapali")                  # günlük 5 sınırına sayılan
ALAN = ["kayit", "veri_gunu", "anahtar", "tur", "sembol", "kaynak", "durum", "kapanis", "giris_sarti", "iptal",
        "iptal_sayi", "hedef", "hedef_sayi", "rr", "piyasa", "kanit", "liste", "mesaj", "sonuc", "sonuc_getiri",
        "sonuc_endeks", "sonuc_tarih"]
ANAHTAR_BICIM = re.compile(r"^\d{5,12}:[A-Za-z0-9_-]{30,}$")


def istanbul_simdi():
    return (datetime.now(timezone.utc) + timedelta(hours=3)).replace(tzinfo=None)


def _f(x):
    import ozet as O
    return O._f(None if x is None else float(x))


def _rr_yaz(rr):
    return "hesaplanamadı" if rr is None else f"1 : {rr:.1f}".replace(".", ",")


def _yuzde(x):
    return "—" if x is None else f"%{x * 100:+.1f}".replace(".", ",").replace("-", "−")


def kod(s):
    return str(s).replace(".IS", "")


def _tarih(g):
    return f"{pd.Timestamp(g):%d.%m.%Y}"


# ---------------------------------------------------------------- kanıt seviyesi (ölçüm dosyalarından)
def _json(ad):
    try:
        return json.loads((KOK / "olcum" / "sonuclar" / ad).read_text(encoding="utf-8"))
    except Exception:
        return None


def kanit_oku():
    """{tür: (kod, kısa not)}; kurulum için ayrıca {'K1': (...), ...}. Kod: gecti | kismi | olculmedi | tutmadi."""
    out = {}
    st = _json("seviye_tepki.json")
    if st is None:
        out["tepki"] = ("olculmedi", "Seviyelerin tepki gücü henüz ölçülmedi")
    elif st.get("gecen"):
        out["tepki"] = ("gecti", "Bu seviye türü tepki ölçümünü geçti (RAPOR_34)")
    else:
        out["tepki"] = ("tutmadi", "Panel seviyeleri sahte seviyeden belirgin iyi değil (RAPOR_34)")
    ip = _json("islem_plani_istatistik.json")
    gk = (((ip or {}).get("gecti") or {}).get("kisa") or {})
    if ip is None:
        out["kilit"] = out["iptal"] = ("olculmedi", "İşlem planı henüz ölçülmedi")
    else:
        out["kilit"] = (("gecti", "Kırılımda al durumu testi geçti (RAPOR_28)") if gk.get("kirilimda_al") else
                        ("tutmadi", "İşlem planının kırılım durumu testi geçmedi (RAPOR_28)"))
        out["iptal"] = ("tutmadi", "Bu seviyeler işlem planından; plan testi geçmedi (RAPOR_28, RAPOR_34)")
    tk = _json("trader_kurulum_istatistik.json")
    for k in ("K1", "K2", "K3", "K4"):
        kr = ((tk or {}).get("karar") or {}).get(k)
        if tk is None or kr is None:
            out[k] = ("olculmedi", "TRADER kurulumu henüz ölçülmedi")
        elif kr == "gecti":
            out[k] = ("gecti", "Kurulum geçmiş testte tuttu (RAPOR_TRADER)")
        else:
            out[k] = ("tutmadi", "TRADER kurulumları testi geçmedi: az işlem, endeksin gerisinde (RAPOR_TRADER)")
    tr = _json("tarayici.json")
    out["tarama"] = (("olculmedi", "BIST 50 tarayıcı henüz ölçülmedi") if tr is None else
                     ("gecti", "BIST 50 tarayıcı testi geçti (RAPOR_32)") if tr.get("gecti") else
                     ("tutmadi", "BIST 50 tarayıcı testi geçmedi (RAPOR_32)"))
    sr = _json("siralama.json")
    out["ilk5"] = (("olculmedi", "Aylık sıralama henüz ölçülmedi") if sr is None else
                   ("kismi", "Testi geçti ama 2023–2024'te endeksi geçemedi (RAPOR_30)") if sr.get("gecti") else
                   ("tutmadi", "Aylık sıralama testi geçmedi"))
    return out


def kanit_satiri(kanit):
    k, notu = kanit
    s = f"Kanıt: {KANIT_AD[k]}: {notu}."
    if k in ("tutmadi", "olculmedi"):
        s += " " + GOZLEM
    return s


# ---------------------------------------------------------------- seviyeler (Özet ile aynı kaynak)
def harita(d, sembol, s, k, har, tc, piyasa=None):
    """Grafik ve anlatımdaki sade harita (panel: ozet_v2_ust): karar katmanı planı gösteriyorsa kart, göstermiyorsa
    plansız kart; seviyeler islem_plani.anlatim_seviyeleri. Dönüş: {kilit, iptal, iptal_yon, plan, sonraki}.
    plan=True: iptal = planın İPTAL çizgisi (altında kapanış). plan=False: grafikte tek çizgi 'KİLİT DİRENÇ · İPTAL'
    (iptal = kilit, üstünde kapanış bekleme fikrini bitirir; mesajı kilit olayıdır). Kayıp freni (kişisel işlem
    günlüğü) burada yok: geçmiş günler için bilinmez."""
    import enstruman as E
    import gecerlilik as G
    import islem_plani as P
    import karar_dili as KD
    import yapi_motoru as YM
    pr = E.profil(sembol)
    k = P.spot_gorunumu(k, pr)
    uh = P.plan_hesapla(d, tc, P.UZUN, bist=True, sembol=sembol, harita=har)
    u = P.kart(uh, d, True, sembol, olasilik=False)
    u["haftalik_yapi"], u["weinstein"] = P.haftalik_yapi(d), P.weinstein(d)
    vd = E.veri_durumu(d, sembol)
    try:
        y = YM.oku(d, bist=True) if vd["tamam"] else None
    except Exception:
        y = None
    kd = KD.karar(k, pr, vd, G.denetle(k, None, d.index[-1]), uzun=u, yapi=y, rejim=KD.rejim_oku(d), piyasa=piyasa)
    gk = k if kd["plan_goster"] else dict(k, plan=None)
    sv = P.anlatim_seviyeleri(gk, s["destekler"], s["direncler"], P.tepki_gecen())
    return {"kilit": sv["kilit"], "iptal": sv["iptal"], "iptal_yon": sv["iptal_yon"], "plan": bool(sv["plan"]),
            "sonraki": sv["asagi"][1], "destek_ad": sv["destek_ad"], "destek": sv["destek"]}


def seviye(d, sembol, piyasa=None):
    """seviye_ozeti.hesapla (Özet'in dört satırı: tepki olayı) + 'harita' (grafik/anlatım: iptal ve kilit olayları).
    Dönüş: {ad, alt, ust, bolge, fiyat, kilit, sonraki, iptal, rr, kosul, ..., harita} ya da yalnız {harita}."""
    import islem_plani as P
    import seviye_ozeti as SO
    from seviyeler import trend_cizgileri
    try:
        tc = trend_cizgileri(d)
    except Exception:
        tc = None
    har = P.ortak_harita(d, tc)
    s = P.plan_hesapla(d, tc, P.KISA, bist=True, sembol=sembol, harita=har)
    k = P.kart(s, d, True, sembol, olasilik=False)
    out = SO.hesapla(k, s, piyasa) or {}
    try:
        out["harita"] = harita(d, sembol, s, k, har, tc, piyasa)
    except Exception:
        out["harita"] = None
    return out


def _rr(giris, stop, hedef):
    import seviye_ozeti as SO
    return SO.rr_net(giris, stop, hedef)


def _olay(tur, sembol, kaynak, gun, kapanis, ne, giris, iptal, iptal_sayi, hedef, hedef_sayi, rr, anahtar, kanit,
          baslik=None, liste=""):
    return {"tur": tur, "sembol": sembol, "kaynak": kaynak, "veri_gunu": f"{pd.Timestamp(gun):%Y-%m-%d}",
            "kapanis": kapanis, "ne": ne, "giris": giris, "iptal": iptal, "iptal_sayi": iptal_sayi, "hedef": hedef,
            "hedef_sayi": hedef_sayi, "rr": rr, "anahtar": anahtar, "kanit": kanit, "baslik": baslik or TUR_AD[tur],
            "liste": liste}


def seviye_olaylari(sembol, d, h0, h1, kanit, kaynak="takip"):
    """Dün (h0) ve bugün (h1) seviye özetinden olaylar. d: gösterge kolonlu, bugünle biten veri."""
    out = []
    if h0 is None or len(d) < 2:
        return out
    c0, c1 = float(d["Close"].iloc[-2]), float(d["Close"].iloc[-1])
    lo = float(d["Low"].iloc[-1])
    gun = d.index[-1]
    # iptal ve kilit direnç: grafikteki sade harita (dünkü İPTAL ve KİLİT DİRENÇ çizgileri)
    m0 = h0.get("harita") or {}
    m1 = (h1 or {}).get("harita") or {}
    # fikir iptal: yalnız planlı kartta; dün İPTAL çizgisinin üstünde ya da üstünde, bugün altında kapanış
    ip = m0.get("iptal")
    if m0.get("plan") and m0.get("iptal_yon") == -1 and ip is not None and c0 >= ip > c1:
        out.append(_olay(
            "iptal", sembol, kaynak, gun, c1,
            f"Kapanış {_f(c1)}, dünkü planın İPTAL çizgisi {_f(ip)} altında: fikir iptal.",
            f"Yeni giriş yok. Yeniden bakmak için {_f(ip)} üstüne geri günlük kapanış gerekir.",
            f"Oldu: {_f(ip)} altında günlük kapanış.", ip,
            (f"Kırılırsa sıradaki seviye {m0['sonraki']}" if m0.get("sonraki") else "Aşağıda yakın güçlü seviye yok"),
            None, None, f"iptal|{sembol}|{_f(ip)}", kanit["iptal"]))
    # kilit direnç: dün altında, bugün üstünde kapanış (plansız kartta bu çizgi aynı zamanda İPTAL: bekleme fikri biter)
    kil = m0.get("kilit")
    if kil is not None and c0 <= kil < c1:
        hd = m1.get("kilit") if m1.get("kilit") is not None and m1["kilit"] > c1 else None
        ek = "" if m0.get("plan") else " Grafikte bu çizgi 'KİLİT DİRENÇ · İPTAL': bekleme fikri bitti."
        out.append(_olay(
            "kilit", sembol, kaynak, gun, c1,
            f"Kapanış {_f(c1)}; dünkü kilit direnç {_f(kil)} günlük kapanışla geçildi.{ek}",
            f"Kapanış {_f(kil)} üstünde kalmalı; işlem en erken ertesi iş günü açılışında.",
            f"{_f(kil)} altına geri günlük kapanış (sahte kırılım).", kil,
            (f"{_f(hd)} (sıradaki kilit direnç)" if hd is not None else "Yakın güçlü direnç yok"), hd,
            _rr(c1, kil, hd), f"kilit|{sembol}|{_f(kil)}", kanit["kilit"]))
    # destek bölgesine geliş: dün bölgenin üstünde, bugün gün içi bölgeye indi, kapanış bölgenin altına inmedi
    a = float(d["ATR"].iloc[-1]) if "ATR" in d else 0.0
    yakin = a > 0 and c1 <= h0.get("ust", 0) + YAKIN_ATR * a
    if h0.get("ust") is not None and c0 > h0["ust"] and lo <= h0["ust"] and c1 >= h0["alt"] and yakin:
        k_ = h1["kosul"] if h1 and h1.get("kosul") else h0["kosul"]
        tut = sum(bool(v) for v in k_.values())
        gecti = kanit["tepki"][0] == "gecti"
        out.append(_olay(
            "tepki", sembol, kaynak, gun, c1,
            f"Fiyat {h0['bolge']} {h0['ad']}ne indi (gün içi en düşük {_f(lo)}), kapanış {_f(c1)} bölgenin altına inmedi.",
            (f"'İyi fiyat' şartları (bölgeye yakınlık, maliyet sonrası R/Ö en az 1 : 2, piyasa kırmızı değil): şu an "
             f"{tut}/3 tutuyor. Tutsa bile işlem en erken ertesi iş günü açılışında."),
            f"{_f(h0['alt'])} altında günlük kapanış.", h0["alt"],
            (f"{_f(h0['kilit'])} (kilit direnç)" if h0.get("kilit") is not None else "Yakın kilit direnç yok"),
            h0.get("kilit"), _rr(c1, h0["alt"], h0.get("kilit")), f"tepki|{sembol}|{h0['bolge']}", kanit["tepki"],
            baslik=TUR_AD["tepki"] if gecti else HARITA_AD))
    return out


def kurulum_olaylari(sembol, hd, t, kanit, kaynak="takip"):
    """t günü oluşan (t−1'de olmayan) K1–K4 kurulumları. hd: trader_kurulum.hazirla()."""
    import trader_kurulum as T
    bugun = T.kurulumlar_t(hd, t)
    dun = {z["kod"] for z in T.kurulumlar_t(hd, t - 1)} if t > 0 else set()
    out = []
    for z in bugun:
        if z["kod"] in dun:
            continue
        out.append(kurulum_olayi(sembol, z, kanit, kaynak))
    return out


def kurulum_olayi(sembol, z, kanit, kaynak):
    """z: {kod, ad, tarih, giris, stop, tp1, rr, not} (trader_kurulum ya da tarama satırı)."""
    import trader_kurulum as T
    ad = z.get("ad") or T.AD.get(z["kod"], z["kod"])
    notu = f" ({z['not']})" if z.get("not") else ""
    return _olay(
        "kurulum", sembol, kaynak, z["tarih"], z["giris"],
        f"{z['kod']} {ad} kurulumu oluştu{notu}. Kapanış {_f(z['giris'])}.",
        "Kurulum kuralı: ertesi iş günü açılışında, kapanış fiyatı civarından.",
        f"{_f(z['stop'])} (zarar kes).", z["stop"], f"{_f(z['tp1'])} (ilk hedef)", z["tp1"],
        None if z.get("rr") is None else float(z["rr"]), f"kurulum|{sembol}|{z['kod']}|{_f(z['stop'])}",
        kanit.get(z["kod"], ("olculmedi", "TRADER kurulumu henüz ölçülmedi")), baslik=f"{TUR_AD['kurulum']} ({z['kod']})")


def hisse_olaylari(sembol, x, piyasa, kanit, kaynak="takip"):
    """Kapanmış mumlarla biten OHLCV'den bugünkü olaylar (seviye + kurulum)."""
    import trader_kurulum as T
    from gostergeler import gostergeler
    if x is None or len(x) < MIN_GUN:
        return []
    d = gostergeler(x)
    h0 = seviye(d.iloc[:-1], sembol, piyasa)
    h1 = seviye(d, sembol, piyasa)
    out = seviye_olaylari(sembol, d, h0, h1, kanit, kaynak)
    hd = T.hazirla(d)
    out += kurulum_olaylari(sembol, hd, len(hd) - 1, kanit, kaynak)
    if out and str(sembol).endswith(".IS"):
        am = analiz_metni(sembol, x)
        for o in out:
            o["analiz"] = am
    return out


def tarama_olaylari(tarama, kanit):
    """Taramanın UYGUN listesi. Kaynağı K1–K4 olan 'kurulum' sayılır (aynı hisse takipte de olsa tek anahtar)."""
    out = []
    import tarayici as TR
    for z in (tarama or {}).get("uygun") or []:
        s, kay = z["sembol"], z.get("kaynak")
        g, st, tp, rr = (None if z.get(k) is None else float(z[k]) for k in ("giris", "stop", "tp1", "rr"))
        gun = z.get("tarih") if z.get("tarih") is not None else tarama.get("tarih")
        if kay in ("K1", "K2", "K3", "K4"):
            out.append(kurulum_olayi(s, {"kod": kay, "tarih": gun, "giris": g, "stop": st, "tp1": tp, "rr": rr},
                                     kanit, "tarama"))
            continue
        out.append(_olay(
            "tarama", s, "tarama", gun, z.get("fiyat") or g,
            TR.NEDEN_UYGUN.get(kay, "Tarama uygun gördü.") + (" " + z["neden"] if z.get("neden") and
                                                              z["neden"] != TR.NEDEN_UYGUN.get(kay) else ""),
            f"Giriş {_f(g)} civarı; işlem en erken ertesi iş günü açılışında.", f"{_f(st)} (zarar kes).", st,
            f"{_f(tp)} (ilk hedef)", tp, rr, f"tarama|{s}|{kay}|{_f(st)}", kanit["tarama"]))
    return out


def ilk5_olayi(bugun, kayit, defter, kanit):
    """Ay sonu kapanışında kesinleşen liste bir öncekinden farklıysa tek olay. Önizleme (kesin değil) olay sayılmaz.
    kayit: siralama.json; defter: siralama_defteri.csv DataFrame'i."""
    import degisim as DG
    g = DG.gecerli_liste(bugun, kayit, defter)
    if not g or not g["kesin"]:
        return None
    yeni = list(g["liste"])
    d = defter.copy()
    d["t"] = pd.to_datetime(d["veri_gunu"]).dt.normalize()
    once = d[d["t"] < g["tarih"]]
    eski = list(once[once["t"] == once["t"].max()].sort_values("sira")["sembol"]) if len(once) else []
    if eski == yeni:
        return None
    giren = [s for s in yeni if s not in eski]
    cikan = [s for s in eski if s not in yeni]
    k = lambda xs: ", ".join(kod(s) for s in xs) or "yok"
    ne = (f"{_tarih(g['tarih'])} kapanışında yeni liste: {k(yeni)}. Giren: {k(giren)}. Çıkan: {k(cikan)}."
          if eski else f"{_tarih(g['tarih'])} kapanışında ilk kesin liste: {k(yeni)}.")
    return _olay("ilk5", "ILK5", "liste", g["tarih"], None, ne,
                 "Kural: listeden çıkanı sat, boşalan yere eşit parayla gireni al; işlemler ertesi iş günü açılışında.",
                 f"Ay içinde iptal yok; liste {_tarih(g['degisim'])} kapanışına kadar değişmez.", None,
                 "Hedef fiyat yok: liste bir ay tutulur, endeksi geçmek amaçlanır.", None, None,
                 f"ilk5|{g['tarih']:%Y-%m-%d}", kanit["ilk5"], liste=",".join(yeni))


# ---------------------------------------------------------------- mesaj
def analiz_metni(sembol, d, endeks=None, evren=None):
    """SARTNAME 3: tek motorun Telegram özeti (analiz_ekran.telegram_metni). Hesaplanamazsa None."""
    try:
        import analiz_ekran as AE
        import analiz_motoru as AM
        a = AM.analiz_et(sembol, d, endeks, evren, benzer=False)
        return AE.telegram_metni(a) if a is not None else None
    except Exception:
        return None


def mesaj(o, piyasa_ad):
    """Tek bildirim metni (düz metin, Telegram biçimlendirmesi yok). o['analiz'] varsa tek motorun özeti eklenir."""
    bas = (f"{kod(o['sembol'])} · " if o["tur"] != "ilk5" else "") + o["baslik"]
    alt = f"{_tarih(o['veri_gunu'])} kapanışı (kapanmış günlük mum) · {KAYNAK_AD.get(o['kaynak'], o['kaynak'])}"
    rr = ("uygulanmaz" if o["tur"] in ("iptal", "ilk5") else _rr_yaz(o["rr"]) +
          (" (maliyet sonrası, kapanışa göre)" if o["tur"] in ("kilit", "tepki") and o["rr"] is not None else ""))
    satir = [bas, alt, "",
             f"Ne oldu: {o['ne']}",
             f"Giriş şartı: {o['giris']}",
             f"İptal seviyesi: {o['iptal']}",
             f"Hedef: {o['hedef']}",
             f"Risk/ödül: {rr}",
             f"Piyasa ışığı: {piyasa_ad}",
             kanit_satiri(o["kanit"]), "", TAVSIYE]
    if o.get("analiz"):
        satir[-1:-1] = ["Analiz motoru:", o["analiz"], ""]
    return "\n".join(satir)


# ---------------------------------------------------------------- defter
def defter_oku(dosya=DEFTER):
    try:
        return pd.read_csv(dosya, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame(columns=ALAN)


def defter_yaz(satirlar, dosya=DEFTER):
    """Satırları ekler (yeni dosyada başlıkla)."""
    if not satirlar:
        return 0
    dosya = Path(dosya)
    yeni = not dosya.exists()
    with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=ALAN, extrasaction="ignore")
        if yeni:
            w.writeheader()
        for r in satirlar:
            w.writerow(r)
    return len(satirlar)


def sessiz_mi(o):
    """Testi geçen seviye türü yokken tepki olayı gönderilmez (yalnız deftere)."""
    return o["tur"] == "tepki" and o["kanit"][0] != "gecti"


def ayir(olaylar, defter, simdi, tekrar_gun=TEKRAR_GUN):
    """(sessiz kayıtlar, gönderime aday olaylar). Sessiz olay, aynı anahtar son `tekrar_gun` günde deftere 'sessiz'
    yazıldıysa ya da aynı çalışmada varsa yeniden yazılmaz."""
    eski = set()
    if defter is not None and len(defter):
        z = pd.to_datetime(defter["kayit"], errors="coerce")
        eski = set(defter.loc[(defter["durum"] == SESSIZ) & (z >= simdi - timedelta(days=tekrar_gun)), "anahtar"])
    sessiz, aday = [], []
    for o in olaylar:
        if not sessiz_mi(o):
            aday.append(o)
        elif o["anahtar"] not in eski:
            eski.add(o["anahtar"])
            sessiz.append(o)
    return sessiz, aday


def sec(olaylar, defter, simdi, sinir=GUNLUK_SINIR, tekrar_gun=TEKRAR_GUN, tur_ara=TUR_ARA_GUN):
    """Gönderilecekleri seçer. Dönüş: (gidecek, sınırda kalan). Atılanlar: aynı anahtar (son `tekrar_gun` günde
    deftere 'gonderildi/kapali/sinir' yazılmış ya da aynı çalışmada), aynı hisse + aynı tür (son `tur_ara` günde),
    aynı hissenin ikinci olayı (günde tek mesaj: en öncelikli kalır). Kalanlar önceliğe göre sıralanır; bugün
    (İstanbul) zaten gönderilenler sınırdan düşülür."""
    gecmis, yakin, bugun_n = set(), set(), 0
    if defter is not None and len(defter):
        z = pd.to_datetime(defter["kayit"], errors="coerce")
        eng = defter["durum"].isin(ENGELLEYEN)
        gecmis = set(defter.loc[eng & (z >= simdi - timedelta(days=tekrar_gun)), "anahtar"])
        y = defter[eng & (z >= simdi - timedelta(days=tur_ara)) & (defter["tur"] != "ilk5")]
        yakin = set(zip(y["tur"], y["sembol"]))
        bugun_n = int((defter["durum"].isin(SAYILAN) & (z.dt.date == simdi.date())).sum())
    tek, gor, hisse = [], set(), set()
    for o in sorted(olaylar, key=lambda o: (ONCELIK[o["tur"]], 0 if o["kaynak"] == "takip" else 1, o["sembol"])):
        if o["anahtar"] in gecmis or o["anahtar"] in gor or (o["tur"], o["sembol"]) in yakin:
            continue
        if o["tur"] != "ilk5" and o["sembol"] in hisse:
            continue
        gor.add(o["anahtar"])
        hisse.add(o["sembol"])
        tek.append(o)
    kalan = max(sinir - bugun_n, 0)
    return tek[:kalan], tek[kalan:]


def _satir(o, durum, metin, piyasa_ad, simdi):
    sayi = lambda v: "" if v is None else f"{float(v):.4f}"
    return {"kayit": f"{simdi:%Y-%m-%d %H:%M}", "veri_gunu": o["veri_gunu"], "anahtar": o["anahtar"], "tur": o["tur"],
            "sembol": o["sembol"], "kaynak": o["kaynak"], "durum": durum, "kapanis": sayi(o["kapanis"]),
            "giris_sarti": o["giris"], "iptal": o["iptal"], "iptal_sayi": sayi(o["iptal_sayi"]), "hedef": o["hedef"],
            "hedef_sayi": sayi(o["hedef_sayi"]), "rr": sayi(o["rr"]), "piyasa": piyasa_ad,
            "kanit": KANIT_AD[o["kanit"][0]], "liste": o.get("liste", ""), "mesaj": metin}


# ---------------------------------------------------------------- sonra ne oldu
def sonuc_hesapla(r, veri, xu):
    """Bir defter satırının sonucu ya da None (vadesi dolmadı / veri yok).
    Hisse olayları: ertesi iş günü açılışından SONUC_GUN işlem günü; hedef (gün içi en yüksek ≥ hedef) mi, iptal
    (kapanış < iptal) mı önce geldi (aynı gün ikisi birden: iptal sayılır), getiri ve aynı penceredeki XU100.
    İlk-5: listenin ILK5_SONUC_GUN günlük eşit ağırlıklı getirisi ve XU100."""
    t = pd.Timestamp(r["veri_gunu"])
    ufuk = ILK5_SONUC_GUN if r["tur"] == "ilk5" else SONUC_GUN
    semboller = [s for s in str(r.get("liste") or "").split(",") if s] if r["tur"] == "ilk5" else [r["sembol"]]

    def pencere(x):
        if x is None or t not in x.index:
            return None
        i = x.index.get_loc(t)
        if i + ufuk >= len(x):
            return None
        return x.iloc[i + 1:i + 1 + ufuk]

    gs = []
    for s in semboller:
        w = pencere(veri.get(s))
        if w is None:
            return None
        gs.append((s, w))
    we = pencere(xu)
    if not gs or we is None:
        return None
    getiri = sum(float(w["Close"].iloc[-1] / w["Open"].iloc[0] - 1) for _, w in gs) / len(gs)
    endeks = float(we["Close"].iloc[-1] / we["Open"].iloc[0] - 1)
    son = f"{pd.Timestamp(gs[0][1].index[-1]):%Y-%m-%d}"
    if r["tur"] == "ilk5":
        ne = "Liste ortalaması endeksi geçti" if getiri > endeks else "Liste ortalaması endeksin gerisinde kaldı"
    else:
        w = gs[0][1]
        hd = float(r["hedef_sayi"]) if r.get("hedef_sayi") else None
        ip = float(r["iptal_sayi"]) if r.get("iptal_sayi") else None
        ne = f"{ufuk} günde ne hedef ne iptal"
        for j in range(len(w)):
            if r["tur"] != "iptal" and ip is not None and float(w["Close"].iloc[j]) < ip:
                ne = f"Önce iptal seviyesi ({j + 1}. gün)"
                break
            if r["tur"] == "iptal" and ip is not None and float(w["Close"].iloc[j]) > ip:
                ne = f"Fiyat iptal seviyesinin üstüne döndü ({j + 1}. gün)"
                break
            if hd is not None and float(w["High"].iloc[j]) >= hd:
                ne = f"Önce hedef ({j + 1}. gün)"
                break
    return {"sonuc": ne, "sonuc_getiri": f"{getiri:.4f}", "sonuc_endeks": f"{endeks:.4f}", "sonuc_tarih": son}


def sonuclari_guncelle(veri, xu, dosya=DEFTER):
    """Sonucu boş satırları doldurur (dosya yeniden yazılır). Dönüş: güncellenen satır sayısı."""
    df = defter_oku(dosya)
    if not len(df):
        return 0
    for k in ALAN:
        if k not in df:
            df[k] = ""
    n = 0
    for i, r in df.iterrows():
        if r["sonuc"]:
            continue
        s = sonuc_hesapla(r, veri, xu)
        if s:
            for k, v in s.items():
                df.at[i, k] = v
            n += 1
    if n:
        gecici = Path(dosya).with_suffix(".tmp")
        df[ALAN].to_csv(gecici, index=False, encoding="utf-8-sig")
        gecici.replace(dosya)
    return n


# ---------------------------------------------------------------- ayar, anahtar, gönderim
def ayar_oku(dosya=AYAR):
    try:
        a = json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        a = {}
    return {"gonder": bool(a.get("gonder")), "tablo": bool(a.get("tablo", True)), "sohbet_no": str(a.get("sohbet_no") or "").strip(),
            "takip_ek": [str(s).strip().upper() for s in a.get("takip_ek") or [] if str(s).strip()]}


def ayar_yaz(a, dosya=AYAR):
    Path(dosya).write_text(json.dumps({"gonder": bool(a.get("gonder")), "tablo": bool(a.get("tablo", True)), "sohbet_no": a.get("sohbet_no") or "",
                                       "takip_ek": list(a.get("takip_ek") or [])}, ensure_ascii=False, indent=1),
                           encoding="utf-8")


def anahtar_oku(dosya=ANAHTAR):
    """Dosyanın ilk dolu satırı ya da None. Hiçbir yere yazdırılmaz."""
    try:
        for satir in Path(dosya).read_text(encoding="utf-8-sig").splitlines():
            if satir.strip():
                return satir.strip()
    except Exception:
        pass
    return None


def git_disinda_mi(dosya=ANAHTAR, kok=KOK):
    """Dosya git tarafından dışarıda tutuluyor mu (git check-ignore)? git yoksa False (güvenli taraf)."""
    try:
        r = subprocess.run(["git", "check-ignore", "-q", "--", str(Path(dosya).name)], cwd=kok, capture_output=True,
                           timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        izli = subprocess.run(["git", "ls-files", "--error-unmatch", "--", str(Path(dosya).name)], cwd=kok,
                              capture_output=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0 and izli.returncode != 0
    except Exception:
        return False


def gonderim_engeli(ayar=None, dosya=ANAHTAR, kok=KOK, disinda=None):
    """Gerçek gönderime engel varsa tek cümle, yoksa None. Anahtarın kendisi asla cümleye girmez."""
    ayar = ayar_oku() if ayar is None else ayar
    if not ayar["gonder"]:
        return "gönderim kapalı (telegram_ayar.json → \"gonder\": false)"
    a = anahtar_oku(dosya)
    if not a:
        return f"anahtar dosyası yok ya da boş ({Path(dosya).name})"
    if not ANAHTAR_BICIM.match(a):
        return f"anahtar biçimi tanınmadı ({Path(dosya).name}: '123456789:ABC...' biçiminde tek satır olmalı)"
    if not (git_disinda_mi(dosya, kok) if disinda is None else disinda):
        return f"{Path(dosya).name} git tarafından dışarıda tutulmuyor; depo herkese açık olduğu için gönderim yapılmaz"
    if not ayar["sohbet_no"]:
        return "sohbet numarası yok (python -m bildirim --sohbet-bul)"
    return None


def temizle(metin, anahtar):
    """Hata metninden anahtarı (ve bot adresini) siler."""
    m = str(metin)
    if anahtar:
        m = m.replace(anahtar, "***")
    return re.sub(r"bot\d+:[A-Za-z0-9_-]+", "bot***", m)


def telegram_istek(yontem, anahtar, veri=None, zaman=20):
    """Telegram Bot API çağrısı. Dönüş: (tamam mı, sonuç sözlüğü ya da anahtarsız hata metni)."""
    import urllib.error
    import urllib.parse
    import urllib.request
    url = f"https://api.telegram.org/bot{anahtar}/{yontem}"
    try:
        govde = urllib.parse.urlencode(veri or {}).encode()
        with urllib.request.urlopen(urllib.request.Request(url, data=govde), timeout=zaman) as y:
            j = json.loads(y.read().decode("utf-8"))
        if not j.get("ok"):
            return False, temizle(j.get("description") or "Telegram reddetti", anahtar)
        return True, j.get("result")
    except urllib.error.HTTPError as ex:
        return False, f"HTTP {ex.code}"
    except Exception as ex:
        return False, temizle(f"{type(ex).__name__}", anahtar)


def telegram_gonder(metin, ayar=None, dosya=ANAHTAR):
    """Tek mesaj. Dönüş: (gönderildi mi, açıklama). Anahtar hiçbir çıktıya girmez."""
    ayar = ayar_oku() if ayar is None else ayar
    a = anahtar_oku(dosya)
    ok, r = telegram_istek("sendMessage", a, {"chat_id": ayar["sohbet_no"], "text": metin,
                                              "disable_web_page_preview": "true"})
    return (True, "gönderildi") if ok else (False, temizle(r, a))


# ---------------------------------------------------------------- takip listesi ve veri
def takip_sembolleri(ayar=None, dosya=TAKIP):
    """takip.csv'de elde kalan hisseler (degisim.eldekiler) + telegram_ayar.json'daki takip_ek. Yalnız BIST (.IS)."""
    import degisim as DG
    ayar = ayar_oku() if ayar is None else ayar
    out = []
    try:
        out += list(DG.eldekiler(DG.takip_temizle(DG.takip_oku(dosya))))
    except Exception:
        pass
    for s in ayar["takip_ek"]:
        out.append(s if "." in s else s + ".IS")
    return [s for s in dict.fromkeys(out) if s.endswith(".IS")]


def veri_tamamla(semboller, veri=None, simdi=None, indirici=None):
    """Eksik sembollerin kapanmış mumlarını indirir (tarayici.veri_indir). Dönüş: ({sembol: OHLCV}, xu)."""
    import tarayici as TR
    veri = dict(veri or {})
    eksik = [s for s in list(dict.fromkeys(semboller)) + [XU] if s not in veri]
    if eksik:
        v, _ = TR.veri_indir(eksik, simdi, indirici=indirici)
        veri.update(v)
    return veri, veri.get(XU)


# ---------------------------------------------------------------- akşam adımı
def olaylari_bul(takip, veri, tarama, piyasa, kanit, bugun, kayit=None, sira_defter=None, yazdir=print):
    out = []
    for s in takip:
        try:
            out += hisse_olaylari(s, veri.get(s), piyasa, kanit, "takip")
        except Exception as ex:
            yazdir(f"  Bildirim: {kod(s)} incelenemedi ({type(ex).__name__}).")
    out += tarama_olaylari(tarama, kanit)
    if sira_defter is not None and len(sira_defter):
        o = ilk5_olayi(bugun, kayit, sira_defter, kanit)
        if o:
            out.append(o)
    return out


def aksam_adimi(tarama=None, simdi=None, yazdir=print, gonder_fn=None, ayar=None, kanit=None, dosya=DEFTER,
                takip=None, veri=None, kayit=None, sira_defter=None, engel=None):
    """Akşam görevinin bildirim adımı. tarama: tarayici.tam_tarama sonucu ({veri, xu, uygun, tarih, ...}).
    Dönüş: {olay, gonderilen, durum, sinir, engel}."""
    import karar_dili as KD
    simdi = simdi or istanbul_simdi()
    ayar = ayar_oku() if ayar is None else ayar
    kanit = kanit_oku() if kanit is None else kanit
    takip = takip_sembolleri(ayar) if takip is None else takip
    if veri is None:
        veri, xu = veri_tamamla(takip, (tarama or {}).get("veri"), simdi)
        xu = (tarama or {}).get("xu") if (tarama or {}).get("xu") is not None else xu
    else:
        xu = veri.get(XU)
    piyasa = KD.piyasa_oku(xu)
    if kayit is None or sira_defter is None:
        import siralama as S
        kayit = S.son_siralama_oku() if kayit is None else kayit
        try:
            sira_defter = pd.read_csv(KOK / "siralama_defteri.csv", dtype=str, encoding="utf-8-sig")
        except Exception:
            sira_defter = None
    tarihler = [x.index[-1] for x in veri.values() if x is not None and len(x)]
    bugun = max(tarihler) if tarihler else pd.Timestamp(simdi.date())
    olaylar = olaylari_bul(takip, veri, tarama, piyasa, kanit, bugun, kayit, sira_defter, yazdir)
    defter = defter_oku(dosya)
    sessiz, aday = ayir(olaylar, defter, simdi)
    gidecek, kalan = sec(aday, defter, simdi)
    engel = gonderim_engeli(ayar) if engel is None else (engel or None)
    gonder_fn = gonder_fn or (lambda m: telegram_gonder(m, ayar))
    satir, gonderilen, hata = [], 0, []
    for o in gidecek:
        m = mesaj(o, piyasa["ad"])
        if engel:
            satir.append(_satir(o, "kapali", m, piyasa["ad"], simdi))
            continue
        ok, aciklama = gonder_fn(m)
        satir.append(_satir(o, "gonderildi" if ok else "hata", m, piyasa["ad"], simdi))
        gonderilen += bool(ok)
        if not ok:
            hata.append(f"{kod(o['sembol'])}: {temizle(aciklama, anahtar_oku())}")
    for o in kalan:
        satir.append(_satir(o, "sinir", mesaj(o, piyasa["ad"]), piyasa["ad"], simdi))
    for o in sessiz:
        satir.append(_satir(o, SESSIZ, mesaj(o, piyasa["ad"]), piyasa["ad"], simdi))
    defter_yaz(satir, dosya)
    try:
        n_son = sonuclari_guncelle(veri, xu, dosya)
    except Exception:
        n_son = 0
    if not olaylar:
        yazdir("Bildirim: bugün olay yok, mesaj gönderilmedi.")
    else:
        yazdir(f"Bildirim: {len(olaylar)} olay, {len(gidecek)} seçildi"
               + (f", {len(kalan)} günlük {GUNLUK_SINIR} sınırına takıldı" if kalan else "")
               + (f", {len(sessiz)} tepki gönderilmedi (testi geçmedi, yalnız deftere)" if sessiz else "")
               + (f"; gönderilmedi ({engel}), deftere yazıldı." if engel else f"; {gonderilen} gönderildi.")
               + (" Gönderilemeyen: " + "; ".join(hata) if hata else ""))
    if n_son:
        yazdir(f"Bildirim defteri: {n_son} eski bildirimin sonucu yazıldı.")
    return {"olay": len(olaylar), "secilen": len(gidecek), "gonderilen": gonderilen, "sinir": len(kalan),
            "sessiz": len(sessiz), "engel": engel, "satir": satir}


# ---------------------------------------------------------------- örnek (geçmiş günlerde ne çıkardı; hiçbir şey yazmaz)
def tablo_adimi(veri_gunu=None, yazdir=print, gonder_fn=None, ayar=None, liste=None, durum=TABLO_DURUM, engel=None, zorla=False):
    """Akşam tablosu (kurum/yakin.py): Bugün sayfasındaki "Şarta en yakın hisseler" ile aynı satırlar. 25.12.2026, kullanıcı isteği.
    Günde bir kez; veri_gunu verilirse yalnız o günün kapanış listesi gider (eski liste yeniymiş gibi gönderilmez). Dönüş: gönderildi mi."""
    from kurum import liste as KL, yakin
    ayar = ayar_oku() if ayar is None else ayar
    if not ayar.get("tablo", True) and not zorla:
        yazdir("Telegram tablosu kapalı.")
        return False
    d = KL.oku() if liste is None else liste
    if not d or (veri_gunu and d["tarih"] != str(veri_gunu)[:10]):
        yazdir("Telegram tablosu gönderilmedi: o günün listesi yok.")
        return False
    try:
        son = json.loads(Path(durum).read_text(encoding="utf-8")).get("son")
    except Exception:
        son = None
    if son == d["tarih"] and not zorla:
        yazdir("Telegram tablosu bu gün için zaten gönderildi.")
        return False
    engel = gonderim_engeli(dict(ayar, gonder=True)) if engel is None else (engel or None)      # kendi anahtarı "tablo"dur; olay bildirimleri kapalı kalsa da gider
    if engel:
        yazdir(f"Telegram tablosu gönderilmedi: {engel}.")
        return False
    ok, r = (gonder_fn or (lambda m: telegram_gonder(m, ayar)))(yakin.mesaj(d))
    if ok:
        Path(durum).write_text(json.dumps({"son": d["tarih"]}), encoding="utf-8")
    yazdir("Telegram tablosu gönderildi." if ok else f"Telegram tablosu gönderilemedi: {temizle(r, anahtar_oku())}")
    return bool(ok)


def gecmis_olaylar(sembol, x, piyasa, kanit, gun=30):
    """Son `gun` işlem gününün her birinde, yalnız o güne kadarki veriyle çıkacak olaylar (eskiden yeniye)."""
    import trader_kurulum as T
    from gostergeler import gostergeler
    if x is None or len(x) < MIN_GUN + gun:
        return []
    d = gostergeler(x)
    hd = T.hazirla(d)
    out, onceki = [], None
    for j in range(len(d) - gun - 1, len(d)):
        dj = d.iloc[:j + 1]
        h = seviye(dj, sembol, piyasa)
        if onceki is not None:
            out += seviye_olaylari(sembol, dj, onceki, h, kanit)
            out += kurulum_olaylari(sembol, hd, j, kanit)
        onceki = h
    return out


def ornek(semboller, gun=30, yazdir=print, indirici=None):
    """Geçmiş `gun` işlem gününde bu hisselerde gönderilecek mesajlar: günlük sınır ve tekrar engeli uygulanmış hâliyle.
    Ayrıca bugünkü tarama özeti ve aylık ilk-5 mesajı (önizleme ise 'gönderilmez' notuyla). Hiçbir dosyaya yazmaz."""
    import karar_dili as KD
    import siralama as S
    semboller = [s.upper() if "." in s else s.upper() + ".IS" for s in semboller]
    veri, xu = veri_tamamla(semboller, None, istanbul_simdi(), indirici)
    piy = KD.piyasa_oku(xu)
    kanit = kanit_oku()
    yazdir(f"Piyasa ışığı (son kapanış): {piy['ad']}")
    tum = []
    for s in semboller:
        x = veri.get(s)
        if x is None:
            yazdir(f"{kod(s)}: veri alınamadı.")
            continue
        ol = gecmis_olaylar(s, x, piy, kanit, gun)
        yazdir(f"{kod(s)}: son {gun} işlem gününde {len(ol)} olay "
               f"({_tarih(x.index[-gun])} – {_tarih(x.index[-1])}).")
        tum += ol
    # günlük sınır ve tekrar engeli: günler sırayla, bellekte defter
    defter = pd.DataFrame(columns=ALAN)
    gonder, sessiz_say = [], 0
    for g in sorted({o["veri_gunu"] for o in tum}):
        an = pd.Timestamp(g) + pd.Timedelta(hours=19, minutes=30)
        sessiz, aday = ayir([o for o in tum if o["veri_gunu"] == g], defter, an.to_pydatetime())
        gidecek, kalan = sec(aday, defter, an.to_pydatetime())
        yeni = ([_satir(o, "kapali", "", "", an) for o in gidecek] + [_satir(o, "sinir", "", "", an) for o in kalan]
                + [_satir(o, SESSIZ, "", "", an) for o in sessiz])
        defter = pd.concat([defter, pd.DataFrame(yeni)], ignore_index=True) if yeni else defter
        gonder += gidecek
        sessiz_say += len(sessiz)
    yazdir(f"Toplam {len(tum)} olay; tekrar engeli ve günlük {GUNLUK_SINIR} sınırından sonra {len(gonder)} mesaj"
           + (f" ({sessiz_say} tepki yalnız deftere: testi geçmedi)" if sessiz_say else "") + ".\n")
    for o in gonder:
        yazdir("-" * 48)
        yazdir(mesaj(o, piy["ad"] + " (bugünkü ışık; o günkü ışık farklı olabilir)"))
    # tarama ve ilk-5
    yazdir("-" * 48)
    import bugun as BG
    oz = BG.ozet_oku()
    if oz:
        yazdir(f"BIST 50 taraması ({oz['veri_gunu']}): {oz['n_uygun']} uygun hisse"
               + (" → bu akşam tarama mesajı yok." if not oz["n_uygun"] else "."))
        for z in oz.get("uygun") or []:
            o = tarama_olaylari({"uygun": [dict(z, tarih=oz["veri_gunu"])], "tarih": oz["veri_gunu"]}, kanit)
            for x in o:
                yazdir(mesaj(x, piy["ad"]))
    kayit = S.son_siralama_oku()
    son = (kayit or {}).get("son") or {}
    if son.get("liste"):
        liste = [z["sembol"] for z in son["liste"][:S.ILK_N]]
        tarih = pd.Timestamp(son["tarih"])
        sahte = pd.DataFrame({"veri_gunu": [f"{tarih:%Y-%m-%d}"] * len(liste), "sira": range(1, len(liste) + 1),
                              "sembol": liste})
        o = ilk5_olayi(tarih, kayit, sahte, kanit)
        if o:
            yazdir("-" * 48)
            yazdir(f"[ÖRNEK, GÖNDERİLMEZ: {_tarih(tarih)} listesi henüz önizleme. Bu biçimdeki mesaj ancak ay sonu "
                   "kapanışında liste kesinleşip değişirse gider.]")
            yazdir(mesaj(o, piy["ad"]))
    return gonder


# ---------------------------------------------------------------- komut satırı
def durum_yaz(yazdir=print):
    a = ayar_oku()
    an = anahtar_oku()
    yazdir(f"Olay bildirimleri: {'AÇIK' if a['gonder'] else 'kapalı'}")
    yazdir(f"Akşam tablosu: {'AÇIK' if a['tablo'] else 'kapalı'}")
    yazdir(f"Anahtar dosyası ({ANAHTAR.name}): " + ("var" if an else "yok")
           + ("" if not an else (", biçim doğru" if ANAHTAR_BICIM.match(an) else ", biçim TANINMADI")))
    yazdir(f"Git dışında mı: {'evet' if git_disinda_mi() else 'HAYIR (gönderim yapılmaz)'}")
    yazdir(f"Sohbet numarası: {'kayıtlı' if a['sohbet_no'] else 'yok'}")
    yazdir(f"Takip listesi: {', '.join(kod(s) for s in takip_sembolleri(a)) or 'boş'}")
    df = defter_oku()
    simdi = istanbul_simdi()
    if len(df):
        z = pd.to_datetime(df["kayit"], errors="coerce")
        yazdir(f"Bildirim defteri: {len(df)} satır; bugün sınıra sayılan "
               f"{int((df['durum'].isin(SAYILAN) & (z.dt.date == simdi.date())).sum())}/{GUNLUK_SINIR}.")
    else:
        yazdir("Bildirim defteri: henüz kayıt yok.")
    e = gonderim_engeli(a)
    yazdir("Olay bildirimi engeli: " + (e or "yok, akşam görevi mesaj gönderir"))
    yazdir("Akşam tablosu engeli: " + ("kapalı" if not a["tablo"] else gonderim_engeli(dict(a, gonder=True)) or "yok, her akşam gider"))


def sohbet_bul(yazdir=print):
    an = anahtar_oku()
    if not an or not ANAHTAR_BICIM.match(an):
        yazdir(f"Önce anahtarı {ANAHTAR.name} dosyasına yaz.")
        return False
    if not git_disinda_mi():
        yazdir(f"{ANAHTAR.name} git tarafından dışarıda tutulmuyor; işlem yapılmadı.")
        return False
    ok, r = telegram_istek("getUpdates", an)
    if not ok:
        yazdir(f"Telegram'a ulaşılamadı: {temizle(r, an)}")
        return False
    sohbet = None
    for u in r or []:
        m = u.get("message") or u.get("channel_post") or {}
        if (m.get("chat") or {}).get("id") is not None:
            sohbet = str(m["chat"]["id"])
    if not sohbet:
        yazdir("Mesaj bulunamadı: Telegram'da botuna 'merhaba' yaz, sonra bu komutu yeniden çalıştır.")
        return False
    a = ayar_oku()
    a["sohbet_no"] = sohbet
    ayar_yaz(a)
    yazdir(f"Sohbet numarası {AYAR.name} dosyasına yazıldı.")
    return True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--durum" in argv:
        durum_yaz()
    elif "--ornek" in argv:
        i = argv.index("--ornek")
        sem = []
        for x in argv[i + 1:]:
            if x.startswith("--"):
                break
            sem.append(x)
        gun = int(argv[argv.index("--gun") + 1]) if "--gun" in argv else 30
        ornek(sem or ["BIMAS", "KCHOL", "TUPRS"], gun)
    elif "--sohbet-bul" in argv:
        sohbet_bul()
    elif "--gonderim" in argv:
        i = argv.index("--gonderim")
        a = ayar_oku()
        a["gonder"] = (argv[i + 1:i + 2] or [""])[0].lower() in ("ac", "aç", "acik", "on", "1")
        ayar_yaz(a)
        print("Gerçek gönderim:", "AÇIK" if a["gonder"] else "kapalı")
        e = gonderim_engeli(a)
        if a["gonder"] and e:
            print("Ama şu an gönderim olmaz:", e)
    elif "--tablo" in argv:
        from kurum import liste as KL, yakin
        l = KL.oku()
        print(yakin.mesaj(l) if l else "Liste yok.")
    elif "--tablo-gonder" in argv:
        tablo_adimi(zorla=True)
    elif "--tablo-gonderim" in argv:
        i = argv.index("--tablo-gonderim")
        a = ayar_oku()
        a["tablo"] = (argv[i + 1:i + 2] or [""])[0].lower() in ("ac", "aç", "acik", "on", "1")
        ayar_yaz(a)
        print("Akşam tablosu:", "AÇIK" if a["tablo"] else "kapalı")
    elif "--deneme-mesaji" in argv:
        a = dict(ayar_oku(), gonder=True)
        e = gonderim_engeli(a)
        if e:
            print("Gönderilmedi:", e)
            return
        ok, r = telegram_gonder("Yatırım paneli: deneme mesajı. Akşam bildirimleri bu sohbete gelecek.\n" + TAVSIYE, a)
        print("Tamam: deneme mesajı gönderildi." if ok else f"Gönderilemedi: {r}")
    elif "--sonuc" in argv:
        df = defter_oku()
        sem = [s for s in set(df["sembol"]) if s and s != "ILK5"] if len(df) else []
        sem += [s for x in df.get("liste", []) for s in str(x).split(",") if s] if len(df) else []
        veri, xu = veri_tamamla(sem)
        print(f"{sonuclari_guncelle(veri, xu)} satırın sonucu yazıldı.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
