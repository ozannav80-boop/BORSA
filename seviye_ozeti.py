"""Özet'te seviye bölümü: dört satır (PLAN.md 44).

1) Tepki bölgesi / harita seviyesi  2) Şu an iyi fiyat mı  3) Kırılırsa sıradaki hedef  4) Fikir nerede iptal.
Seviyeler kartla aynı listeden (islem_plani.anlatim_seviyeleri); oranlar RAPOR_34 ölçümünden
(olcum/sonuclar/seviye_tepki_panel.json, 2023–2024 doğrulama dönemi, gerçek ve sahte seviye). Yalnız testi geçen tür
"tepki bölgesi" adını alır; RAPOR_34'te hiçbiri geçmedi, hepsi "harita seviyesi".

Bu bölüm AL sinyali ÜRETMEZ: "iyi fiyat" yalnız riskin düşük olduğunu söyler (bölgeye yakın, maliyet sonrası R/Ö ≥ 2,
piyasa kırmızı değil). Karar kartı (karar_dili) bu bölümü okumaz. Canlı defter ayrı dosya ve ayrı sürüm:
seviye_ozeti_defteri.csv, SURUM "seviye-v1"; işlem planı defterine (islem_defteri) dokunmaz.
"""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

SURUM = "seviye-v1"
PANEL_JSON = Path(__file__).with_name("olcum") / "sonuclar" / "seviye_tepki_panel.json"
DEFTER = Path(__file__).with_name("seviye_ozeti_defteri.csv")
DONEM = "dogrulama"                 # panelde gösterilen ölçüm dönemi (son sınanan dönem)
DONEM_AD = "2023–2024"
YAKIN_ATR = 0.5                     # "iyi fiyat": bölgeye en çok bu kadar ATR
RR_MIN = 2.0                        # "iyi fiyat": maliyet sonrası R/Ö en az
MALIYET = 0.003                     # gidiş-dönüş (ölçümlerle aynı, olcum/altyapi)
CANLI_BAS = pd.Timestamp("2026-12-17")
IYI_NOT = "riski düşük demektir, yükselecek demek değildir"
ALAN = ["kayit", "veri_gunu", "sembol", "ad", "guclu", "bolge_alt", "bolge_ust", "kapanis", "atr", "uzaklik_atr",
        "kilit", "rr_net", "piyasa", "iyi_fiyat", "sonraki", "iptal", "surum"]


def olcum_oku(yol=PANEL_JSON):
    try:
        return json.loads(Path(yol).read_text(encoding="utf-8"))
    except Exception:
        return None


def _y(x):
    return "—" if x is None else f"%{x * 100:.1f}".replace(".", ",")


def rr_net(giris, stop, hedef, maliyet=MALIYET):
    """Maliyet sonrası R/Ö: (hedef − giriş − maliyet) / (giriş − stop + maliyet); maliyet = giriş × gidiş-dönüş oranı.
    Hesaplanamazsa None."""
    if None in (giris, stop, hedef) or giris <= stop or hedef <= giris:
        return None
    m = giris * maliyet
    return (hedef - giris - m) / (giris - stop + m)


def hesapla(k, ham, piyasa=None, gecen=None):
    """k: ekrandaki kısa vade kartı; ham: plan_hesapla sonucu (destekler / direncler). piyasa: karar_dili.piyasa_oku().
    Dönüş: {ad, guclu, bolge, alt, ust, fiyat, uzaklik_atr, kilit, rr, piyasa, kosul: {yakin, rr, piyasa}, iyi, sonraki,
    iptal} ya da destek yoksa None. Yeni seviye hesabı yok: anlatımla aynı seviyeler."""
    import islem_plani as P
    O = P.O
    sv = P.anlatim_seviyeleri(dict(k, plan=None), ham["destekler"], ham["direncler"], gecen)
    b = sv["destek_bolge"]
    if b is None:
        return None
    y = lambda v: O._yuvarla(float(v), k["adim"])
    alt, ust, c, a = y(b["alt"]), y(b["ust"]), P.k_y(k["fiyat"], k), float(k["atr"])
    uz = 0.0 if alt <= c <= ust else ((c - ust) / a if c > ust else None)      # fiyat bölgenin altındaysa None
    kil = sv["kilit"]
    rr = rr_net(c, alt, kil)
    pd_ = (piyasa or {}).get("durum")
    kos = {"yakin": uz is not None and uz <= YAKIN_ATR + 1e-9, "rr": rr is not None and rr >= RR_MIN,
           "piyasa": pd_ is not None and pd_ != "kirmizi"}
    return {"ad": sv["destek_ad"], "guclu": bool(b.get("guclu")), "bolge": f"{O._f(alt)}–{O._f(ust)}", "alt": alt,
            "ust": ust, "fiyat": c, "uzaklik_atr": uz, "kilit": kil, "rr": rr, "piyasa": (piyasa or {}).get("ad"),
            "piyasa_durum": pd_, "kosul": kos, "iyi": all(kos.values()), "sonraki": sv["asagi"][1], "iptal": alt}


