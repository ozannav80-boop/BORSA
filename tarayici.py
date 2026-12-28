"""BIST 50 tarayıcı (PLAN.md madde 35). Streamlit'ten bağımsızdır; panel (yatirim_paneli.py) yalnızca gösterir,
akşam defteri (olcum/gunluk_defter.py) canlı kaydı yazar, olcum/tarayici_testi.py geçmişte ölçer.

Yeni sinyal yoktur. Her hisse için:
  - islem_plani v2.1 kısa vade kartı (madde 29): "simdi_al" bir alım adayıdır;
  - trader_kurulum K1–K4 (madde 30): o gün tetiklenen her kurulum bir alım adayıdır;
  - piyasa ışığı (madde 30): kırmızıysa hiçbir hisse UYGUN değildir.
Aday geçerli ancak zarar kes var, zarar kes < giriş < hedef ve risk/ödül ≥ 1,5. Sonuç her hissede tektir:
UYGUN GÖRÜNÜYOR / BEKLE / UZAK DUR. Açığa satış fırsatları alım listesine girmez (UZAK DUR olur).

Fiyat, oran ve kâr/zarar hesapları Decimal ile yapılır. Kapanmamış mum kullanılmaz. Yatırım tavsiyesi değildir.
"""
import csv
import io
import json
import pickle
import time
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parent
LISTE = KOK / "bist50.json"
DEFTER = KOK / "tarayici_defteri.csv"
CANLI_JSON = KOK / "olcum" / "sonuclar" / "tarayici_canli.json"
OLCUM_JSON = KOK / "olcum" / "sonuclar" / "tarayici.json"
ONBELLEK = KOK / "olcum" / "onbellek" / "tarayici_veri.pkl"
KAYNAK_URL = "https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv"
KAYNAK_SAYFA = "https://www.borsaistanbul.com/endeksler/bist-pay/gosterge-endeksler"
ENDEKS_KODU = "XU050"
XU = "XU100.IS"

RR_MIN = Decimal("1.5")
MIN_GUN = 260               # islem_plani ve K1–K4 için en az bu kadar günlük veri
SURE = 5                    # 1–5 iş günü
KOMISYON = Decimal("0.0015")
KAPANIS_SAATI = (18, 30)    # BIST günlük mumu bu saatten önce kesin değil (gunluk_defter ile aynı)
ONBELLEK_SN = 1800
KART_N = 5
CANLI_BAS = pd.Timestamp("2026-12-15")
CANLI_MIN_N = 30
RASTGELE_N, TOHUM = 1000, 0

UYGUN, BEKLE, UZAK, VERI_YOK = "uygun", "bekle", "uzak", "veri_yok"
ETIKET = {UYGUN: "UYGUN GÖRÜNÜYOR", BEKLE: "BEKLE", UZAK: "UZAK DUR", VERI_YOK: "VERİ ALINAMADI"}
RENK = {UYGUN: "#22C55E", BEKLE: "#EAB308", UZAK: "#9CA3AF", VERI_YOK: "#6B7280"}
KANIT_NOTU = "Geçmiş testte kanıtlanmadı, emir değil adaydır."
TAVSIYE_NOTU = "Yatırım tavsiyesi değildir."
UYGUN_YOK = "Bugün uygun hisse yok, beklemek de bir karardır."
KAYNAK_AD = {"kisa": "Kısa vade planı", "K1": "Geri çekilmede alım", "K2": "Sıkışmadan kırılım",
             "K3": "Kırılan direncin testi", "K4": "Sahte kırılım (dönüş)"}
KAYNAK_SIRA = {"kisa": 0, "K1": 1, "K2": 2, "K3": 3, "K4": 4}
NEDEN_UYGUN = {"kisa": "Fiyat güçlü destekteki alım bandında ve dönüş mumu geldi.",
               "K1": "Yükselen trendde desteğe çekildi ve hacimle döndü.",
               "K2": "Dar bir banttan hacimle yukarı çıktı.",
               "K3": "Kırdığı eski direncin üstünde tuttu.",
               "K4": "60 günün dibinin altına sarkıp hacimle geri döndü."}


# ---------------------------------------------------------------- Decimal yardımcıları
def D(x):
    """float / str / int → Decimal (float'ın kısa yazımıyla; NaN ya da None → None)."""
    if x is None:
        return None
    if isinstance(x, Decimal):
        return x
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(f):
        return None
    return Decimal(repr(f))


def fiyat_adimi(fiyat):
    """Borsa İstanbul fiyat adımı (Decimal); tablo plan.fiyat_adimi ve olcum/maliyet ile aynı."""
    p = D(fiyat)
    for sinir, adim in ((20, "0.01"), (50, "0.02"), (100, "0.05"), (250, "0.10"), (500, "0.25"), (1000, "0.50"),
                        (2500, "1.00")):
        if p < sinir:
            return Decimal(adim)
    return Decimal("2.50")


def adima_yuvarla(fiyat):
    """En yakın fiyat adımına (yarım yukarı). None → None."""
    p = D(fiyat)
    if p is None:
        return None
    a = fiyat_adimi(p)
    return ((p / a).quantize(Decimal(1), rounding=ROUND_HALF_UP) * a).normalize()