def satirlar(h, ist=None):
    """Dört satır: [(başlık, değer, ölçüm cümlesi)]. h: hesapla() sonucu. ist: olcum_oku(). Sayılar yalnız JSON'dan."""
    import islem_plani as P
    f = P.O._f
    ist = olcum_oku() if ist is None else ist
    g = ((ist or {}).get("donem") or {}).get(DONEM, {}).get(f"{'guclu' if h['guclu'] else 'zayif'}_destek")
    tur = "güçlü" if h["guclu"] else "zayıf"
    n = lambda x: f"{x:,}".replace(",", ".")
    if g:
        tepki = (f"Ölçüm ({DONEM_AD}, {tur} destekler): 10 günde tepki oranı {_y(g['tepki'])} ({n(g['n'])} temas), aynı "
                 f"uzaklıktaki sahte seviyede {_y(g['sahte_tepki'])} ({n(g['sahte_n'])} temas).")
        kir = (f"Ölçüm: {tur} desteklerde 10 günde kırılma oranı {_y(g['kirildi'])}, sahte seviyede "
               f"{_y(g['sahte_kirildi'])}.")
        son = (f"Ölçüm: kırılan desteklerde 10 günde sıradaki seviyeye inme oranı {_y(g['sonraki'])} (seviyeler sık "
               "olduğu için yüksek); sahte seviyede bu ölçülmedi.")
    else:
        tepki = kir = son = "Ölçüm dosyası yok."
    kos = h["kosul"]
    uz = ("bölgenin içinde" if h["uzaklik_atr"] == 0 else
          "bölgenin altında" if h["uzaklik_atr"] is None else f"{h['uzaklik_atr']:.1f} ATR uzakta".replace(".", ","))
    rr = "hesaplanamadı" if h["rr"] is None else f"1 : {h['rr']:.1f}".replace(".", ",")
    neden = [f"{'✓' if kos['yakin'] else '✗'} bölgeye yakınlık ({uz}; en çok 0,5 ATR)",
             f"{'✓' if kos['rr'] else '✗'} maliyet sonrası R/Ö {rr} ({f(h['kilit']) if h['kilit'] is not None else '—'} "
             f"kilit dirence göre; en az 1 : 2)",
             f"{'✓' if kos['piyasa'] else '✗'} piyasa (BIST100) {h['piyasa'] or 'bilinmiyor'}; kırmızı olmamalı"]
    t = sum(kos.values())
    iyi = (f"Evet, üç şart da tutuyor ({IYI_NOT})." if h["iyi"] else
           f"Hayır, üç şarttan {t} tanesi tutuyor. 'Evet' çıksa bile {IYI_NOT}.")
    return [(P.SEVIYE_AD["tepki"].capitalize() if h["ad"] == P.SEVIYE_AD["tepki"] else "Harita seviyesi",
             f"{h['bolge']}" + ("" if h["ad"] == P.SEVIYE_AD["tepki"] else " · testte geçmedi (RAPOR_34), tepki bölgesi "
                                                                          "sayılmaz"), tepki),
            ("Şu an iyi fiyat mı", iyi + " · " + " · ".join(neden),
             (f"Ölçüm: bu tür bölgede tepki oranı {_y(g['tepki'])}, sahte seviyede {_y(g['sahte_tepki'])}." if g
              else "Ölçüm dosyası yok.")),
            ("Kırılırsa sıradaki hedef", (f"{f(h['iptal'])} altında günlük kapanışta sıradaki seviye {h['sonraki']}"
                                          if h["sonraki"] else "Aşağıda yakın güçlü seviye yok."), son),
            ("Fikir nerede iptal", f"{f(h['iptal'])} altında günlük kapanış", kir)]


# ---------------------------------------------------------------- canlı defter (ayrı dosya, ayrı sürüm)
def kayit(sembol, d, piyasa=None, bist=True):
    """Bugünün seviye özeti satırı (d: gösterge kolonlu, kapanmış mumlar). Destek yoksa None."""
    import islem_plani as P
    from seviyeler import trend_cizgileri
    try:
        tc = trend_cizgileri(d)
    except Exception:
        tc = None
    har = P.ortak_harita(d, tc)
    s = P.plan_hesapla(d, tc, P.KISA, bist=bist, sembol=sembol, harita=har)
    k = P.kart(s, d, bist, sembol, olasilik=False)
    h = hesapla(k, s, piyasa)
    if h is None:
        return None
    return {"veri_gunu": f"{pd.Timestamp(d.index[-1]):%Y-%m-%d}", "sembol": sembol, "ad": h["ad"], "guclu": h["guclu"],
            "bolge_alt": h["alt"], "bolge_ust": h["ust"], "kapanis": h["fiyat"], "atr": round(float(k["atr"]), 4),
            "uzaklik_atr": None if h["uzaklik_atr"] is None else round(h["uzaklik_atr"], 3), "kilit": h["kilit"],
            "rr_net": None if h["rr"] is None else round(h["rr"], 3), "piyasa": h["piyasa_durum"], "iyi_fiyat": h["iyi"],
            "sonraki": h["sonraki"], "iptal": h["iptal"], "surum": SURUM}


def yaz(satir, dosya=DEFTER, bas=CANLI_BAS):
    """1 yazıldı, 0 zaten var / boş, −1 hata. Aynı sembol + gün bir kez; eski satırlar değişmez."""
    if not satir:
        return 0
    dosya = Path(dosya)
    try:
        if pd.Timestamp(satir["veri_gunu"]) < bas:
            return 0
        if dosya.exists():
            x = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig")
            if ((x["sembol"] == satir["sembol"]) & (x["veri_gunu"] == satir["veri_gunu"])).any():
                return 0
        bas_yaz = not dosya.exists()
        z = dict(satir, kayit=f"{datetime.now(timezone.utc) + timedelta(hours=3):%Y-%m-%d %H:%M}")
        with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=ALAN)
            if bas_yaz:
                w.writeheader()
            w.writerow({k: ("" if z.get(k) is None else z.get(k)) for k in ALAN})
        return 1
    except Exception:
        return -1