def risk_odul(giris, stop, hedef):
    """(hedef − giriş) / (giriş − zarar kes), Decimal. Zarar kes yoksa ya da sıra bozuksa None."""
    g, s, h = D(giris), D(stop), D(hedef)
    if g is None or s is None or h is None or not (s < g < h):
        return None
    return ((h - g) / (g - s)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def net_getiri(giris_ham, cikis_ham, carpan_giris=1, carpan_cikis=1, komisyon=KOMISYON):
    """Uzun işlem, maliyet sonrası (Decimal): alış = gerçek fiyat + 1 adım, satış = gerçek fiyat − 1 adım (en az 1 adım),
    her yönde komisyon. Veri bedelsizlere göre düzeltilmişse carpan gerçek fiyata çevirir (olcum/maliyet ile aynı)."""
    cg, cc = D(carpan_giris), D(carpan_cikis)
    g, c = D(giris_ham) * cg, D(cikis_ham) * cc
    al = (g + fiyat_adimi(g)) / cg
    a = fiyat_adimi(c)
    sat = max(c - a, a) / cc
    return sat * (1 - komisyon) / (al * (1 + komisyon)) - 1


def yuzde(x, nd=1, isaret=True):
    """Decimal / float oranı Türkçe yüzdeye: 0.0123 → '%+1,2'."""
    if x is None:
        return "—"
    v = float(x) * 100
    if not np.isfinite(v):
        return "—"
    s = f"{v:+.{nd}f}" if isaret else f"{v:.{nd}f}"
    return "%" + s.replace(".", ",").replace("-", "−")


def fiyat_yaz(x):
    """Decimal / float fiyat → '1.234,50' / '45,62'."""
    if x is None:
        return "—"
    v = float(x)
    if not np.isfinite(v):
        return "—"
    if v >= 1000:
        return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{v:.2f}".replace(".", ",")


def rr_yaz(rr):
    return "—" if rr is None else "1 : " + f"{float(rr):.1f}".replace(".", ",")


# ---------------------------------------------------------------- liste (resmî kaynak)
def _ceyrek_sonu(g):
    """Endeks dönemi (çeyrek) sonu: BIST pay endekslerinin bileşenleri Ocak, Nisan, Temmuz ve Ekim'de değişir."""
    ay = ((g.month - 1) // 3 + 1) * 3
    son = pd.Timestamp(year=g.year, month=ay, day=1) + pd.offsets.MonthEnd(0)
    return son.date()


def resmi_liste_ayikla(metin, endeks=ENDEKS_KODU):
    """Borsa İstanbul hisse_endeks_ds.csv metninden bir endeksin bileşenleri: {semboller, adlar, dosya_tarihi}."""
    satir = [r for r in csv.reader(io.StringIO(metin), delimiter=";") if len(r) >= 6]
    sec = [r for r in satir if r[2].strip() == endeks]
    if not sec:
        raise ValueError(f"{endeks} bileşenleri dosyada bulunamadı")
    tarihler = sorted({r[5].strip() for r in sec})
    kod = [r[0].strip().split(".")[0] for r in sec]
    return {"semboller": [k + ".IS" for k in kod], "adlar": {k + ".IS": r[1].strip() for k, r in zip(kod, sec)},
            "dosya_tarihi": datetime.strptime(tarihler[-1], "%d/%m/%Y").date().isoformat()}


def resmi_liste_indir(endeks=ENDEKS_KODU, zaman_asimi=30):
    """Resmî dosyayı indirir ve ayıklar (ağ gerekir). Hata olursa istisna fırlatır; mevcut liste değişmez."""
    import requests
    r = requests.get(KAYNAK_URL, timeout=zaman_asimi, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    try:
        metin = r.content.decode("utf-8")
    except UnicodeDecodeError:
        metin = r.content.decode("cp1254")
    return resmi_liste_ayikla(metin, endeks)


def liste_kaydet(ay, dosya=LISTE, indirme=None):
    indirme = indirme or istanbul_simdi()
    dt = date.fromisoformat(ay["dosya_tarihi"])
    kayit = {"endeks": "BIST 50", "endeks_kodu": ENDEKS_KODU, "kaynak": "Borsa İstanbul, endeks bileşen dosyası",
             "kaynak_url": KAYNAK_URL, "kaynak_sayfa": KAYNAK_SAYFA, "dosya_tarihi": ay["dosya_tarihi"],
             "indirme": f"{indirme:%Y-%m-%d %H:%M}", "gecerlilik_son": _ceyrek_sonu(dt).isoformat(),
             "not": "Bileşenler her çeyrek başında (Ocak, Nisan, Temmuz, Ekim) değişebilir; geçerlilik sonu bu dönemin "
                    "son günüdür. Güncellemek için: python -m tarayici --liste",
             "adet": len(ay["semboller"]), "semboller": ay["semboller"], "adlar": ay["adlar"]}
    Path(dosya).write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    return kayit


def liste_oku(dosya=LISTE):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def liste_eski_mi(liste, bugun=None):
    """Geçerlilik sonu geçtiyse True (liste yoksa da True)."""
    if not liste or not liste.get("gecerlilik_son"):
        return True
    bugun = bugun or istanbul_simdi().date()
    return bugun > date.fromisoformat(liste["gecerlilik_son"])


LISTE_ALAN = {"endeks", "endeks_kodu", "kaynak", "kaynak_url", "kaynak_sayfa", "dosya_tarihi", "indirme", "gecerlilik_son", "not", "adet", "semboller", "adlar"}
ORTAK_EN_AZ = 35                                                    # bir çeyrekte birkaç hisse değişir; 50'nin 15'inden çoğu değiştiyse dosya başka bir şeydir


def liste_denetle(liste):
    """bist50.json'un sorunları (boşsa sağlam): yalnız resmî alanlar, 50 ayrı BIST kodu, kod-ad uyumu."""
    import re
    if not isinstance(liste, dict):
        return ["sözlük değil"]
    s, k = [], liste.get("semboller")
    if set(liste) != LISTE_ALAN:
        s.append(f"beklenmeyen ya da eksik alan {sorted(set(liste) ^ LISTE_ALAN)}")
    if not isinstance(k, list) or len(k) != 50 or len(set(k)) != 50 or any(not isinstance(z, str) or not re.fullmatch(r"[A-Z0-9]{3,6}\.IS", z) for z in k):
        s.append("50 ayrı BIST kodu yok")
    elif not isinstance(liste.get("adlar"), dict) or set(liste["adlar"]) != set(k) or any(not isinstance(v, str) or len(v) > 60 for v in liste["adlar"].values()):
        s.append("adlar kodlarla uyuşmuyor")
    return s


def liste_tazele(bugun=None, indir=resmi_liste_indir, dosya=LISTE):
    """Çeyrek bittiyse yeni BIST 50 listesini Borsa İstanbul'dan alır (akşam görevi çağırır). Dosya yeni döneme ait değilse, eksikse ya da eskisine benzemiyorsa eldeki liste DEĞİŞMEZ.
    Dönüş: söylenecek söz; yapılacak bir şey yoksa None."""
    eski = liste_oku(dosya)
    if not liste_eski_mi(eski, bugun):
        return None
    try:
        ay = indir()
    except Exception as ex:
        return f"BIST 50 listesi yenilenemedi ({type(ex).__name__}); eski liste kullanılıyor, yarın yeniden denenir."
    if eski and ay["dosya_tarihi"] <= eski["gecerlilik_son"]:
        return "Borsa İstanbul yeni dönemin BIST 50 listesini daha yayımlamadı; eski liste kullanılıyor, yarın yeniden denenir."
    y, e = set(ay["semboller"]), set((eski or {}).get("semboller") or [])
    if len(ay["semboller"]) != 50 or len(y) != 50 or (e and len(y & e) < ORTAK_EN_AZ):
        return f"BIST 50 listesi yenilenmedi: gelen dosya beklendiği gibi değil ({len(y)} hisse, {len(y & e)} ortak). Elle bak: python -m tarayici --liste"
    gecici = Path(dosya).with_suffix(".tmp")
    k = liste_kaydet(ay, gecici)
    if liste_denetle(k):
        gecici.unlink()
        return "BIST 50 listesi yenilenmedi: " + "; ".join(liste_denetle(k))
    gecici.replace(dosya)
    ad = lambda q: ", ".join(sorted(z.removesuffix(".IS") for z in q)) or "yok"
    return f"BIST 50 listesi yenilendi ({k['dosya_tarihi']}). Giren: {ad(y - e)}. Çıkan: {ad(e - y)}."


# ---------------------------------------------------------------- veri
def istanbul_simdi():
    return datetime.now(timezone.utc) + timedelta(hours=3)


def kapanmamisi_at(x, sembol, simdi):
    """Bugünün mumu henüz kapanmadıysa (BIST 18:30 öncesi) atar. olcum.gunluk_defter._kesinlesmemisi_at ile aynı kural."""
    if x is None or not len(x):
        return x
    if pd.Timestamp(x.index[-1]).date() == simdi.date():
        kapandi = (simdi.hour, simdi.minute) >= KAPANIS_SAATI if (sembol.endswith(".IS") or sembol.startswith("XU")) else False
        if not kapandi:
            return x.iloc[:-1]
    return x


def _ayikla(df, s, tek):
    if tek and not isinstance(df.columns, pd.MultiIndex):
        x = df
    else:
        x = df[s]
    x = x[["Open", "High", "Low", "Close", "Volume"]].astype(float).dropna(subset=["Close"])
    idx = pd.DatetimeIndex(x.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    x.index = idx.normalize()
    return x[~x.index.duplicated(keep="last")].sort_index()


def veri_indir(semboller, simdi=None, ilerleme=None, parca=10, period="5y", indirici=None):
    """yf.download ile parça parça toplu indirme. Dönüş: ({sembol: OHLCV}, {sembol: neden}).
    Bir parça ya da bir sembol hata verirse diğerleri sürer. ilerleme(oran 0–1, metin) çağrılır."""
    gercek = indirici is None
    if gercek:
        import yfinance as yf

        def indirici(liste):
            return yf.download(liste, period=period, auto_adjust=True, group_by="ticker", threads=True, progress=False)
    simdi = simdi or istanbul_simdi()
    veri, hata = {}, {}
    sem = list(dict.fromkeys(semboller))
    parcalar = [sem[i:i + parca] for i in range(0, len(sem), parca)]
    for i, p in enumerate(parcalar):
        if ilerleme:
            ilerleme(i / max(len(parcalar), 1), f"Veri indiriliyor ({min((i + 1) * parca, len(sem))}/{len(sem)})")
        try:
            df = indirici(p)
        except Exception:
            df = None
        for s in p:
            try:
                if df is None or df.empty:
                    raise ValueError("boş")
                x = kapanmamisi_at(_ayikla(df, s, len(p) == 1), s, simdi)
                if x is None or not len(x):
                    raise ValueError("boş")
                veri[s] = x
            except Exception:
                hata[s] = "veri alınamadı"
    if gercek and veri:                                                # Yahoo'nun geç ya da eksik verdiği işlem günü; açık mum yine atılır
        try:
            from veri import bosluk_doldur
            dolu = bosluk_doldur(veri)
            veri = {s: x if x is veri[s] else kapanmamisi_at(x, s, simdi) for s, x in dolu.items()}
        except Exception:
            pass
    if ilerleme:
        ilerleme(1.0, "Veri indirildi")
    return veri, hata


def veri_getir(semboller, simdi=None, ilerleme=None, yenile=False, dosya=ONBELLEK, indirici=None):
    """Önbellekli indirme. Aynı gün, aynı kapanış durumu (18:30 öncesi/sonrası) ve 30 dakikadan yeni ise diskten okur."""
    simdi = simdi or istanbul_simdi()
    anahtar = (simdi.date().isoformat(), (simdi.hour, simdi.minute) >= KAPANIS_SAATI, tuple(sorted(semboller)))
    dosya = Path(dosya)
    if not yenile and dosya.exists():
        try:
            k = pickle.loads(dosya.read_bytes())
            if k.get("anahtar") == anahtar and time.time() - k.get("zaman", 0) < ONBELLEK_SN:
                if ilerleme:
                    ilerleme(1.0, "Veri önbellekten okundu")
                return k["veri"], k["hata"]
        except Exception:
            pass
    veri, hata = veri_indir(semboller, simdi, ilerleme, indirici=indirici)
    try:
        dosya.parent.mkdir(parents=True, exist_ok=True)
        dosya.write_bytes(pickle.dumps({"anahtar": anahtar, "zaman": time.time(), "veri": veri, "hata": hata}))
    except Exception:
        pass
    return veri, hata


# ---------------------------------------------------------------- piyasa ışığı
def piyasa(xu):
    """trader_kurulum.piyasa_isigi + 200 günlük ortalama (BEKLE cümlesi için)."""
    import trader_kurulum as T
    p = dict(T.piyasa_isigi(xu))
    try:
        p["sma200"] = float(xu["Close"].astype(float).rolling(200).mean().iloc[-1])
    except Exception:
        p["sma200"] = None
    return p


# ---------------------------------------------------------------- tek hisse
def _ilk_cumle(m):
    m = (m or "").strip()
    if not m:
        return ""
    i = m.find(". ")
    return m if i < 0 else m[:i + 1]


def _kisa_kart(d, sembol):
    import islem_plani as P
    from seviyeler import trend_cizgileri
    try:
        tc = trend_cizgileri(d)
    except Exception:
        tc = None
    return P.kisa_vade_plani(d, tc, bist=True, sembol=sembol, olasilik=False)


def _kurulumlar(d, hd=None, t=None):
    import trader_kurulum as T
    hd = T.hazirla(d) if hd is None else hd
    t = len(hd) - 1 if t is None else t
    return T.kurulumlar_t(hd, t)


def hisse_tara(d, sembol, piy, hd=None, t=None, kart=None, kurulum=None):
    """Bir hissenin bugünkü (d'nin son günü) tek sonucu. d: gostergeler kolonlu, t gününde biten veri.
    hd/t: trader_kurulum.hazirla serisi ve t'nin konumu (ölçümde bir kez hesaplanır); verilmezse d'den.
    kart / kurulum: önceden hesaplanmış kısa vade kartı ve K1–K4 listesi (test ve ölçüm için).
    Dönüş: {sembol, tarih, fiyat, atr, sonuc, kaynak, giris, stop, tp1, rr, neden, kosul, uzaklik_atr, kisa_durum, piyasa}."""
    c = float(d["Close"].iloc[-1])
    a = float(d["ATR"].iloc[-1]) if "ATR" in d else float("nan")
    k = kart if kart is not None else _kisa_kart(d, sembol)
    ks = kurulum if kurulum is not None else _kurulumlar(d, hd, t)
    pd_ = (piy or {}).get("durum")
    out = {"sembol": sembol, "tarih": pd.Timestamp(d.index[-1]), "fiyat": c, "atr": a, "sonuc": UZAK, "kaynak": None,
           "giris": None, "stop": None, "tp1": None, "rr": None, "neden": "", "kosul": "", "uzaklik_atr": None,
           "kisa_durum": k.get("durum"), "piyasa": pd_}
    # alım adayları
    aday = []
    p = k.get("plan") or {}
    if k.get("durum") == "simdi_al":
        aday.append(("kisa", D(p.get("giris")), D(p.get("stop")), D(p.get("tp1"))))
    for z in ks or []:
        aday.append((z["kod"], adima_yuvarla(c), adima_yuvarla(z.get("stop")), adima_yuvarla(z.get("tp1"))))
    gecerli = []
    for kay, g, s, h in aday:
        rr = risk_odul(g, s, h)
        if rr is not None and rr >= RR_MIN:
            gecerli.append((rr, kay, g, s, h))
    gecerli.sort(key=lambda z: (-z[0], KAYNAK_SIRA[z[1]]))
    if gecerli:
        rr, kay, g, s, h = gecerli[0]
        out.update(kaynak=kay, giris=g, stop=s, tp1=h, rr=rr)
        if pd_ in ("yesil", "sari"):
            out["sonuc"] = UYGUN
            out["neden"] = NEDEN_UYGUN[kay] + (" Piyasa temkinli: yarım boyut." if pd_ == "sari" else "")
            return out
        out["sonuc"] = BEKLE
        sma = (piy or {}).get("sma200")
        out["kosul"] = ("BIST100 " + (fiyat_yaz(sma) + " (200 günlük ortalama)" if sma else "200 günlük ortalamasını")
                        + " üstüne çıkarsa")
        out["neden"] = "Hissede şart oluştu ama piyasa ışığı kırmızı; piyasa düzelmeden alım yok."
        return out
    # bekleme
    du = k.get("durum")
    if du in ("bekleme_emri", "kirilimda_al") and p:
        g, s, h = D(p.get("giris")), D(p.get("stop")), D(p.get("tp1"))
        rr = risk_odul(g, s, h)
        if rr is not None and rr >= RR_MIN:
            out.update(sonuc=BEKLE, kaynak="kisa", giris=g, stop=s, tp1=h, rr=rr)
            if du == "bekleme_emri":
                b0, b1 = p.get("bant") or (None, None)
                out["kosul"] = f"{fiyat_yaz(b0)}–{fiyat_yaz(b1)} bandına gelip dönüş mumu yaparsa"
                out["uzaklik_atr"] = max(c - float(b1), 0.0) / a if b1 is not None and a > 0 else None
                out["neden"] = "Fiyat alım bandının üstünde; banda gelmesi beklenir."
            else:
                out["kosul"] = f"{fiyat_yaz(g)} üstünde hacimli kapanış yaparsa"
                out["uzaklik_atr"] = max(float(g) - c, 0.0) / a if a > 0 else None
                out["neden"] = "Fiyat direncin hemen altında; kırılım beklenir."
            if pd_ not in ("yesil", "sari"):
                out["neden"] += " Piyasa ışığı da kırmızı."
            return out
    # uzak dur
    if du == "aciga_satis":
        from islem_plani import satis_nedeni      # PLAN.md 40: "yön aşağı" yalnız eğilim aşağıyken (Özet ile aynı cümle)
        out["neden"] = satis_nedeni(k)
    elif du == "simdi_al":
        out["neden"] = "Risk/ödül 1,5'in altında ya da zarar kes yok."
    else:
        out["neden"] = _ilk_cumle(k.get("neden")) or "Kısa vadede uygun alım yeri yok."
    return out


# ---------------------------------------------------------------- bütün liste
def _sira_ek(n):
    """Türkçe iyelik eki: 2'si, 11'i, 3'ü, 6'sı, 9'u, 40'ı."""
    n = int(n)
    if n == 0:
        return "0'ı"
    son = {1: "i", 2: "si", 3: "ü", 4: "ü", 5: "i", 6: "sı", 7: "si", 8: "i", 9: "u"}
    onlar = {10: "u", 20: "si", 30: "u", 40: "ı", 50: "si", 60: "ı", 70: "i", 80: "i", 90: "ı"}
    if n % 100 == 0:
        return f"{n}'ü"
    b = n % 10
    return f"{n}'{son[b]}" if b else f"{n}'{onlar[n % 100]}"


def ozet_cumlesi(n_liste, n_uygun, n_bekle):
    """'50 hisseden 2'si uygun, 11'i beklemede.'"""
    u = f"{_sira_ek(n_uygun)} uygun" if n_uygun else "hiçbiri uygun değil"
    b = f"{_sira_ek(n_bekle)} beklemede" if n_bekle else "beklemede olan yok"
    return f"{n_liste} hisseden {u}, {b}."


def tara(veriler, xu, liste, hatalar=None, ilerleme=None):
    """veriler: {sembol: OHLCV} (kapanmış mumlar). Dönüş: {tarih, piyasa, uygun, bekle, uzak, hatalar, ozet, ...}.
    Bir hisse hata verirse tarama durmaz; hisse 'veri alınamadı' listesine yazılır."""
    from gostergeler import gostergeler
    semboller = list(liste)
    hatalar = dict(hatalar or {})
    piy = piyasa(xu) if xu is not None and len(xu) else {"durum": None, "metin": "Endeks verisi yok", "renk": "#9CA3AF",
                                                          "sma200": None, "aciklama": ""}
    sonlar = [x.index[-1] for s, x in veriler.items() if s in semboller and x is not None and len(x)]
    tarih = max(sonlar) if sonlar else None
    sonuc = []
    for i, s in enumerate(semboller):
        if ilerleme:
            ilerleme(i / max(len(semboller), 1), f"{s.replace('.IS', '')} taranıyor ({i + 1}/{len(semboller)})")
        if s in hatalar:
            continue
        x = veriler.get(s)
        if x is None or not len(x):
            hatalar[s] = "veri alınamadı"
            continue
        if len(x) < MIN_GUN:
            hatalar[s] = f"veri yetersiz ({len(x)} gün)"
            continue
        if tarih is not None and x.index[-1] < tarih:
            hatalar[s] = f"son veri {pd.Timestamp(x.index[-1]):%d.%m.%Y}, güncel değil"
            continue
        try:
            dg = gostergeler(x)
            r = hisse_tara(dg, s, piy)
            if r["sonuc"] == UYGUN:               # PLAN.md 40: yalnız bilgi (Bugün kartı ↔ Özet rejim eşiği); sonucu değiştirmez
                import karar_dili as KD
                r["rejim"] = KD.rejim_oku(dg)["kod"]
            sonuc.append(r)
        except Exception:
            hatalar[s] = "hesaplanamadı"
    if ilerleme:
        ilerleme(1.0, "Tarama bitti")
    uy = sorted([r for r in sonuc if r["sonuc"] == UYGUN], key=lambda r: (-r["rr"], r["sembol"]))
    be = sorted([r for r in sonuc if r["sonuc"] == BEKLE],
                key=lambda r: (r["uzaklik_atr"] if r["uzaklik_atr"] is not None else 99, r["sembol"]))
    uz = sorted([r for r in sonuc if r["sonuc"] == UZAK], key=lambda r: r["sembol"])
    return {"tarih": tarih, "piyasa": piy, "uygun": uy, "bekle": be, "uzak": uz, "hatalar": hatalar,
            "n_liste": len(semboller), "ozet": ozet_cumlesi(len(semboller), len(uy), len(be)),
            "uygun_yok": None if uy else UYGUN_YOK, "zaman": istanbul_simdi()}


def tam_tarama(liste=None, simdi=None, ilerleme=None, yenile=False, indirici=None):
    """Listeyi okur, veriyi indirir (önbellekli) ve tarar. ilerleme(oran, metin): indirme %0–40, hesap %40–100."""
    liste = liste or liste_oku()
    if not liste:
        raise RuntimeError("bist50.json bulunamadı; önce python -m tarayici --liste")
    sem = list(liste["semboller"])

    def ind(o, m):
        if ilerleme:
            ilerleme(0.4 * o, m)

    def hes(o, m):
        if ilerleme:
            ilerleme(0.4 + 0.6 * o, m)
    veri, hata = veri_getir(sem + [XU], simdi, ind, yenile=yenile, indirici=indirici)
    xu = veri.pop(XU, None)
    hata.pop(XU, None)
    r = tara(veri, xu, sem, hata, hes)
    r["liste_eski"] = liste_eski_mi(liste, (simdi or istanbul_simdi()).date())
    r["liste"] = {k: liste.get(k) for k in ("dosya_tarihi", "gecerlilik_son", "kaynak_url", "adet")}
    r["veri"] = veri
    r["xu"] = xu
    return r


# ---------------------------------------------------------------- işlem sonucu (ölçüm ve canlı defter aynı)
def islem_sonucu(x, t, stop, tp1, carpan=None, sure=SURE):
    """t günü UYGUN → t+1 açılış al; stop / TP1 gün içinde, en geç t+sure kapanışı (altyapi.simule ile aynı kural).
    x: OHLC (tarih indeksli), t: konum. carpan: gerçek fiyat çarpanı dizisi (None → 1).
    Dönüş: {durum: 'bekliyor'|'acilmadi'|'kapandi', giris, cikis, t_giris, t_cikis, gun, sonuc, net (Decimal)}."""
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    n = len(c)
    if t + sure >= n:
        return {"durum": "bekliyor"}
    st, tp = D(stop), D(tp1)
    g = D(o[t + 1])
    if g is None or g <= 0:
        return {"durum": "acilmadi", "neden": "açılış yok"}
    if g <= st or g >= tp:
        return {"durum": "acilmadi", "giris": g, "neden": "açılış zarar kesin altında" if g <= st else "açılış hedefin üstünde"}
    cik, j_c, neden = None, None, None
    for j in range(t + 1, t + sure + 1):
        oj, hj, lj = D(o[j]), D(h[j]), D(l[j])
        if j > t + 1 and oj <= st:
            cik, j_c, neden = oj, j, "stop"
            break
        if lj <= st:
            cik, j_c, neden = st, j, "stop"
            break
        if j > t + 1 and oj >= tp:
            cik, j_c, neden = oj, j, "tp1"
            break
        if hj >= tp:
            cik, j_c, neden = tp, j, "tp1"
            break
    if cik is None:
        j_c, cik, neden = t + sure, D(c[t + sure]), "sure"
    cg = 1 if carpan is None else carpan[t + 1]
    cc = 1 if carpan is None else carpan[j_c]
    return {"durum": "kapandi", "giris": g, "cikis": cik, "t_giris": t + 1, "t_cikis": j_c, "gun": j_c - t,
            "sonuc": neden, "net": net_getiri(g, cik, cg, cc)}


def endeks_getirisi(xu, giris_tarih, cikis_tarih):
    """XU100: giriş günü açılışından çıkış günü kapanışına (Decimal). Açılış yoksa önceki kapanış. Veri yoksa None."""
    try:
        a = xu["Open"].get(pd.Timestamp(giris_tarih))
        if a is None or not np.isfinite(a) or a <= 0:
            a = float(xu["Close"].loc[:pd.Timestamp(giris_tarih)].iloc[-2])
        b = float(xu["Close"].loc[:pd.Timestamp(cikis_tarih)].iloc[-1])
    except Exception:
        return None
    return D(b) / D(a) - 1


def rastgele_dagilim(islemler, havuz, n=RASTGELE_N, tohum=TOHUM):
    """islemler: [(anahtar, gun)]; havuz: {(anahtar, gun): [fazla, ...]} (aynı gün, aynı evren, aynı tutma süresi).
    Her tekrarda her işlem için havuzdan rastgele bir fazla getiri; dönüş: tekrar ortalamaları (np.array)."""
    secim = [np.asarray(havuz.get(k) or [], float) for k in islemler]
    secim = [z for z in secim if len(z)]
    if not secim:
        return np.array([])
    rng = np.random.default_rng(tohum)
    top = np.zeros(n)
    for z in secim:
        top += z[rng.integers(0, len(z), size=n)]
    return top / len(secim)


# ---------------------------------------------------------------- canlı defter
DEFTER_ALAN = ["kayit", "veri_gunu", "sembol", "sonuc", "kaynak", "giris", "stop", "tp1", "rr", "kapanis", "piyasa", "neden"]


def defter_satirlari(tarama):
    if tarama.get("tarih") is None:
        return []
    gun = f"{pd.Timestamp(tarama['tarih']):%Y-%m-%d}"
    piy = (tarama.get("piyasa") or {}).get("durum") or ""
    out = []
    for r in tarama["uygun"] + tarama["bekle"] + tarama["uzak"]:
        out.append({"veri_gunu": gun, "sembol": r["sembol"], "sonuc": r["sonuc"], "kaynak": r["kaynak"] or "",
                    "giris": r["giris"], "stop": r["stop"], "tp1": r["tp1"], "rr": r["rr"],
                    "kapanis": D(round(r["fiyat"], 4)), "piyasa": piy, "neden": r["neden"]})
    for s, m in (tarama.get("hatalar") or {}).items():
        out.append({"veri_gunu": gun, "sembol": s, "sonuc": VERI_YOK, "kaynak": "", "giris": None, "stop": None,
                    "tp1": None, "rr": None, "kapanis": None, "piyasa": piy, "neden": m})
    return out


def deftere_yaz(satirlar, dosya=DEFTER, bas=CANLI_BAS, zaman=None):
    """Aynı sembol + veri günü bir kez. Dönüş: yazılan satır sayısı (hata −1)."""
    dosya = Path(dosya)
    try:
        eski = pd.read_csv(dosya, dtype=str, encoding="utf-8-sig") if dosya.exists() else None
        var = set(zip(eski["veri_gunu"], eski["sembol"])) if eski is not None and len(eski) else set()
        yeni = [r for r in satirlar if pd.Timestamp(r["veri_gunu"]) >= bas and (r["veri_gunu"], r["sembol"]) not in var]
        if not yeni:
            return 0
        bas_yaz = not dosya.exists()
        zaman = zaman or f"{istanbul_simdi():%Y-%m-%d %H:%M}"
        with open(dosya, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=DEFTER_ALAN)
            if bas_yaz:
                w.writeheader()
            for r in yeni:
                z = dict(r, kayit=zaman)
                w.writerow({k: ("" if z.get(k) is None else str(z.get(k))) for k in DEFTER_ALAN})
        return len(yeni)
    except Exception:
        return -1


def defter_oku(dosya=DEFTER):
    dosya = Path(dosya)
    if not dosya.exists():
        return pd.DataFrame(columns=DEFTER_ALAN)
    return pd.read_csv(dosya, dtype=str, encoding="utf-8-sig", keep_default_na=False)


def puanla(ohlc, xu, dosya=DEFTER, n_min=CANLI_MIN_N, olcum=None):
    """Canlı defterdeki UYGUN satırlarını 5 iş günü dolunca puanlar (ölçümle aynı işlem kuralı ve maliyet).
    ohlc: {sembol: OHLC}; xu: XU100 OHLC. Aynı hissede açık işlem varken yeni işlem açılmaz.
    Rastgele seçim: aynı gün defterdeki BIST 50 listesinden (veri_yok hariç) hisse, aynı tutma süresi."""
    df = defter_oku(dosya)
    out = {"kayit": len(df), "gun": int(df["veri_gunu"].nunique()) if len(df) else 0, "uygun": 0, "kapanan": 0,
           "bekleyen": 0, "acilmadi": 0, "ort_net": None, "ort_fazla": None, "rastgele_ort": None, "rastgele_95": None,
           "tp1_orani": None, "min_n": n_min, "gecti": None, "islemler": []}
    if not len(df):
        return out
    uy = df[df["sonuc"] == UYGUN].sort_values(["sembol", "veri_gunu"])
    out["uygun"] = len(uy)
    isl, anahtar = [], []
    havuz = {}
    son_cikis = {}
    for _, r in uy.iterrows():
        x = ohlc.get(r.sembol)
        t_ = pd.Timestamp(r.veri_gunu)
        if x is None or t_ not in x.index:
            out["bekleyen"] += 1
            continue
        t = int(x.index.get_loc(t_))
        if r.sembol in son_cikis and t < son_cikis[r.sembol]:
            continue                      # aynı hissede açık işlem var
        z = islem_sonucu(x, t, r.stop, r.tp1)
        if z["durum"] == "bekliyor":
            out["bekleyen"] += 1
            continue
        if z["durum"] == "acilmadi":
            out["acilmadi"] += 1
            continue
        son_cikis[r.sembol] = z["t_cikis"]
        eg = endeks_getirisi(xu, x.index[z["t_giris"]], x.index[z["t_cikis"]]) if xu is not None else None
        fz = None if eg is None else z["net"] - eg
        isl.append({"veri_gunu": r.veri_gunu, "sembol": r.sembol, "sonuc": z["sonuc"], "gun": z["gun"], "net": z["net"],
                    "fazla": fz})
        k = (r.veri_gunu, z["gun"])
        anahtar.append(k)
        if k not in havuz:
            ayni = df[(df["veri_gunu"] == r.veri_gunu) & (df["sonuc"] != VERI_YOK)]["sembol"]
            hv = []
            for s2 in ayni:
                y = ohlc.get(s2)
                if y is None or t_ not in y.index:
                    continue
                t2 = int(y.index.get_loc(t_))
                if t2 + z["gun"] >= len(y):
                    continue
                g2, c2 = D(y["Open"].iloc[t2 + 1]), D(y["Close"].iloc[t2 + z["gun"]])
                if g2 is None or c2 is None or g2 <= 0:
                    continue
                e2 = endeks_getirisi(xu, y.index[t2 + 1], y.index[t2 + z["gun"]]) if xu is not None else None
                if e2 is not None:
                    hv.append(float(net_getiri(g2, c2) - e2))
            havuz[k] = hv
    out["kapanan"] = len(isl)
    out["islemler"] = isl
    if isl:
        net = [i["net"] for i in isl]
        fz = [i["fazla"] for i in isl if i["fazla"] is not None]
        out["ort_net"] = sum(net) / len(net)
        out["ort_fazla"] = sum(fz) / len(fz) if fz else None
        out["tp1_orani"] = sum(i["sonuc"] == "tp1" for i in isl) / len(isl)
        dag = rastgele_dagilim(anahtar, havuz)
        if len(dag):
            out["rastgele_ort"], out["rastgele_95"] = float(dag.mean()), float(np.quantile(dag, 0.95))
    if out["kapanan"] >= n_min and out["ort_fazla"] is not None and out["rastgele_95"] is not None:
        out["gecti"] = bool(out["ort_net"] > 0 and out["ort_fazla"] > 0 and float(out["ort_fazla"]) > out["rastgele_95"])
    return out


def canli_json_yaz(p, dosya=CANLI_JSON):
    z = {k: (float(v) if isinstance(v, Decimal) else v) for k, v in p.items() if k != "islemler"}
    z["yazildi"] = f"{istanbul_simdi():%Y-%m-%d %H:%M}"
    Path(dosya).parent.mkdir(parents=True, exist_ok=True)
    Path(dosya).write_text(json.dumps(z, ensure_ascii=False, indent=1), encoding="utf-8")


def canli_oku(dosya=CANLI_JSON):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def olcum_oku(dosya=OLCUM_JSON):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def kanit_durumu(olcum=None, canli=None):
    """('kanitli' | 'kanitsiz', kısa cümle). Kanıtlı ancak geçmiş test VE canlı kayıt (≥ 30) geçti."""
    olcum = olcum if olcum is not None else olcum_oku()
    canli = canli if canli is not None else canli_oku()
    gt = (olcum or {}).get("gecti")
    cg = (canli or {}).get("gecti")
    if gt and cg:
        return "kanitli", "Geçmiş testte ve canlı kayıtta tuttu."
    return "kanitsiz", KANIT_NOTU


def karne_cumlesi(p, olcum=None):
    """Canlı karne için tek satır."""
    if not p or not p.get("kayit"):
        return "BIST 50 tarayıcı defteri: henüz kayıt yok; akşam defteri her iş günü taramayı yazar."
    s = (f"BIST 50 tarayıcı defteri: {p['gun']} gün, {p['uygun']} UYGUN kaydı; sonuçlanan {p['kapanan']} işlem "
         f"(en az {p['min_n']} gerekir)")
    if p.get("kapanan"):
        s += (f", işlem başı net {yuzde(p['ort_net'], 2)}, XU100'e göre {yuzde(p['ort_fazla'], 2)}"
              + (f", rastgele seçimin %95 dilimi {yuzde(p['rastgele_95'], 2)}" if p.get("rastgele_95") is not None else ""))
    s += "."
    if p.get("gecti") is True:
        s += " Canlıda şartı geçti."
    elif p.get("gecti") is False:
        s += " Canlıda şartı geçmedi."
    if olcum is not None:
        s += " Geçmiş test: " + ("geçti." if olcum.get("gecti") else "geçmedi (RAPOR_32).")
    return s


def aksam_calis(simdi=None, yazdir=print):
    """Akşam defterinin adımı: tara, deftere yaz, puanla, canlı JSON yaz. Hata olursa yalnızca bu adım atlanır."""
    simdi = simdi or istanbul_simdi()
    r = tam_tarama(simdi=simdi, yenile=True)
    import bugun as BG   # Bugün sayfasının özeti (yalnız piyasa verisi); yazılamazsa adım başarısız sayılır, sonra yeniden denenir
    BG.ozet_yaz(BG.ozet_olustur(r, simdi))
    try:     # BIST 50 kararları (analiz_motoru): Bugün sayfası bunu okur; hatası tarayıcıyı durdurmaz
        import motor_liste as ML
        ml = ML.olustur(r["veri"], r["xu"], yazildi=f"{simdi:%Y-%m-%d %H:%M}")
        ML.yaz(ml)
        yazdir("Motor kararları: " + ML.gorunum(ml)["sayim"])
    except Exception as ex:
        yazdir(f"Motor kararları yazılamadı ({type(ex).__name__}: {str(ex)[:80]}).")
    try:     # AL listesi (AL_SINYALI_PLAN.md): hatası tarayıcıyı ve akşam defterini durdurmaz
        import al_sinyali as AS
        AS.aksam_calis(r["veri"], r["xu"], simdi, yazdir)
    except Exception as ex:
        yazdir(f"AL listesi yazılamadı ({type(ex).__name__}: {str(ex)[:80]}).")
    n = deftere_yaz(defter_satirlari(r))
    yazdir(f"BIST 50 tarayıcı ({pd.Timestamp(r['tarih']):%d.%m.%Y}): {r['ozet']} Deftere {max(n, 0)} satır yazıldı"
           + (f"; veri alınamadı: {', '.join(s.replace('.IS', '') for s in r['hatalar'])}" if r["hatalar"] else "") + ".")
    if r["uygun"]:
        yazdir("  Uygun: " + ", ".join(f"{z['sembol'].replace('.IS', '')} (R/Ö {rr_yaz(z['rr'])})" for z in r["uygun"]))
    if r["liste_eski"]:
        yazdir("  Uyarı: BIST 50 listesinin geçerlilik süresi doldu; python -m tarayici --liste")
    p = puanla(r["veri"], r["xu"])
    canli_json_yaz(p)
    yazdir("  " + karne_cumlesi(p, olcum_oku()))
    return r, p


def main(argv=None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if "--liste" in argv:
        ay = resmi_liste_indir()
        k = liste_kaydet(ay)
        print(f"bist50.json yazıldı: {k['adet']} hisse, dosya tarihi {k['dosya_tarihi']}, geçerlilik sonu {k['gecerlilik_son']}.")
        return
    r = tam_tarama(ilerleme=lambda o, m: print(f"\r{o * 100:5.1f}% {m:<40}", end="", flush=True))
    print()
    print(f"Veri günü {pd.Timestamp(r['tarih']):%d.%m.%Y} · {r['piyasa'].get('metin')} · {r['ozet']}")
    for z in r["uygun"]:
        print(f"  UYGUN {z['sembol']:<10} giriş {fiyat_yaz(z['giris'])} zarar kes {fiyat_yaz(z['stop'])} hedef "
              f"{fiyat_yaz(z['tp1'])} R/Ö {rr_yaz(z['rr'])} [{z['kaynak']}] {z['neden']}")
    if not r["uygun"]:
        print("  " + UYGUN_YOK)
    for z in r["bekle"]:
        print(f"  BEKLE {z['sembol']:<10} {z['kosul']}")
    if r["hatalar"]:
        print("  Veri alınamadı:", r["hatalar"])


if __name__ == "__main__":
    main()
