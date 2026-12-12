"""Trader analizi: bir trader'ın grafiğe bakınca okuduğu şeyleri sade Türkçe ve sayılarla çıkarır.

Rakiplerin ve analistlerin yöntemlerinden alınanlar (araştırma: olcum/ARASTIRMA_TEKNIK.md):
  - Piyasa yapısı: yükselen/alçalan tepe ve dipler, yapı kırılımı (BOS) ve yapı değişimi (CHoCH)
  - Yatay bant (konsolidasyon) kutusu, kırılımı, ölçülen hedef (bant yüksekliği kadar)
  - Sıkışma: Bollinger genişliğinin 6 aylık dar dilimi, Bollinger'ın Keltner içine girmesi, dar gün (NR7), iç mum
  - Momentum: RSI ve kendi ortalaması, MACD histogramının dönüşü, fiyat–RSI uyumsuzluğu
  - Hareketli ortalama dizilimi, eğimleri, en yakın dinamik destek/direnç
  - Hacim: hacim profili (POC, değer alanı), son dipten/zirveden çapalı VWAP, OBV uyumsuzluğu, yükselen/düşen gün hacmi
  - Mum formasyonları (çekiç, yutan, doji, iç mum, sabah/akşam yıldızı) ve grafik formasyonları
    (ikili dip/tepe, TOBO/OBO, üçgenler), Fibonacci düzeltmesi
  - Haftalık grafik
  - Trading Central biçiminde sonuç: tercih (ana senaryo), pivot (karar seviyesi), alternatif senaryo, hedefler
    ve "onay listesi"; Autochartist biçiminde her olayın yanında geçmiş istatistiği

Bu modül KARAR VERMEZ: karar motor.karar()'dan gelir (PLAN.md tek kaynak kuralı). Buradaki görüş tarif edicidir;
her olayın geçmişteki sonucu olcum/trader_testi.py ile ölçülür ve yanında yazılır.
Geleceği görme yasağı: tepe/dipler ancak sağında SWING_N mum oluştuktan sonra kullanılır; olay_serileri()
her gün için yalnızca o güne kadarki veriyi kullanır (tests/test_trader.py doğrular).
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from gostergeler import ema, gostergeler, rsi
from seviyeler import _pivotlar

SWING_N = 5                       # tepe/dip: sağında ve solunda 5 mum (seviyeler.py ile aynı)
BANT_L = (8, 10, 12, 15, 20, 25, 30, 40, 50, 60)
BANT_MIN = 8
BANT_OLCUM_MIN = 10               # ölçümde en az 10 günlük bant
BANT_ATR = 3.5                    # bant yüksekliği en fazla 3,5 ATR
BANT_EGIM = 0.6                   # bant içinde net kayma, yüksekliğin en fazla %60'ı (yavaş trend bant sayılmaz)
SIKISMA_YUZDELIK = 0.15
IST_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "trader_istatistik.json"
GORUNUM_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "gorunum.json"   # olcum/gorunum_testi.py
VWAP_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "vwap_istatistik.json"   # olcum/vwap_testi.py
OKUMA_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "okumalar_istatistik.json"   # olcum/okumalar_testi.py
REJIM_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "rejim_istatistik.json"       # olcum/rejim_testi.py
REJIM_GRUP_AD = {"trend": "trend rejiminde", "dar": "dar bantta (sıkışma)", "yatay": "yatay / geçiş rejiminde",
                 "oynak": "yüksek volatilitede", "yukselis": "piyasa yükselişteyken", "dusus": "piyasa düşüşteyken",
                 "karisik": "piyasa karışıkken"}
POZ, NEG, NOTR = "poz", "neg", "ai"


# ---------------------------------------------------------------- yardımcılar
def _f(x):
    if x is None or not math.isfinite(x):
        return "—"
    nd = 4 if abs(x) < 1 else 2
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _y(x, nd=1):
    if x is None or not math.isfinite(x):
        return "—"
    return f"{'+' if x >= 0 else '-'}%{abs(x) * 100:.{nd}f}".replace(".", ",")


def _k(x, nd=1):
    """Türkçe ondalık: 1,7"""
    return f"{x:.{nd}f}".replace(".", ",")


def _son(d, k, i=-1):
    try:
        v = float(d[k].iloc[i])
        return v if math.isfinite(v) else None
    except Exception:
        return None


def hazirla(d):
    """OHLCV ya da gostergeler() çıktısı alır; kapanışı boş satırları atar, eksik gösterge kolonlarını ekler."""
    if d["Close"].isna().any():
        d = d[d["Close"].notna()]
    if "ATR" in d and "MACDh" in d and "BBu" in d:
        return d
    return gostergeler(d)


def istatistik_oku(dosya=IST_DOSYA):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return {}


def gorunum_olcumu(dosya=GORUNUM_DOSYA):
    """Görünüm etiketinin ölçüm sonucu (RAPOR_8). Dönüş: (gecti: bool, not: str). Ölçüm yoksa geçmemiş sayılır."""
    try:
        g = json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return False, "Bu özet etiket henüz ölçülmedi; yön ima etmez."
    if g.get("gecti"):
        return True, "Bu özet etiket test görmemiş dönemde beklenen yönde ayrıştırdı (olcum/RAPOR_8_GORUNUM.md)."
    try:
        d = g["ozet"]["dogrulama"]
        ek = (f" Doğrulama döneminde 'olumlu' günlerin 10 gün sonrası ortalama {_y(d['OLUMLU']['ort'])}, "
              f"'olumsuz' günlerin {_y(d['OLUMSUZ']['ort'])} oldu.")
    except Exception:
        ek = ""
    return False, ("Bu özet etiket ölçüldü ve sonraki getiriyi ayırt etmedi (olcum/RAPOR_8_GORUNUM.md);" + ek +
                   " Grafiğin bugünkü tarifidir, al/sat yönü ima etmez.")


def vwap_notu(dosya=VWAP_DOSYA):
    """Çapalı VWAP okumasının ölçüm sonucu (RAPOR_14), tek cümle. Ölçüm yoksa None."""
    try:
        ist = json.loads(Path(dosya).read_text(encoding="utf-8"))
        v1, v2 = ist["v1_dip_alti"], ist["v2_tepe_ustu"]
        fz = lambda s: " / ".join(_y(s[dn]["10"]["fazla"], 2) for dn in ("gelistirme", "dogrulama", "son_sinav"))  # noqa: E731
    except Exception:
        return None
    if v1["gecti"] or v2["gecti"]:
        return ("Ölçüm (olcum/RAPOR_14_VWAP.md): "
                + ("dipten VWAP'ın altına iniş zayıflık uyarısı olarak testte tuttu" if v1["gecti"] else
                   "dipten VWAP'ın altına iniş uyarı olarak tutmadı")
                + "; " + ("tepeden VWAP'ın üstüne çıkış testte tuttu." if v2["gecti"] else
                          "tepeden VWAP'ın üstüne çıkış güç işareti olarak tutmadı."))
    don = ("gelistirme", "dogrulama", "son_sinav")
    sifir = all((v[dn]["10"]["fazla_alt"] or 0) <= 0 <= (v[dn]["10"]["fazla_ust"] or 0) for v in (v1, v2) for dn in don)
    ters = all((v2[dn]["10"]["fazla"] or 0) < 0 for dn in don)
    return ("Ölçüldü, yön tahmini olarak tutmadı (olcum/RAPOR_14_VWAP.md): fiyatın dipten VWAP'ın altına inmesinden sonraki "
            f"10 günde endekse göre {fz(v1)}, tepeden VWAP'ın üstüne çıkmasından sonra {fz(v2)} (geliştirme / doğrulama / son "
            "12 ay)" + ("; tepeden VWAP'ın üstüne çıkış beklenenin tersine endeksin gerisinde kaldı" if ters else "")
            + ("; hiçbir dönemde %90 aralık sıfırı dışlamıyor" if sifir else "")
            + ". Bu seviyeler ortalama maliyeti tarif eder, destek/direnç ya da al/sat sinyali sayılmaz.")


def okuma_notu(anahtar, dosya=OKUMA_DOSYA):
    """Bir panel okumasının ölçüm sonucu (RAPOR_15), kısa parantez notu. Ölçüm yoksa boş metin."""
    try:
        z = json.loads(Path(dosya).read_text(encoding="utf-8"))[anahtar]
        fz = " / ".join(_y(z[dn]["10"]["fazla"], 2) for dn in ("gelistirme", "dogrulama", "son_sinav"))
    except Exception:
        return ""
    if z.get("gecti") and not z.get("zayif"):
        return f" (Testte tuttu: bu duruma girilen günden sonraki 10 günde endekse göre {fz}; olcum/RAPOR_15_OKUMALAR.md.)"
    if z.get("gecti"):
        return (f" (Ölçüm: şartı geçti ama etkisi küçük, tek başına sinyal sayılmaz; bu duruma girilen günden sonraki 10 günde "
                f"endekse göre {fz}, geliştirme / doğrulama / son 12 ay.)")
    return (f" (Ölçüldü, yön tahmini olarak tutmadı: bu duruma girilen günden sonraki 10 günde endekse göre {fz}, "
            "geliştirme / doğrulama / son 12 ay.)")


def rejim_ozeti(dosya=REJIM_DOSYA):
    """RAPOR_16 sonucu, kısa cümleler. Dönüş: {"uyari": str, "siralama": str} ya da ölçüm yoksa {}."""
    try:
        ist = json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return {}
    out = {}
    guclu, tutmuyor = [], []
    for u in ("geritest_asagi", "tuzak_yukari"):
        for b in ("hisse", "piyasa"):
            for g, z in ((ist.get("uyari") or {}).get(u, {}).get(b) or {}).items():
                ad = f"{'geri test' if u == 'geritest_asagi' else 'başarısız yukarı kırılım'} {REJIM_GRUP_AD.get(g, g)}"
                ad += " (zayıf)" if z.get("zayif") else ""
                if z.get("karar") == "guclu":
                    don_ad = {"gelistirme": "geliştirmede", "dogrulama": "doğrulamada", "son_sinav": "son 12 ayda"}
                    ince = [don_ad[dn] for dn in don_ad if (z.get(dn) or {}).get("fazla") is not None
                            and abs(z[dn]["fazla"] - z[dn]["diger"]) < 0.0005]
                    if ince:
                        ad += f" (ama {', '.join(ince)} diğer rejimlerle fark yok denecek kadar küçük)"
                    guclu.append(ad)
                elif z.get("karar") == "tutmuyor":
                    tutmuyor.append(ad)
    if ist.get("uyari"):
        if not guclu and not tutmuyor:
            out["uyari"] = ("Rejime göre bölündüğünde (hisse rejimi ve piyasa rejimi) hiçbir grupta belirgin fark gösterilemedi; "
                            "uyarı her rejimde aynı şekilde okunur (RAPOR_16).")
        else:
            out["uyari"] = ("Rejime göre bölündüğünde (RAPOR_16): "
                            + ("daha belirgin: " + ", ".join(guclu) if guclu else "")
                            + ("; " if guclu and tutmuyor else "")
                            + ("üç dönemde de tutmadı: " + ", ".join(tutmuyor) if tutmuyor else "")
                            + ". Kural değişmedi; uyarı her rejimde gösterilir.")
    s = ist.get("siralama") or {}
    if s:
        k = {g: z["karar"] for g, z in s.items() if not g.startswith("_")}
        zayif = [REJIM_GRUP_AD[g] for g, v in k.items() if v == "gecemiyor"]
        iyi = [REJIM_GRUP_AD[g] + " (aylık endekse göre " + " / ".join(
            _y(s[g][dn]["fazla"], 2) for dn in ("gelistirme", "dogrulama", "son_sinav")) + ")"
               for g, v in k.items() if v == "daha_iyi"]
        if zayif or iyi:
            out["siralama"] = ("Piyasa rejimine göre bölündüğünde (küçük örnek, bilgi amaçlı; RAPOR_16): "
                               + ("üç dönemde de endeksi geçemedi: " + ", ".join(zayif) if zayif else "")
                               + ("; " if zayif and iyi else "")
                               + ("üç dönemde de daha iyiydi: " + ", ".join(iyi) if iyi else "")
                               + ". Kural değişmedi: sıralama her rejimde aynı uygulanır.")
        else:
            out["siralama"] = ("Piyasa rejimine (XU100 50 ve 200 günlük ortalamaya göre) bölündüğünde hiçbir rejimde üç dönemde "
                               "tutarlı bir fark çıkmadı (küçük örnek, RAPOR_16); sıralama her rejimde aynı uygulanır.")
    return out


# ---------------------------------------------------------------- 1. tepe/dip ve piyasa yapısı
def swingler(d, n=SWING_N, bakis=300):
    """Teyitli tepe/dipler, zaman sırasıyla: {i, tarih, p, tur ('T'|'D'), etiket ('YT','AT','YD','AD' ya da None)}.
    i, d.tail(bakis) içindeki konumdur; tepe/dip ancak i+n. günde bilinir (son n gün tepe/dip olamaz)."""
    x = d.tail(bakis)
    h, l = x["High"].to_numpy(float), x["Low"].to_numpy(float)
    ph, pl = _pivotlar(h, l, n)
    pts = sorted([(int(i), float(h[i]), "T") for i in ph] + [(int(i), float(l[i]), "D") for i in pl])
    out, onceki = [], {"T": None, "D": None}
    for i, p, t in pts:
        o = onceki[t]
        if o is None:
            et = None
        elif t == "T":
            et = "YT" if p > o else "AT"
        else:
            et = "YD" if p > o else "AD"
        onceki[t] = p
        out.append({"i": i, "tarih": x.index[i], "p": p, "tur": t, "etiket": et})
    return out


ETIKET_AD = {"YT": "yükselen tepe", "AT": "alçalan tepe", "YD": "yükselen dip", "AD": "alçalan dip"}


def _durum(sonT, oncT, sonD, oncD):
    yT, yD = sonT > oncT, sonD > oncD
    if yT and yD:
        return "yükselen"
    if not yT and not yD:
        return "düşen"
    return "daralan" if (not yT and yD) else "genişleyen"


def yapi(d):
    """Piyasa yapısı. Dönüş: {durum, metin, renk, son_tepe, son_dip, tetik_yukari, tetik_asagi, kirilim, noktalar, puan}."""
    d = hazirla(d)
    sw = swingler(d)
    T = [s for s in sw if s["tur"] == "T"]
    D = [s for s in sw if s["tur"] == "D"]
    c, a = _son(d, "Close"), _son(d, "ATR") or 0
    if len(T) < 2 or len(D) < 2:
        return {"durum": "belirsiz", "metin": "Yapıyı okumak için yeterli tepe/dip yok.", "renk": NOTR, "puan": 0,
                "noktalar": sw, "son_tepe": None, "son_dip": None, "tetik_yukari": None, "tetik_asagi": None, "kirilim": None}
    durum = _durum(T[-1]["p"], T[-2]["p"], D[-1]["p"], D[-2]["p"])
    st, sd = T[-1], D[-1]
    x = d.tail(300)
    kap = x["Close"].to_numpy(float)
    kirilim = None
    for yon, s in ((1, st), (-1, sd)):
        sonra = kap[s["i"] + SWING_N:]
        gecti = (sonra > s["p"]) if yon > 0 else (sonra < s["p"])
        if len(sonra) and gecti.any():
            ilk = int(np.argmax(gecti))
            hala = bool(gecti[-1])
            if durum in ("daralan", "genişleyen"):
                tur = "KIRILIM"
            elif yon > 0:
                tur = "BOS" if durum == "yükselen" else "CHoCH"
            else:
                tur = "BOS" if durum == "düşen" else "CHoCH"
            k = {"yon": yon, "tur": tur, "seviye": s["p"], "gun_once": len(sonra) - 1 - ilk, "hala": hala}
            if kirilim is None or k["gun_once"] < kirilim["gun_once"]:
                kirilim = k
    metin = {
        "yükselen": f"Yükselen tepeler ve yükselen dipler: yükseliş yapısı sağlam. Son dip {_f(sd['p'])} altında günlük kapanış "
                    f"yapıyı bozar (yükselişi sorgulatır).",
        "düşen": f"Alçalan tepeler ve alçalan dipler: düşüş yapısı sürüyor. Son alçalan tepe {_f(st['p'])} üstünde günlük kapanış "
                 f"yapı değişimi olur; trend dönüşünün ilk işaretidir.",
        "daralan": f"Tepeler alçalıyor ({_f(T[-2]['p'])} → {_f(st['p'])}), dipler yükseliyor ({_f(D[-2]['p'])} → {_f(sd['p'])}): "
                   f"fiyat sıkışıyor. Hangi taraf kırılırsa hareket genelde o yöne olur.",
        "genişleyen": "Tepeler yükseliyor ama dipler alçalıyor: oynaklık artıyor, yön belirsiz. Bu yapıda yanlış sinyal çok olur.",
    }[durum]
    renk = {"yükselen": POZ, "düşen": NEG}.get(durum, NOTR)
    puan = {"yükselen": 2, "düşen": -2}.get(durum, 0)
    if kirilim and kirilim["gun_once"] <= 10:
        ad = {"CHoCH": "yapı değişimi (CHoCH): trend dönüşünün ilk işareti",
              "BOS": "yapı kırılımı (BOS): trend devam ediyor",
              "KIRILIM": "sıkışmadan " + ("yukarı" if kirilim["yon"] > 0 else "aşağı") + " çıkış"}[kirilim["tur"]]
        yon_ad = "yukarı" if kirilim["yon"] > 0 else "aşağı"
        ne = "son tepe" if kirilim["yon"] > 0 else "son dip"
        zaman = "bugün" if kirilim["gun_once"] == 0 else f"{kirilim['gun_once']} gün önce"
        metin += (f" {zaman.capitalize()} {ne} ({_f(kirilim['seviye'])}) {yon_ad} kırıldı: {ad}."
                  + ("" if kirilim["hala"] else " Ancak fiyat yeniden seviyenin öbür tarafına döndü (tutunamadı)."))
        if kirilim["hala"]:
            puan += kirilim["yon"] * (1 if kirilim["tur"] == "BOS" else 2)
            if kirilim["tur"] != "BOS":
                renk = POZ if kirilim["yon"] > 0 else NEG
    return {"durum": durum, "metin": metin, "renk": renk, "puan": puan, "son_tepe": st, "son_dip": sd,
            "tetik_yukari": st["p"], "tetik_asagi": sd["p"], "kirilim": kirilim, "noktalar": sw}


def yapi_serisi(d, n=SWING_N):
    """Her gün için (yalnızca o güne kadar TEYİTLİ tepe/diplerle): son ve önceki tepe/dip değerleri.
    Dönüş: DataFrame(SON_T, ONC_T, SON_D, ONC_D, DURUM) ; DURUM +1 yükselen, -1 düşen, 0 diğer."""
    h, l = d["High"].to_numpy(float), d["Low"].to_numpy(float)
    N = len(h)
    ph, pl = _pivotlar(h, l, n)
    gun = np.arange(N)
    out = {}
    for ad, idx, fiy in (("T", ph, h), ("D", pl, l)):
        teyit = idx + n
        pos = np.searchsorted(teyit, gun, side="right") - 1
        deger = fiy[idx] if len(idx) else np.array([])
        son = np.where(pos >= 0, deger[np.clip(pos, 0, None)] if len(idx) else np.nan, np.nan)
        onc = np.where(pos >= 1, deger[np.clip(pos - 1, 0, None)] if len(idx) else np.nan, np.nan)
        out[f"SON_{ad}"], out[f"ONC_{ad}"] = son, onc
    x = pd.DataFrame(out, index=d.index)
    yuk = (x.SON_T > x.ONC_T) & (x.SON_D > x.ONC_D)
    dus = (x.SON_T < x.ONC_T) & (x.SON_D < x.ONC_D)
    x["DURUM"] = np.where(yuk, 1, np.where(dus, -1, 0))
    return x


# ---------------------------------------------------------------- 2. yatay bant
def bant_serisi(d, uzunluklar=BANT_L):
    """Her t günü için, t'de BİTEN en uzun yatay bant (mum gövdelerine göre). Yalnızca t'ye kadarki veri.
    Dönüş: DataFrame(BANT_UST, BANT_ALT, BANT_GUN)."""
    o, c = d["Open"], d["Close"]
    gh, gl = np.maximum(o, c), np.minimum(o, c)
    a = d["ATR"] if "ATR" in d else hazirla(d)["ATR"]
    ust = pd.Series(np.nan, index=d.index)
    alt, gun = ust.copy(), ust.copy()
    for L in sorted(uzunluklar):
        mx, mn = gh.rolling(L).max(), gl.rolling(L).min()
        yuk = mx - mn
        kayma = (c - c.shift(L - 1)).abs()
        ok = (yuk <= BANT_ATR * a) & (yuk > 0) & (kayma <= BANT_EGIM * yuk)
        ust, alt, gun = ust.where(~ok, mx), alt.where(~ok, mn), gun.where(~ok, L)
    return pd.DataFrame({"BANT_UST": ust, "BANT_ALT": alt, "BANT_GUN": gun})


def bant(d, geriye=12):
    """Son günlerdeki baskın yatay bant ve fiyatın ona göre durumu. Yoksa None.
    Dönüş: {ust, alt, gun, bas, bit, durum ('içinde'|'yukarı kırıldı'|'aşağı kırıldı'|'başarısız ...'), gun_once,
            ust_test, alt_test, onceki, hacim_egilim, konum, hedef_yukari, hedef_asagi, metin, renk, puan}"""
    d = hazirla(d)
    x = d.tail(320)
    s = bant_serisi(x)
    N = len(x)
    en = None
    for k in range(1, geriye):
        t = N - 1 - k
        if t < 0:
            break
        g = s["BANT_GUN"].iloc[t]
        if np.isfinite(g) and g >= BANT_MIN and (en is None or g > en[1]):
            en = (t, int(g))
    if en is None:
        return None
    t, L = en
    ust, alt = float(s["BANT_UST"].iloc[t]), float(s["BANT_ALT"].iloc[t])
    yuk = ust - alt
    a = float(x["ATR"].iloc[-1])
    bas = t - L + 1
    kap = x["Close"].to_numpy(float)
    sonra = kap[t + 1:]
    durum, gun_once = "içinde", None
    disari = np.where((sonra > ust) | (sonra < alt))[0]
    c = kap[-1]
    if len(disari):
        ilk = int(disari[0])
        yon = 1 if sonra[ilk] > ust else -1
        gun_once = len(sonra) - 1 - ilk
        if alt <= c <= ust:
            durum = "başarısız yukarı kırılım" if yon > 0 else "başarısız aşağı kırılım"
        elif (c > ust) == (yon > 0):
            durum = "yukarı kırıldı" if yon > 0 else "aşağı kırıldı"
        else:
            durum = "aşağı kırıldı" if c < alt else "yukarı kırıldı"
            gun_once = 0
    gh = np.maximum(x["Open"], x["Close"]).to_numpy(float)[bas:t + 1]
    gl = np.minimum(x["Open"], x["Close"]).to_numpy(float)[bas:t + 1]
    ust_test = int(_temas_say(gh >= ust - 0.25 * a))
    alt_test = int(_temas_say(gl <= alt + 0.25 * a))
    # bant öncesi trend: son 40 günde 3 ATR'den ya da %15'ten büyük hareket (oynak hisselerde ATR tek başına yetmez)
    onceki_bas = max(0, bas - 40)
    onceki = (kap[bas] - kap[onceki_bas]) / a if bas > onceki_bas else 0.0
    if bas > onceki_bas and abs(kap[bas] / kap[onceki_bas] - 1) >= 0.15:
        onceki = math.copysign(max(abs(onceki), 3.0), onceki)
    v = x["Volume"].to_numpy(float)[bas:t + 1]
    hacim_egilim = None
    if v.sum() > 0 and len(v) >= 6:
        yari = len(v) // 2
        hacim_egilim = float(v[yari:].mean() / max(v[:yari].mean(), 1e-9))
    hacim_son = _son(x, "Volume")
    hacim_ort = _son(x, "HACIM_ORT", -2)
    hacim_kat = hacim_son / hacim_ort if hacim_son and hacim_ort else None
    toplam_gun = N - bas if durum == "içinde" else L
    b = {"ust": ust, "alt": alt, "gun": toplam_gun, "bas": x.index[bas], "bit": x.index[-1] if durum == "içinde" else x.index[t],
         "durum": durum, "gun_once": gun_once, "ust_test": ust_test, "alt_test": alt_test, "onceki_atr": float(onceki),
         "hacim_egilim": hacim_egilim, "hacim_kat": hacim_kat, "konum": (c - alt) / yuk if yuk > 0 else 0.5,
         "hedef_yukari": ust + yuk, "hedef_asagi": alt - yuk, "yukseklik": yuk}
    b.update(_bant_metni(b, c))
    return b


def _temas_say(maske):
    """Ardışık günler tek temas sayılır."""
    m = np.asarray(maske, bool)
    return int((m & ~np.concatenate([[False], m[:-1]])).sum())


def _bant_metni(b, c):
    ad = f"{_f(b['alt'])} – {_f(b['ust'])}"
    yuz = b["yukseklik"] / b["alt"] if b["alt"] else 0
    if b["onceki_atr"] <= -3:
        baglam = "Düşüşün ardından gelen bu yatay seyir bir taban (dip) arayışı olabilir: satıcılar yoruluyor, ama alıcılar henüz baskın değil."
    elif b["onceki_atr"] >= 3:
        baglam = "Yükselişin ardından gelen bu yatay seyir bir soluklanma (bayrak) olabilir; bu tür bantlar çoğu zaman önceki trend yönünde kırılır."
    else:
        baglam = "Öncesinde belirgin bir trend yok; fiyat bir denge bölgesinde."
    test = f"Üst sınır {b['ust_test']} kez, alt sınır {b['alt_test']} kez denendi."
    hac = ""
    if b["hacim_egilim"] is not None:
        hac = (" Bant içinde hacim azalıyor: sıkışma olgunlaşıyor." if b["hacim_egilim"] < 0.8 else
               " Bant içinde hacim artıyor: biri pozisyon topluyor ya da dağıtıyor olabilir." if b["hacim_egilim"] > 1.25 else "")
    if b["durum"] == "içinde":
        metin = (f"Fiyat {b['gun']} gündür {ad} yatay bandında (yükseklik %{_k(yuz * 100)}). {baglam} {test}{hac} "
                 f"Üst sınırın üstünde günlük kapanış yukarı kırılım olur, ölçülen hedef {_f(b['hedef_yukari'])}; "
                 f"alt sınırın altında kapanış aşağı kırılım olur, ölçülen hedef {_f(b['hedef_asagi'])}.")
        return {"metin": metin, "renk": NOTR, "puan": 0}
    zaman = "bugün" if not b["gun_once"] else f"{b['gun_once']} gün önce"
    hk = ""
    if b["hacim_kat"] and b["gun_once"] == 0:
        hk = f" Kırılım günü hacim ortalamanın {_k(b['hacim_kat'])} katı" + (
            ": hacim onayı var." if b["hacim_kat"] >= 1.5 else ": hacim onayı zayıf (en az 1,5 katı aranır).")
    if b["durum"] == "yukarı kırıldı":
        metin = (f"{b['gun']} günlük {ad} bandı {zaman} yukarı kırıldı.{hk} Bant yüksekliği kadar ölçülen hedef {_f(b['hedef_yukari'])}. "
                 f"Kırılan üst sınır ({_f(b['ust'])}) artık destek; geri çekilmede burada tutunması beklenir, altına dönerse kırılım başarısız sayılır.")
        return {"metin": metin, "renk": POZ, "puan": 2}
    if b["durum"] == "aşağı kırıldı":
        metin = (f"{b['gun']} günlük {ad} bandı {zaman} aşağı kırıldı.{hk} Ölçülen hedef {_f(b['hedef_asagi'])}. "
                 f"Kırılan alt sınır ({_f(b['alt'])}) artık direnç; yeniden üstüne çıkmadan alım için erken.")
        return {"metin": metin, "renk": NEG, "puan": -2}
    yon = "yukarı" if "yukarı" in b["durum"] else "aşağı"
    metin = (f"{ad} bandı {zaman} {yon} kırıldı ama fiyat yeniden bandın içine döndü: başarısız kırılım (tuzak). "
             + ("Yukarıdaki alıcılar tuzağa düştü; bandın altına doğru baskı gelebilir." if yon == "yukarı" else
                "Aşağıda satanlar tuzağa düşmüş olabilir (stop avı); ancak ölçümde başarısız aşağı kırılımlardan sonra "
                "yükseliş tutarlı çıkmadı, tek başına alım nedeni sayma."))
    return {"metin": metin, "renk": NEG if yon == "yukarı" else NOTR, "puan": -1 if yon == "yukarı" else 0}


# ---------------------------------------------------------------- 3. sıkışma
def sikisma_serisi(d, bakis=125):
    """BANT_YUZDELIK: Bollinger genişliğinin son ~6 aydaki yüzdelik sırası (0 = en dar). TTM: Bollinger, Keltner içinde.
    NR7: son 7 günün en dar günü. IC: iç mum."""
    w = (d["BBu"] - d["BBl"]) / d["SMA20"]
    kc_u = ema(d["Close"], 20) + 1.5 * d["ATR"]
    kc_a = ema(d["Close"], 20) - 1.5 * d["ATR"]
    r = d["High"] - d["Low"]
    return pd.DataFrame({"BANT_YUZDELIK": w.rolling(bakis, min_periods=60).rank(pct=True),
                         "TTM": (d["BBu"] < kc_u) & (d["BBl"] > kc_a),
                         "NR7": r <= r.rolling(7).min(),
                         "IC": (d["High"] <= d["High"].shift()) & (d["Low"] >= d["Low"].shift())}, index=d.index)


def sikisma(d):
    d = hazirla(d)
    s = sikisma_serisi(d.tail(400)).iloc[-1]
    yz = float(s["BANT_YUZDELIK"]) if pd.notna(s["BANT_YUZDELIK"]) else None
    isaret = []
    if yz is not None and yz <= SIKISMA_YUZDELIK:
        isaret.append(f"Bollinger bant genişliği son 6 ayın en dar %15'lik diliminde (sıra: %{max(yz * 100, 1):.0f}; 0 = en dar)")
    if bool(s["TTM"]):
        isaret.append("Bollinger bantları Keltner kanalının içine girdi (TTM sıkışması)")
    if bool(s["NR7"]):
        isaret.append("bugün son 7 günün en dar günü (NR7)")
    if bool(s["IC"]):
        isaret.append("bugün iç mum (önceki günün aralığında kaldı)")
    if not isaret:
        g = f"Bollinger bant genişliğinin son 6 aydaki sırası %{yz * 100:.0f} (0 = en dar, 100 = en geniş): sıkışma yok." if yz is not None else "Sıkışma yok."
        return {"var": False, "metin": g, "renk": NOTR, "puan": 0, "yuzdelik": yz}
    return {"var": True, "yuzdelik": yz, "renk": NOTR, "puan": 0,
            "metin": "Sıkışma: " + "; ".join(isaret) + ". Oynaklık düştü; genelde ardından sert bir hareket gelir. "
                     "Yönü önceden söylemez: hangi taraf hacimle kırılırsa hareket o yöne olur."}


# ---------------------------------------------------------------- 4. momentum ve uyumsuzluk
def uyumsuzluk(d, sw=None, en_az=5, en_cok=80, fark=2.0):
    """Son iki dip (ya da tepe) arasında fiyat–RSI ve fiyat–MACD uyumsuzluğu. Dönüş: [{yon, tur, metin, gun_once}]."""
    d = hazirla(d)
    x = d.tail(300)
    sw = sw if sw is not None else swingler(d)
    r, m = x["RSI"].to_numpy(float), x["MACD"].to_numpy(float)
    out = []
    for tur, yon in (("D", 1), ("T", -1)):
        s = [p for p in sw if p["tur"] == tur]
        if len(s) < 2:
            continue
        a_, b_ = s[-2], s[-1]
        if not (en_az <= b_["i"] - a_["i"] <= en_cok):
            continue
        fiyat_ters = b_["p"] < a_["p"] if yon > 0 else b_["p"] > a_["p"]
        if not fiyat_ters:
            continue
        rsi_uy = (r[b_["i"]] > r[a_["i"]] + fark) if yon > 0 else (r[b_["i"]] < r[a_["i"]] - fark)
        macd_uy = (m[b_["i"]] > m[a_["i"]]) if yon > 0 else (m[b_["i"]] < m[a_["i"]])
        if not (rsi_uy or macd_uy):
            continue
        hangi = " ve ".join(([f"RSI ({r[a_['i']]:.0f} → {r[b_['i']]:.0f})"] if rsi_uy else []) + (["MACD"] if macd_uy else []))
        gun_once = len(x) - 1 - b_["i"]
        if yon > 0:
            metin = (f"Pozitif uyumsuzluk: fiyat daha düşük dip yaptı ({_f(a_['p'])} → {_f(b_['p'])}) ama {hangi} daha yüksek dip yaptı. "
                     f"Satış baskısı zayıflıyor; dönüş için fiyatın da onay vermesi (son tepenin kırılması) gerekir.")
        else:
            metin = (f"Negatif uyumsuzluk: fiyat daha yüksek tepe yaptı ({_f(a_['p'])} → {_f(b_['p'])}) ama {hangi} daha düşük tepe yaptı. "
                     f"Yükselişin gücü azalıyor; kâr satışı gelebilir.")
        out.append({"yon": yon, "rsi": bool(rsi_uy), "macd": bool(macd_uy), "metin": metin, "gun_once": gun_once})
    return out


def momentum(d, sw=None):
    d = hazirla(d)
    x = d.tail(300)
    rs = x["RSI"]
    rs_ort = rs.rolling(14).mean()
    r, ro = _son(x, "RSI"), _son(pd.DataFrame({"v": rs_ort}), "v")
    h = x["MACDh"].to_numpy(float)
    mc = _son(x, "MACD")
    parca, puan = [], 0
    if r is not None:
        bolge = ("aşırı alım (70 üstü)" if r >= 70 else "aşırı satım (30 altı)" if r <= 30 else
                 "alıcılar biraz önde (50–70)" if r >= 50 else "satıcılar biraz önde (30–50)")
        s = f"RSI {r:.0f}: {bolge}"
        if ro is not None:
            s += f"; kendi 14 günlük ortalaması {ro:.0f}, RSI {'üstünde' if r > ro else 'altında'}"
            kes = (rs > rs_ort).astype(int).diff().tail(3)
            if (kes > 0).any():
                s += " (ortalamasını yeni yukarı kesti: kısa vadeli güç toparlanıyor)"
            elif (kes < 0).any():
                s += " (ortalamasını yeni aşağı kesti: kısa vadeli güç zayıflıyor)"
        parca.append(s + ".")
        puan += 1 if r >= 50 else -1
    if len(h) > 5 and np.isfinite(h[-1]):
        artan = 0
        for k in range(len(h) - 1, 0, -1):
            if np.isfinite(h[k - 1]) and h[k] > h[k - 1]:
                artan += 1
            else:
                break
        azalan = 0
        for k in range(len(h) - 1, 0, -1):
            if np.isfinite(h[k - 1]) and h[k] < h[k - 1]:
                azalan += 1
            else:
                break
        isaret = "pozitif" if h[-1] > 0 else "negatif"
        s = f"MACD histogramı {isaret}"
        if artan >= 3:
            s += f" ve {artan} gündür büyüyor: ivme yukarı dönüyor"
            puan += 1
        elif azalan >= 3:
            s += f" ve {azalan} gündür küçülüyor: ivme aşağı dönüyor"
            puan -= 1
        sifir = np.sign(h[-6:])
        if len(sifir) == 6 and (np.diff(sifir) > 0).any():
            s += "; son günlerde sıfırın üstüne geçti (MACD sinyal çizgisini yukarı kesti)"
        elif len(sifir) == 6 and (np.diff(sifir) < 0).any():
            s += "; son günlerde sıfırın altına geçti (MACD sinyal çizgisini aşağı kesti)"
        if mc is not None:
            s += "." + (" MACD çizgisi sıfırın altında: ana ivme hâlâ aşağı, toparlanma erken aşamada." if mc < 0 and h[-1] > 0 else
                        " MACD çizgisi sıfırın üstünde: ana ivme yukarı." if mc > 0 else "")
        parca.append(s)
    uy = [u for u in uyumsuzluk(d, sw) if u["gun_once"] <= 20]
    for u in uy:
        parca.append(u["metin"])
        puan += u["yon"]
    renk = POZ if puan >= 2 else NEG if puan <= -2 else NOTR
    return {"metin": " ".join(parca), "renk": renk, "puan": puan, "uyumsuzluk": uy, "rsi": r, "rsi_ort": ro}


# ---------------------------------------------------------------- 5. hareketli ortalamalar
ORT = (("SMA20", "20g"), ("SMA50", "50g"), ("SMA100", "100g"), ("SMA200", "200g"))


def ortalamalar(d):
    d = hazirla(d)
    c, a = _son(d, "Close"), _son(d, "ATR") or 0
    v = {k: _son(d, k) for k, _ in ORT}
    var = [(k, ad, v[k]) for k, ad in ORT if v[k]]
    if not var:
        return {"metin": "Ortalamalar için veri yetersiz.", "renk": NOTR, "puan": 0}
    ust = [x for x in var if x[2] > c]
    alt = [x for x in var if x[2] <= c]
    egim = {k: (_son(d, k) - _son(d, k, -6)) if _son(d, k, -6) else 0 for k, _, _ in var}
    deger = " · ".join(f"{ad} {_f(p)}" for _, ad, p in var)
    puan = 0
    if not alt:
        s = f"Fiyat bütün ortalamaların altında ({deger})."
        puan -= 2
    elif not ust:
        s = f"Fiyat bütün ortalamaların üstünde ({deger})."
        puan += 2
    else:
        s = (f"Fiyat {', '.join(ad for _, ad, _ in alt)} ortalamasının üstünde, {', '.join(ad for _, ad, _ in ust)} "
             f"ortalamasının altında ({deger}).")
        puan += 1 if v.get("SMA200") and c > v["SMA200"] else -1 if v.get("SMA200") else 0
    sira = [p for _, _, p in var]
    if len(sira) == 4 and all(sira[i] > sira[i + 1] for i in range(3)):
        s += " Dizilim yukarı (20 > 50 > 100 > 200): klasik yükseliş düzeni."
        puan += 1
    elif len(sira) == 4 and all(sira[i] < sira[i + 1] for i in range(3)):
        s += " Dizilim aşağı (20 < 50 < 100 < 200): klasik düşüş düzeni."
        puan -= 1
    asagi = [ad for k, ad, _ in var if egim[k] < 0]
    if len(asagi) == len(var):
        s += " Hepsinin eğimi aşağı."
    elif not asagi:
        s += " Hepsinin eğimi yukarı."
    if ust:
        k, ad, p = min(ust, key=lambda x: x[2])
        s += f" İlk dinamik direnç {ad} ortalama {_f(p)} ({_y(p / c - 1)}" + (f", {_k(abs(p - c) / a)} ATR" if a else "") + ")."
    if alt:
        k, ad, p = max(alt, key=lambda x: x[2])
        s += f" İlk dinamik destek {ad} ortalama {_f(p)} ({_y(p / c - 1)})."
    s50, s200 = d["SMA50"].tail(21), d["SMA200"].tail(21)
    if s50.notna().all() and s200.notna().all():
        fark = np.sign(s50 - s200)
        if (fark.diff().tail(20) > 0).any():
            s += " Son 20 günde 50 günlük ortalama 200 günlüğü yukarı kesti (altın kesişim)."
        elif (fark.diff().tail(20) < 0).any():
            s += " Son 20 günde 50 günlük ortalama 200 günlüğü aşağı kesti (ölüm kesişimi)."
    renk = POZ if puan >= 2 else NEG if puan <= -2 else NOTR
    return {"metin": s, "renk": renk, "puan": puan, "deger": v}


# ---------------------------------------------------------------- 6. hacim
def hacim_profili(d, bakis=120, kutu=30, alan=0.70):
    """POC (en çok işlem gören fiyat), değer alanı (hacmin %70'i) alt ve üst sınırı."""
    x = d.tail(bakis)
    v = x["Volume"].to_numpy(float)
    if v.sum() <= 0:
        return None
    tp = ((x["High"] + x["Low"] + x["Close"]) / 3).to_numpy(float)
    lo, hi = float(x["Low"].min()), float(x["High"].max())
    if hi <= lo:
        return None
    w, kenar = np.histogram(tp, bins=kutu, range=(lo, hi), weights=v)
    orta = (kenar[:-1] + kenar[1:]) / 2
    k = int(np.argmax(w))
    sol, sag, top = k, k, w[k]
    while top < alan * w.sum() and (sol > 0 or sag < kutu - 1):
        ss = w[sol - 1] if sol > 0 else -1
        sg = w[sag + 1] if sag < kutu - 1 else -1
        if sg >= ss:
            sag += 1
            top += w[sag]
        else:
            sol -= 1
            top += w[sol]
    return {"poc": float(orta[k]), "val": float(kenar[sol]), "vah": float(kenar[sag + 1])}


def capali_vwap(d, i0):
    """i0. günden (dahil) bugüne hacim ağırlıklı ortalama fiyat."""
    x = d.iloc[i0:]
    v = x["Volume"].to_numpy(float)
    if v.sum() <= 0:
        return None
    tp = ((x["High"] + x["Low"] + x["Close"]) / 3).to_numpy(float)
    return float((tp * v).sum() / v.sum())


def hacim(d):
    d = hazirla(d)
    x = d.tail(250)
    if x["Volume"].tail(60).sum() <= 0:
        return {"metin": "Hacim verisi yok.", "renk": NOTR, "puan": 0, "profil": None, "vwap": {}}
    c = _son(x, "Close")
    parca, puan = [], 0
    pr = hacim_profili(x)
    if pr:
        if c > pr["vah"]:
            yer = "değer alanının üstünde"
            puan += 1
            ek = okuma_notu("p1_deger_ustu")
        elif c < pr["val"]:
            yer = "değer alanının altında"
            puan -= 1
            ek = okuma_notu("p2_deger_alti")
        else:
            yer, ek = "değer alanının içinde", ""
        parca.append(f"Son 6 ayın en çok işlem gören fiyatı (POC) {_f(pr['poc'])}; hacmin %70'i {_f(pr['val'])}–{_f(pr['vah'])} "
                     f"arasında (değer alanı). Fiyat {yer}." + ek)
    son120 = x.tail(120)
    vw = {}
    i_dip = int(np.argmin(son120["Low"].to_numpy(float)))
    i_tepe = int(np.argmax(son120["High"].to_numpy(float)))
    bas = len(x) - len(son120)
    for ad, i in (("dip", i_dip), ("tepe", i_tepe)):
        if i <= len(son120) - 5:
            vw[ad] = (capali_vwap(x, bas + i), son120.index[i])
    if "tepe" in vw and vw["tepe"][0]:
        p, t = vw["tepe"]
        parca.append(f"Son zirveden ({t:%d.%m}) bu yana alanların ortalama maliyeti {_f(p)}: fiyat bunun "
                     + ("üstünde (zirveden alanlar bile kârda)." if c > p else "altında (zirveden alanlar zararda)."))
    if "dip" in vw and vw["dip"][0]:
        p, t = vw["dip"]
        parca.append(f"Son dipten ({t:%d.%m}) bu yana alanların ortalama maliyeti {_f(p)}: fiyat bunun "
                     + ("üstünde (dipten alanlar kârda)." if c > p else "altında (dipten alanlar bile zararda)."))
    if vw:
        n_ = vwap_notu()
        if n_:
            parca.append(n_)
    son20 = x.tail(20)
    deg = son20["Close"].diff()
    yv, dv = son20["Volume"][deg > 0].sum(), son20["Volume"][deg < 0].sum()
    if yv + dv > 0:
        oran = yv / max(dv, 1e-9)
        if oran >= 1.3:
            parca.append(f"Son 20 günde yükselen günlerin hacmi düşen günlerin {_k(oran)} katı (birikim diye okunur)."
                         + okuma_notu("b1_birikim"))
            puan += 1
        elif oran <= 0.77:
            parca.append(f"Son 20 günde düşen günlerin hacmi yükselen günlerin {_k(1 / oran)} katı (dağıtım diye okunur)."
                         + okuma_notu("b2_dagitim"))
            puan -= 1
    obv = x["OBV"].tail(21)
    if len(obv) == 21 and son20["Close"].iloc[0] > 0:
        fd = x["Close"].iloc[-1] / x["Close"].iloc[-21] - 1
        od = obv.iloc[-1] - obv.iloc[0]
        if fd < -0.01 and od > 0:
            parca.append("Fiyat son 20 günde düşerken OBV (hacim dengesi) yükseldi (pozitif hacim uyumsuzluğu)."
                         + okuma_notu("o1_obv_poz"))
            puan += 1
        elif fd > 0.01 and od < 0:
            parca.append("Fiyat son 20 günde yükselirken OBV düştü: yükselişe hacim eşlik etmiyor."
                         + okuma_notu("o2_obv_neg"))
            puan -= 1
    renk = POZ if puan >= 2 else NEG if puan <= -2 else NOTR
    return {"metin": " ".join(parca), "renk": renk, "puan": puan, "profil": pr, "vwap": {k: v[0] for k, v in vw.items()}}


# ---------------------------------------------------------------- 7. mumlar
def mumlar(d):
    d = hazirla(d)
    x = d.tail(5)
    if len(x) < 3:
        return []
    o, h, l, c = (x[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    a = _son(d, "ATR") or (h[-1] - l[-1])
    out = []
    g, r = abs(c[-1] - o[-1]), h[-1] - l[-1]
    ust_f, alt_f = h[-1] - max(o[-1], c[-1]), min(o[-1], c[-1]) - l[-1]
    if r > 0 and r >= 0.6 * a:
        if alt_f >= 2 * max(g, 1e-9) and ust_f <= max(g, 0.1 * r):
            out.append(("Çekiç", 1, "uzun alt fitil: gün içinde satılan fiyat geri alındı, alıcılar savundu. Destekte görülürse anlamlıdır, "
                                    "ertesi gün yükselişle onay ister."))
        if ust_f >= 2 * max(g, 1e-9) and alt_f <= max(g, 0.1 * r):
            out.append(("Kayan yıldız", -1, "uzun üst fitil: gün içinde yükselen fiyat satışla geri itildi. Dirençte görülürse anlamlıdır."))
        if g <= 0.1 * r:
            out.append(("Doji", 0, "açılış ve kapanış neredeyse aynı: alıcı ve satıcı dengede, kararsızlık."))
    if c[-2] < o[-2] and c[-1] > o[-1] and c[-1] >= o[-2] and o[-1] <= c[-2] and g > abs(c[-2] - o[-2]):
        out.append(("Yutan boğa", 1, "bugünkü yükseliş mumu dünkü düşüş mumunu tamamen yuttu: alıcılar kontrolü aldı."))
    if c[-2] > o[-2] and c[-1] < o[-1] and c[-1] <= o[-2] and o[-1] >= c[-2] and g > abs(c[-2] - o[-2]):
        out.append(("Yutan ayı", -1, "bugünkü düşüş mumu dünkü yükseliş mumunu tamamen yuttu: satıcılar kontrolü aldı."))
    if h[-1] <= h[-2] and l[-1] >= l[-2]:
        out.append(("İç mum", 0, "bugün dünün aralığında kaldı: sıkışma; dünün yükseği/düşüğü kırılım seviyesi."))
    g3, g2 = abs(c[-3] - o[-3]), abs(c[-2] - o[-2])
    if c[-3] < o[-3] and g3 >= 0.6 * a and g2 <= 0.35 * g3 and c[-1] > o[-1] and c[-1] > (o[-3] + c[-3]) / 2:
        out.append(("Sabah yıldızı", 1, "büyük düşüş, küçük kararsız mum, ardından güçlü yükseliş: dipten dönüş formasyonu."))
    if c[-3] > o[-3] and g3 >= 0.6 * a and g2 <= 0.35 * g3 and c[-1] < o[-1] and c[-1] < (o[-3] + c[-3]) / 2:
        out.append(("Akşam yıldızı", -1, "büyük yükseliş, küçük kararsız mum, ardından güçlü düşüş: tepeden dönüş formasyonu."))
    if g >= 1.2 * a:
        out.append(("Güçlü mum", 1 if c[-1] > o[-1] else -1,
                    f"bugünkü gövde ortalama günlük aralığın {_k(g / a)} katı: {'alıcılar' if c[-1] > o[-1] else 'satıcılar'} çok istekli."))
    return out


# ---------------------------------------------------------------- 8. grafik formasyonları ve Fibonacci
def formasyonlar(d, sw=None):
    d = hazirla(d)
    x = d.tail(300)
    sw = sw if sw is not None else swingler(d)
    a = _son(d, "ATR") or 0
    c = _son(d, "Close")
    h = x["High"].to_numpy(float)
    l_ = x["Low"].to_numpy(float)
    N = len(x)
    out = []
    D = [s for s in sw if s["tur"] == "D"]
    T = [s for s in sw if s["tur"] == "T"]
    # ikili dip / tepe
    if len(D) >= 2 and a:
        d1, d2 = D[-2], D[-1]
        if (abs(d1["p"] - d2["p"]) <= 0.6 * a and d2["i"] - d1["i"] >= 8 and N - 1 - d2["i"] <= 40
                and c > min(d1["p"], d2["p"])):          # dipler kırıldıysa formasyon bozulmuştur
            boyun = float(h[d1["i"]:d2["i"] + 1].max())
            hedef = boyun + (boyun - min(d1["p"], d2["p"]))
            durum = "onaylandı (boyun çizgisi yukarı kırıldı)" if c > boyun else f"onay için {_f(boyun)} (boyun çizgisi) üstünde kapanış gerekir"
            out.append({"ad": "İkili dip", "yon": 1, "seviye": boyun, "hedef": hedef, "onay": c > boyun,
                        "metin": f"İkili dip: {_f(d1['p'])} ve {_f(d2['p'])} civarında iki dip. Formasyon {durum}; hedef {_f(hedef)}."})
    if len(T) >= 2 and a:
        t1, t2 = T[-2], T[-1]
        if (abs(t1["p"] - t2["p"]) <= 0.6 * a and t2["i"] - t1["i"] >= 8 and N - 1 - t2["i"] <= 40
                and c < max(t1["p"], t2["p"])):
            boyun = float(l_[t1["i"]:t2["i"] + 1].min())
            hedef = boyun - (max(t1["p"], t2["p"]) - boyun)
            durum = "onaylandı (boyun çizgisi aşağı kırıldı)" if c < boyun else f"onay için {_f(boyun)} altında kapanış gerekir"
            out.append({"ad": "İkili tepe", "yon": -1, "seviye": boyun, "hedef": hedef, "onay": c < boyun,
                        "metin": f"İkili tepe: {_f(t1['p'])} ve {_f(t2['p'])} civarında iki tepe. Formasyon {durum}; hedef {_f(hedef)}."})
    # TOBO / OBO
    if len(D) >= 3 and a:
        s1, bas_, s2 = D[-3], D[-2], D[-1]
        if (bas_["p"] < min(s1["p"], s2["p"]) - 0.5 * a and abs(s1["p"] - s2["p"]) <= 1.0 * a and N - 1 - s2["i"] <= 40
                and c > s2["p"]):                        # sağ omuz kırıldıysa geçersiz
            boyun = float(h[s1["i"]:s2["i"] + 1].max())
            hedef = boyun + (boyun - bas_["p"])
            out.append({"ad": "Ters omuz-baş-omuz (TOBO)", "yon": 1, "seviye": boyun, "hedef": hedef, "onay": c > boyun,
                        "metin": f"TOBO: sol omuz {_f(s1['p'])}, baş {_f(bas_['p'])}, sağ omuz {_f(s2['p'])}. "
                                 + ("Boyun çizgisi kırıldı (onaylı)" if c > boyun else f"Boyun çizgisi {_f(boyun)}; üstünde kapanış onaydır")
                                 + f", hedef {_f(hedef)}."})
    if len(T) >= 3 and a:
        s1, bas_, s2 = T[-3], T[-2], T[-1]
        if (bas_["p"] > max(s1["p"], s2["p"]) + 0.5 * a and abs(s1["p"] - s2["p"]) <= 1.0 * a and N - 1 - s2["i"] <= 40
                and c < s2["p"]):
            boyun = float(l_[s1["i"]:s2["i"] + 1].min())
            hedef = boyun - (bas_["p"] - boyun)
            out.append({"ad": "Omuz-baş-omuz (OBO)", "yon": -1, "seviye": boyun, "hedef": hedef, "onay": c < boyun,
                        "metin": f"OBO: sol omuz {_f(s1['p'])}, baş {_f(bas_['p'])}, sağ omuz {_f(s2['p'])}. "
                                 + ("Boyun çizgisi kırıldı (onaylı)" if c < boyun else f"Boyun çizgisi {_f(boyun)}; altında kapanış onaydır")
                                 + f", hedef {_f(hedef)}."})
    # üçgenler (son 60 gün içindeki son iki tepe ve son iki dip)
    T60 = [s for s in T if s["i"] >= N - 60]
    D60 = [s for s in D if s["i"] >= N - 60]
    if len(T60) >= 2 and len(D60) >= 2 and a:
        (ta, tb), (da, db) = T60[-2:], D60[-2:]
        et = (tb["p"] - ta["p"]) / max(tb["i"] - ta["i"], 1)
        ed = (db["p"] - da["p"]) / max(db["i"] - da["i"], 1)
        bugun_u = tb["p"] + et * (N - 1 - tb["i"])
        bugun_a = db["p"] + ed * (N - 1 - db["i"])
        duz = lambda e, s1, s2: abs(e * (s2["i"] - s1["i"])) <= 0.5 * a
        ad = None
        if duz(et, ta, tb) and ed > 0 and not duz(ed, da, db):
            ad, yon = "Yükselen üçgen", 1
        elif duz(ed, da, db) and et < 0 and not duz(et, ta, tb):
            ad, yon = "Alçalan üçgen", -1
        elif et < 0 and ed > 0 and not duz(et, ta, tb) and not duz(ed, da, db):
            ad, yon = "Simetrik üçgen", 0
        if ad and bugun_a < bugun_u and bugun_a - 0.3 * a <= c <= bugun_u + 0.3 * a:
            ne = {1: "yatay direnç ve yükselen dipler: alıcılar her seferinde daha erken giriyor, genelde yukarı kırılır",
                  -1: "yatay destek ve alçalan tepeler: satıcılar her seferinde daha erken satıyor, genelde aşağı kırılır",
                  0: "alçalan tepeler ve yükselen dipler: sıkışma, yön kırılımla belli olur"}[yon]
            out.append({"ad": ad, "yon": yon, "seviye": bugun_u, "hedef": None, "onay": False,
                        "metin": f"{ad}: {ne}. Bugün üst çizgi yaklaşık {_f(bugun_u)}, alt çizgi {_f(bugun_a)}."})
    return out


FORMASYON_DOSYA = Path(__file__).with_name("olcum") / "sonuclar" / "formasyon_istatistik.json"   # olcum/formasyon_testi.py
FORMASYON_ANAHTAR = {"İkili dip": "ikili_dip", "İkili tepe": "ikili_tepe", "Ters omuz-baş-omuz (TOBO)": "tobo",
                     "Omuz-baş-omuz (OBO)": "obo", "Yükselen üçgen": "yukselen_ucgen", "Alçalan üçgen": "alcalan_ucgen",
                     "Simetrik üçgen": "simetrik_ucgen"}


def formasyon_istatistik_oku(dosya=FORMASYON_DOSYA):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return {}


def formasyon_kaydi(f, fist):
    """Panelde görünen formasyonun ölçüm kaydı: onaylıysa _onay, değilse _olusum olayı."""
    k = FORMASYON_ANAHTAR.get(f.get("ad"))
    if not k or not fist:
        return None
    return fist.get(f"{k}_onay" if f.get("onay") else f"{k}_olusum") or fist.get(f"{k}_olusum")


def formasyon_cumlesi(f, s):
    bas = "Formasyon tespiti otomatiktir; çizimi grafikte kendin de kontrol et. "
    if not s:
        return bas + "Bu formasyonun bu evrende geçmiş isabeti henüz ölçülmedi."
    d = s.get("dogrulama_10") or {}
    tur = "onaylandıktan" if s.get("tur") == "onay" else "ilk görüldükten"
    c = (f"Geçmişte (41 hisse, 2024 – 10.12.2025): bu formasyon {tur} sonraki 10 günde ortalama {_y(d.get('ort'))} "
         f"(her günün ortalaması {_y(d.get('taban'))}), endekse göre {_y(d.get('fazla'))}; n={d.get('n', 0)}.")
    if s.get("tur") == "onay" and s.get("dogrulama_hedef") is not None:
        c += (f" 40 gün içinde hedefe değme oranı %{s['dogrulama_hedef'] * 100:.0f}, 10 gün içinde boyun çizgisinin gerisine "
              f"dönme oranı %{(s.get('dogrulama_bozulma') or 0) * 100:.0f}.")
    c += (" Kanıt şartını sağladı." if s.get("kanitli") else
          " Beklenen yönde güvenilir bir fark çıkmadı (olcum/RAPOR_9_FORMASYON.md): tek başına al/sat nedeni sayma.")
    return bas + c


def fibonacci(d, bakis=120):
    """Son büyük hareketin (son 6 ayın zirvesi ile dibi arası) düzeltme seviyeleri."""
    x = d.tail(bakis)
    hi, lo = float(x["High"].max()), float(x["Low"].min())
    ih, il = int(np.argmax(x["High"].to_numpy())), int(np.argmin(x["Low"].to_numpy()))
    if hi <= lo:
        return None
    yukselis = il < ih          # önce dip sonra zirve: yükseliş bacağı, seviyeler aşağıda
    sev = {}
    for r_ in (0.236, 0.382, 0.5, 0.618, 0.786):
        sev[r_] = hi - r_ * (hi - lo) if yukselis else lo + r_ * (hi - lo)
    c = float(x["Close"].iloc[-1])
    duzeltme = (hi - c) / (hi - lo) if yukselis else (c - lo) / (hi - lo)
    bacak = f"{_f(lo)} → {_f(hi)} yükselişi" if yukselis else f"{_f(hi)} → {_f(lo)} düşüşü"
    yakin = min(sev.items(), key=lambda kv: abs(kv[1] - c))
    metin = (f"Fibonacci: son 6 ayın {bacak} baz alınırsa geri alınan kısım %{duzeltme * 100:.0f}"
             + (" (düzeltme)" if yukselis else " (tepki)") + f". En yakın Fibonacci seviyesi %{_k(yakin[0] * 100)}: {_f(yakin[1])}. "
             + ("%38,2–%61,8 arası 'sağlıklı düzeltme' bölgesi sayılır; %78,6 altı yükselişin büyük kısmının silindiği anlamına gelir."
                if yukselis else "Düşüşün %38,2–%61,8'i geri alınırsa tepki güçlü sayılır; %23,6 altında kalması zayıf tepkidir."))
    return {"yukselis": yukselis, "seviyeler": sev, "duzeltme": duzeltme, "metin": metin, "hi": hi, "lo": lo}


# ---------------------------------------------------------------- 9. haftalık
def haftalik(d):
    x = d[["Open", "High", "Low", "Close", "Volume"]].copy()
    idx = pd.DatetimeIndex(x.index)
    x.index = idx.tz_localize(None) if idx.tz is not None else idx
    w = x.resample("W-FRI").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
    if len(w) < 35:
        return {"metin": "Haftalık görünüm için yeterli veri yok.", "renk": NOTR, "puan": 0}
    c = w["Close"]
    s10, s30 = c.rolling(10).mean(), c.rolling(30).mean()
    r = rsi(c)
    cs, s10_, s30_, r_ = float(c.iloc[-1]), float(s10.iloc[-1]), float(s30.iloc[-1]), float(r.iloc[-1])
    if cs > s10_ > s30_:
        yon, puan, renk = "yukarı (fiyat > 10 hf. ort. > 30 hf. ort.)", 1, POZ
    elif cs < s10_ < s30_:
        yon, puan, renk = "aşağı (fiyat < 10 hf. ort. < 30 hf. ort.)", -1, NEG
    else:
        yon, puan, renk = "karışık", 0, NOTR
    wd = w.rename(columns=str)
    sw = swingler(wd, n=2, bakis=120)
    T = [s for s in sw if s["tur"] == "T"]
    D = [s for s in sw if s["tur"] == "D"]
    yap = ""
    if len(T) >= 2 and len(D) >= 2:
        du = _durum(T[-1]["p"], T[-2]["p"], D[-1]["p"], D[-2]["p"])
        yap = {"yükselen": " Haftalıkta tepeler ve dipler yükseliyor.", "düşen": " Haftalıkta tepeler ve dipler alçalıyor.",
               "daralan": " Haftalıkta fiyat sıkışıyor.", "genişleyen": " Haftalıkta dalgalar genişliyor."}[du]
    son = w.iloc[-1]
    mum = "yükselişle" if son["Close"] >= son["Open"] else "düşüşle"
    metin = (f"Haftalık grafikte yön {yon}; haftalık RSI {r_:.0f}.{yap} Bu hafta {mum} gidiyor "
             f"(haftalık aralık {_f(float(son['Low']))} – {_f(float(son['High']))}). Günlük sinyaller haftalık yönle aynıysa daha güvenilirdir.")
    return {"metin": metin, "renk": renk, "puan": puan, "yon": puan}


# ---------------------------------------------------------------- 10. seviyeler ve senaryo
def _seviye_adaylari(d, y, b, hc, fib):
    ek = []
    if b:
        ek += [{"p": b["ust"], "ad": "bant üstü", "guc": 3, "tur": "bant"}, {"p": b["alt"], "ad": "bant altı", "guc": 3, "tur": "bant"}]
        ek += [{"p": b["hedef_yukari"], "ad": "bant ölçülen hedefi", "guc": 1, "tur": "hedef"},
               {"p": b["hedef_asagi"], "ad": "bant ölçülen hedefi", "guc": 1, "tur": "hedef"}]
    if y.get("son_tepe"):
        ek.append({"p": y["son_tepe"]["p"], "ad": "son tepe", "guc": 2.5, "tur": "yapi"})
    if y.get("son_dip"):
        ek.append({"p": y["son_dip"]["p"], "ad": "son dip", "guc": 2.5, "tur": "yapi"})
    if hc.get("profil"):
        pr = hc["profil"]
        ek += [{"p": pr["poc"], "ad": "en çok işlem gören fiyat (POC)", "guc": 2, "tur": "hacim"},
               {"p": pr["vah"], "ad": "değer alanı üstü", "guc": 1, "tur": "hacim"},
               {"p": pr["val"], "ad": "değer alanı altı", "guc": 1, "tur": "hacim"}]
    for ad, p in (hc.get("vwap") or {}).items():
        if p:
            ek.append({"p": p, "ad": f"son {'dipten' if ad == 'dip' else 'tepeden'} beri ortalama maliyet", "guc": 1.5, "tur": "vwap"})
    if fib:
        for r_, p in fib["seviyeler"].items():
            if r_ in (0.382, 0.5, 0.618):
                ek.append({"p": p, "ad": f"Fibonacci %{r_ * 100:.1f}".replace(".", ","), "guc": 1, "tur": "fib"})
    return ek


def _hedef_zinciri(liste, n=2):
    return " ve ".join(f"{_f(s['p'])} ({_ad(s)})" for s in liste[:n])


def _ad(s):
    adlar = list(dict.fromkeys(s["adlar"]))
    return adlar[0] if len(adlar) == 1 else " + ".join(adlar[:2])


def gorunum_etiketi(puan):
    if puan >= 5:
        return "Olumlu", POZ
    if puan >= 2:
        return "Olumluya yakın", POZ
    if puan <= -5:
        return "Olumsuz", NEG
    if puan <= -2:
        return "Olumsuza yakın", NEG
    return "Nötr", NOTR


def senaryo(d, parcalar, hr):
    """Trading Central biçimi: tercih, pivot, alternatif, hedefler ve onay listesi."""
    c, a = hr["fiyat"], hr["atr"]
    y, b = parcalar["yapi"], parcalar["bant"]
    puan = parcalar["puan"]
    icinde = b is not None and b["durum"] == "içinde"
    ust = [s for s in hr["ust"]]
    alt = [s for s in hr["alt"]]
    # tetikler: bant içindeyse bant sınırları; bant yeni kırıldıysa kırılan sınır (eski direnç destek olur);
    # değilse yapının son tepe/dibi (4 ATR'den yakınsa), o da yoksa en yakın güçlü seviye
    yuk = asa = None
    if icinde:
        yuk, asa = b["ust"], b["alt"]
    elif b and b["durum"] == "yukarı kırıldı" and c > b["ust"]:
        asa = b["ust"]
    elif b and b["durum"] == "aşağı kırıldı" and c < b["alt"]:
        yuk = b["alt"]
    if yuk is None:
        p = y.get("tetik_yukari")
        yuk = p if p and c < p <= c + 4 * a else (ust[0]["p"] if ust else None)
    if asa is None:
        p = y.get("tetik_asagi")
        asa = p if p and c - 4 * a <= p < c else (alt[0]["p"] if alt else None)
    # hedefler: fiyatın üstündeki/altındaki seviyeler + bant ölçülen hedefi, 0,3 ATR'den yakın olanlar tek sayılır
    hy_tum, ha_tum = list(ust), list(alt)
    if b and b["durum"] in ("içinde", "yukarı kırıldı") and b["hedef_yukari"] > c:
        hy_tum.append({"p": b["hedef_yukari"], "adlar": ["bant ölçülen hedefi"]})
    if b and b["durum"] in ("içinde", "aşağı kırıldı") and b["hedef_asagi"] < c:
        ha_tum.append({"p": b["hedef_asagi"], "adlar": ["bant ölçülen hedefi"]})

    def tekille(liste, artan):
        out = []
        for s in sorted(liste, key=lambda s: s["p"] if artan else -s["p"]):
            if not out or abs(s["p"] - out[-1]["p"]) > 0.3 * a:
                out.append(s)
        return out

    hy_tum, ha_tum = tekille(hy_tum, True), tekille(ha_tum, False)
    hy = [s for s in hy_tum if yuk and s["p"] > yuk + 0.3 * a][:2]       # yukarı tetikten sonraki hedefler
    ha = [s for s in ha_tum if asa and s["p"] < asa - 0.3 * a][:2]
    yz = (f"{_f(yuk)} üstünde günlük kapanış gelirse " + (f"{_hedef_zinciri(hy)} hedeflenir" if hy else "yakında güçlü engel kalmaz")
          if yuk else "yukarıda yakın bir tetik seviyesi yok")
    az = (f"{_f(asa)} altında günlük kapanış gelirse " + (f"{_hedef_zinciri(ha)} görülebilir" if ha else "yakında güçlü destek kalmaz")
          if asa else "aşağıda yakın bir destek yok")
    if puan >= 2 and asa:
        tercih, pivot, renk = "yukarı", asa, POZ
        ilk = [s for s in hy_tum][:2]
        metin = (f"{_f(asa)} üzerinde kaldıkça yukarı yön öncelikli. "
                 + (f"Yukarıda izlenecek seviyeler: {_hedef_zinciri(ilk)}." if ilk else "Yukarıda yakın bir engel yok."))
        alternatif = (f"{_f(asa)} altında günlük kapanış bu görüşü bozar; o durumda "
                      + (f"{_hedef_zinciri(ha)} görülebilir." if ha else "yakında güçlü destek kalmaz."))
    elif puan <= -2 and yuk:
        tercih, pivot, renk = "aşağı", yuk, NEG
        ilk = [s for s in ha_tum][:2]
        metin = (f"{_f(yuk)} altında kaldıkça baskı sürer; alım için erken. "
                 + (f"Aşağıda izlenecek seviyeler: {_hedef_zinciri(ilk)}." if ilk else "Aşağıda yakın bir destek yok."))
        alternatif = (f"{_f(yuk)} üstünde günlük kapanış görünümü olumluya çevirir; o durumda "
                      + (f"{_hedef_zinciri(hy)} hedeflenir." if hy else "yakında güçlü engel kalmaz."))
    else:
        tercih, pivot, renk = "bekle", None, NOTR
        aralik = f"{_f(asa)} – {_f(yuk)}" if yuk and asa else "mevcut aralık"
        metin = f"Net bir yön yok; {aralik} arasında kırılımı bekle. Yukarıda: {yz}. Aşağıda: {az}."
        alternatif = None
    # onay listesi (yukarı senaryo için; çoğu kullanıcı yalnızca alım yönünde işlem yapar)
    m = parcalar["momentum"]
    son_h = _son(d, "MACDh")
    onc_h = _son(d, "MACDh", -2)
    v, vo = _son(d, "Volume"), _son(d, "HACIM_ORT", -2)
    s20 = _son(d, "SMA20")
    onay = []
    if yuk:
        onay.append((f"Günlük kapanış {_f(yuk)} üstünde", c > yuk))
    if v and vo:
        onay.append((f"Hacim 20 günlük ortalamanın en az 1,5 katı (bugün {_k(v / vo)} katı)", v >= 1.5 * vo))
    if m.get("rsi") is not None:
        onay.append((f"RSI 50'nin üstünde (bugün {m['rsi']:.0f})", m["rsi"] > 50))
    if son_h is not None and onc_h is not None:
        onay.append(("MACD histogramı pozitif ve büyüyor", son_h > 0 and son_h > onc_h))
    if s20:
        onay.append((f"Fiyat 20 günlük ortalamanın ({_f(s20)}) üstünde", c > s20))
    if parcalar["haftalik"].get("yon") is not None:
        onay.append(("Haftalık yön aşağı değil", parcalar["haftalik"]["yon"] >= 0))
    return {"tercih": tercih, "pivot": pivot, "metin": metin, "alternatif": alternatif, "renk": renk,
            "tetik_yukari": yuk, "tetik_asagi": asa, "hedef_yukari": [s["p"] for s in hy], "hedef_asagi": [s["p"] for s in ha],
            "onay": onay}


# ---------------------------------------------------------------- kanıt (geçmiş istatistik)
KANIT_ANAHTAR = {
    "bant_yukari": "Yatay bant yukarı kırılımı", "bant_yukari_hacimli": "Hacimli bant yukarı kırılımı",
    "bant_asagi": "Yatay bant aşağı kırılımı", "choch_yukari": "Düşüş yapısında yapı değişimi (yukarı)",
    "choch_asagi": "Yükseliş yapısında yapı değişimi (aşağı)", "bos_yukari": "Yükseliş yapısında yeni tepe kırılımı",
    "bos_asagi": "Düşüş yapısında yeni dip kırılımı", "sikisma_yukari": "Sıkışma sonrası yukarı kırılım",
    "sikisma_asagi": "Sıkışma sonrası aşağı kırılım", "uyumsuzluk_poz": "Pozitif RSI uyumsuzluğu",
    "uyumsuzluk_neg": "Negatif RSI uyumsuzluğu",
    "tuzak_asagi": "Başarısız aşağı kırılım (tuzak)", "tuzak_yukari": "Başarısız yukarı kırılım (tuzak)",
    "geritest_yukari": "Yukarı kırılım sonrası geri test", "geritest_asagi": "Aşağı kırılım sonrası geri test",
    "supurme_dip": "Son dibin altına iğne, üstünde kapanış", "supurme_tepe": "Son tepenin üstüne iğne, altında kapanış",
}
YENI_OLAYLAR = ("tuzak_asagi", "tuzak_yukari", "geritest_yukari", "geritest_asagi", "supurme_dip", "supurme_tepe")


def kanit_cumlesi(anahtar, ist=None, ufuk=10, onek=""):
    """Autochartist biçimi: 'Geçmişte bu olay ... kez; 10 gün sonra ortalama ...; hedefe ulaşma ...'. Ölçüm yoksa None.
    Kaynak: olcum/trader_testi.py → sonuclar/trader_istatistik.json"""
    ist = ist if ist is not None else istatistik_oku()
    s = (ist or {}).get(anahtar)
    if not s:
        return None
    g, v = s.get(f"gelistirme_{ufuk}") or {}, s.get(f"dogrulama_{ufuk}") or {}
    if not g.get("n"):
        return None
    yon = s.get("yon", 1)
    n = g["n"] + v.get("n", 0)
    ag = lambda a: (g["n"] * (g.get(a) or 0) + v.get("n", 0) * (v.get(a) or 0)) / max(n, 1)
    cumle = (f"{onek}Geçmiş ({ist.get('_evren', 'test evreninde')}): bu olay {n} kez görüldü. Ertesi gün alıp {ufuk} gün tutmak "
             f"ortalama {_y(ag('ort'))} getirdi (maliyet sonrası); herhangi bir günde alıp tutmak {_y(ag('taban'))}.")
    ho, gd = s.get("dogrulama_hedef_orani"), s.get("dogrulama_geri_donus")
    if ho is not None and gd is not None:
        cumle += (f" Son iki yılda: 20 gün içinde ölçülen hedefe ulaşan kırılım oranı %{ho * 100:.0f}; "
                  f"ilk 5 günde bandın içine geri dönen oranı %{gd * 100:.0f}.")
    if s.get("kanitli") and s.get("yeni"):
        fz = [(s.get(f"{dn}_{ufuk}") or {}).get("fazla") for dn in ("gelistirme", "dogrulama", "son_sinav")]
        cumle += (" Geliştirme, doğrulama ve son 12 ayın üçünde de " + ("olumlu" if yon > 0 else "olumsuz")
                  + " yönde tuttu (endekse göre " + " / ".join(_y(x) for x in fz) + "). Etkisi küçüktür: tek başına "
                  "işlem nedeni değil, " + ("alım için destekleyici" if yon > 0 else "yeni alım için uyarı") + " olarak kullan.")
    elif s.get("kanitli"):
        cumle += " Test görmemiş dönemde de " + ("olumlu" if yon > 0 else "olumsuz") + " yönde tuttu."
    else:
        cumle += " Test görmemiş dönemde tutarlı bir üstünlük göstermedi: tek başına güvenilir bir sinyal sayılmaz."
    return cumle


# ---------------------------------------------------------------- ana giriş
def analiz(d, trend_cizgileri=None, ist=None):
    """Tek giriş noktası. d: OHLCV ya da gostergeler() çıktısı (en az ~1 yıl önerilir).
    Dönüş: {gorunum, gorunum_renk, puan, nedenler, bolumler: [{baslik, metin, renk, kanit}], senaryo, harita, grafik, parcalar}"""
    import harita as _harita
    d = hazirla(d)
    if len(d) < 60:
        return None
    ist = ist if ist is not None else istatistik_oku()
    sw = swingler(d)
    y = yapi(d)
    b = bant(d)
    sk = sikisma(d)
    m = momentum(d, sw)
    o = ortalamalar(d)
    hc = hacim(d)
    mm = mumlar(d)
    fm = formasyonlar(d, sw)
    fib = fibonacci(d)
    hf = haftalik(d)
    puan = y["puan"] + (b["puan"] if b else 0) + m["puan"] + o["puan"] + hc["puan"] + hf["puan"] \
        + sum(f_["yon"] for f_ in fm if f_.get("onay"))
    so = son_olaylar(d, ist)
    puan += sum(x["puan"] for x in so)
    parcalar = {"yapi": y, "bant": b, "sikisma": sk, "momentum": m, "ortalamalar": o, "hacim": hc, "mumlar": mm,
                "formasyonlar": fm, "fibonacci": fib, "haftalik": hf, "puan": puan}
    hr = _harita.harita(d, trend_cizgileri, ek=_seviye_adaylari(d, y, b, hc, fib))
    etiket, renk = gorunum_etiketi(puan)
    sen = senaryo(d, parcalar, hr) if hr else None

    bol = []
    kanit_y = None
    if y.get("kirilim") and y["kirilim"]["gun_once"] <= 10:
        k = y["kirilim"]
        kanit_y = kanit_cumlesi(f"{k['tur'].lower()}_{'yukari' if k['yon'] > 0 else 'asagi'}", ist)
    elif y["durum"] == "düşen":
        kanit_y = kanit_cumlesi("choch_yukari", ist)
    elif y["durum"] == "yükselen":
        kanit_y = kanit_cumlesi("choch_asagi", ist)
    bol.append({"baslik": "Piyasa yapısı", "metin": y["metin"], "renk": y["renk"], "kanit": kanit_y})
    if b:
        if b["durum"] == "içinde":
            kb = kanit_cumlesi("bant_yukari_hacimli", ist, onek="Hacimli yukarı kırılım olursa: ")
        elif "yukarı kırıldı" == b["durum"]:
            kb = kanit_cumlesi("bant_yukari_hacimli" if (b.get("hacim_kat") or 0) >= 1.5 else "bant_yukari", ist)
        elif "aşağı kırıldı" == b["durum"]:
            kb = kanit_cumlesi("bant_asagi", ist)
        else:
            kb = None
        bol.append({"baslik": "Yatay bant", "metin": b["metin"], "renk": b["renk"], "kanit": kb})
    fist = formasyon_istatistik_oku()
    for f_ in fm:
        s_f = formasyon_kaydi(f_, fist)
        kanitli = bool(s_f and s_f.get("kanitli"))
        bol.append({"baslik": "Formasyon", "metin": f_["metin"],
                    "renk": (POZ if f_["yon"] > 0 else NEG if f_["yon"] < 0 else NOTR) if kanitli else NOTR,
                    "kanit": formasyon_cumlesi(f_, s_f)})
    bol.append({"baslik": "Hareketli ortalamalar", "metin": o["metin"], "renk": o["renk"], "kanit": None})
    ku = None
    if m["uyumsuzluk"]:
        ku = kanit_cumlesi("uyumsuzluk_poz" if m["uyumsuzluk"][-1]["yon"] > 0 else "uyumsuzluk_neg", ist)
    bol.append({"baslik": "Momentum (RSI, MACD)", "metin": m["metin"], "renk": m["renk"], "kanit": ku})
    if hc["metin"] and hc["metin"] != "Hacim verisi yok.":
        bol.append({"baslik": "Hacim ve maliyet bölgeleri", "metin": hc["metin"], "renk": hc["renk"], "kanit": None})
    if sk["var"]:
        bol.append({"baslik": "Sıkışma", "metin": sk["metin"], "renk": NOTR, "kanit": kanit_cumlesi("sikisma_yukari", ist)})
    if mm:
        bol.append({"baslik": "Son mumlar", "metin": " ".join(f"{ad}: {ne}" for ad, _, ne in mm),
                    "renk": POZ if sum(x[1] for x in mm) > 0 else NEG if sum(x[1] for x in mm) < 0 else NOTR, "kanit": None})
    if fib:
        bol.append({"baslik": "Fibonacci", "metin": fib["metin"], "renk": NOTR, "kanit": None})
    bol.append({"baslik": "Haftalık grafik", "metin": hf["metin"], "renk": hf["renk"], "kanit": None})

    if so:
        bol.insert(1, {"baslik": "Son günlerin olayları", "metin": " ".join(x["metin"] for x in so),
                       "renk": POZ if sum(x["puan"] for x in so) > 0 else NEG if sum(x["puan"] for x in so) < 0 else NOTR,
                       "kanit": " ".join(x["kanit"] for x in so if x["kanit"]) or None})

    olumlu = [x["baslik"] for x in bol if x["renk"] == POZ]
    olumsuz = [x["baslik"] for x in bol if x["renk"] == NEG]
    grafik = {"noktalar": [(s["tarih"], s["p"], s["etiket"], s["tur"]) for s in sw if s["etiket"]][-12:],
              "bant": (b["bas"], b["bit"], b["ust"], b["alt"]) if b else None,
              "poc": (hc.get("profil") or {}).get("poc"),
              "pivot": sen["pivot"] if sen else None, "tetik_yukari": sen["tetik_yukari"] if sen else None,
              "tetik_asagi": sen["tetik_asagi"] if sen else None}
    g_gecti, g_not = gorunum_olcumu()
    if sen and not g_gecti:            # 'tercih' aynı puandan gelir; ölçümde ayırt etmedi → yön rengi verilmez
        sen["renk"] = NOTR
    return {"gorunum": etiket, "gorunum_renk": renk if g_gecti else NOTR, "gorunum_gecti": g_gecti, "gorunum_not": g_not,
            "puan": puan, "olumlu": olumlu, "olumsuz": olumsuz,
            "bolumler": bol, "senaryo": sen, "harita": hr, "grafik": grafik, "parcalar": parcalar}


OLAY_METNI = {
    "tuzak_asagi": "Bant aşağı kırılmıştı ama fiyat yeniden bandın içine döndü (başarısız aşağı kırılım).",
    "tuzak_yukari": "Bant yukarı kırılmıştı ama fiyat yeniden bandın içine döndü: yukarıda alanlar tuzağa düştü (başarısız yukarı kırılım).",
    "geritest_yukari": "Yukarı kırılan bandın üst sınırına geri çekildi ve üstünde tutundu (geri test).",
    "geritest_asagi": "Aşağı kırılan bandın alt sınırına (artık direnç) aşağıdan yükseldi ama üstüne çıkamadı (geri test).",
    "supurme_dip": "Gün içinde son dibin altına inip üstünde kapattı: aşağıdaki stoplar alınıp geri dönüldü.",
    "supurme_tepe": "Gün içinde son tepenin üstüne çıkıp altında kapattı: yukarıdaki alıcılar tutunamadı.",
}


def son_olaylar(d, ist=None, gun=3):
    """Son `gun` iş gününde görülen Aşama 6b olayları (tuzak, geri test, süpürme). Kanıtlı olanlar puanı ±2 etkiler.
    Dönüş: [{anahtar, metin, kanit, puan}]"""
    ist = ist if ist is not None else istatistik_oku()
    try:
        ol = olay_serileri(d.tail(400)).tail(gun)
    except Exception:
        return []
    out = []
    for k in YENI_OLAYLAR:
        if k not in ol or not ol[k].any():
            continue
        once = gun - 1 - int(np.flatnonzero(ol[k].to_numpy())[-1])
        zaman = "Bugün" if once == 0 else f"{once} gün önce"
        s = (ist or {}).get(k) or {}
        out.append({"anahtar": k, "metin": f"{zaman}: {OLAY_METNI[k]}", "kanit": kanit_cumlesi(k, ist),
                    "puan": 2 * OLAY_YON[k] if s.get("kanitli") else 0})
    return out


def rapor_satirlari(a):
    """hisse_analiz.py raporu için düz metin satırları."""
    if not a:
        return ["* Trader analizi için yeterli veri yok."]
    L = [f"* Grafik görünümü (tarif): {a['gorunum']} (olumlu: {', '.join(a['olumlu']) or 'yok'}; olumsuz: {', '.join(a['olumsuz']) or 'yok'}). "
         + a.get("gorunum_not", "Bu bir tarif özetidir, al/sat kararı değildir.")]
    s = a["senaryo"]
    if s:
        L.append(f"* Tercih: {s['metin']}")
        if s["alternatif"]:
            L.append(f"* Alternatif: {s['alternatif']}")
        if s["pivot"]:
            L.append(f"* Pivot (karar seviyesi): {_f(s['pivot'])}")
        if s["onay"]:
            L.append("* Yukarı kırılım için onay listesi: " + "; ".join(f"{'[x]' if ok else '[ ]'} {ad}" for ad, ok in s["onay"]))
    for b in a["bolumler"]:
        L.append(f"* {b['baslik']}: {b['metin']}" + (f" ({b['kanit']})" if b.get("kanit") else ""))
    return L


# ---------------------------------------------------------------- ölçüm için olay serileri
def _seyrelt(m, ara=10):
    """Aynı olay `ara` gün içinde tekrarlarsa ilki sayılır."""
    m = np.asarray(m, bool)
    out = np.zeros(len(m), bool)
    son = -10 ** 9
    for i in np.flatnonzero(m):
        if i - son >= ara:
            out[i] = True
            son = i
    return out


def olay_serileri(d):
    """Her gün için olaylar (bool). Olay t günü kapanışında bilinir; yalnızca t'ye kadarki veri kullanılır.
    Kolonlar: KANIT_ANAHTAR anahtarları."""
    d = hazirla(d)
    c = d["Close"]
    o = {}
    # yatay bant kırılımı: dün biten en az 10 günlük bant
    b = bant_serisi(d)
    gecerli = b["BANT_GUN"].shift(1) >= BANT_OLCUM_MIN
    ust, alt = b["BANT_UST"].shift(1), b["BANT_ALT"].shift(1)
    hacimli = d["Volume"] >= 1.5 * d["HACIM_ORT"].shift(1)
    o["bant_yukari"] = gecerli & (c > ust)
    o["bant_yukari_hacimli"] = o["bant_yukari"] & hacimli & (d["Volume"] > 0)
    o["bant_asagi"] = gecerli & (c < alt)
    # tuzak (başarısız kırılım) ve geri test: kırılımın ilk günündeki bant sınırları sabitlenir
    N0 = len(d)
    cc, hh, ll = c.to_numpy(float), d["High"].to_numpy(float), d["Low"].to_numpy(float)
    aa = d["ATR"].to_numpy(float)
    us, al = ust.to_numpy(float), alt.to_numpy(float)
    tz_a, tz_y, gt_y, gt_a = (np.zeros(N0, bool) for _ in range(4))
    for anahtar, yon in (("bant_yukari", 1), ("bant_asagi", -1)):
        ham = o[anahtar].fillna(False).to_numpy(bool)
        ilk = ham & ~np.r_[False, ham[:-1]]
        for b_ in np.flatnonzero(ilk):
            u_, a_ = us[b_], al[b_]
            # tuzak: 5 gün içinde ilk kez yeniden bandın içinde kapanış
            for t in range(b_ + 1, min(b_ + 6, N0)):
                if (yon > 0 and cc[t] <= u_) or (yon < 0 and cc[t] >= a_):
                    (tz_y if yon > 0 else tz_a)[t] = True
                    break
            # geri test: kapanışlar kırılım tarafında kalırken kırılan sınıra gün içinde yaklaşıp tutunma
            for t in range(b_ + 1, min(b_ + 16, N0)):
                if (yon > 0 and cc[t] <= u_) or (yon < 0 and cc[t] >= a_):
                    break                                    # kırılım bozuldu: geri test yok
                if t - b_ < 2 or not np.isfinite(aa[t]):
                    continue
                if (yon > 0 and ll[t] <= u_ + 0.25 * aa[t]) or (yon < 0 and hh[t] >= a_ - 0.25 * aa[t]):
                    (gt_y if yon > 0 else gt_a)[t] = True
                    break
    o["tuzak_asagi"], o["tuzak_yukari"], o["geritest_yukari"], o["geritest_asagi"] = tz_a, tz_y, gt_y, gt_a
    # yapı
    y = yapi_serisi(d)
    dur1 = y["DURUM"].shift(1)
    t1, d1 = y["SON_T"].shift(1), y["SON_D"].shift(1)
    yukari_kes = (c > t1) & (c.shift(1) <= t1)
    asagi_kes = (c < d1) & (c.shift(1) >= d1)
    o["choch_yukari"] = (dur1 == -1) & yukari_kes
    o["bos_yukari"] = (dur1 == 1) & yukari_kes
    o["choch_asagi"] = (dur1 == 1) & asagi_kes
    o["bos_asagi"] = (dur1 == -1) & asagi_kes
    # likidite süpürmesi (stop avı): son teyitli dibin altına iğne atıp üstünde kapanış (ve tersi)
    o["supurme_dip"] = (d["Low"] < d1) & (c > d1) & (c.shift(1) > d1)
    o["supurme_tepe"] = (d["High"] > t1) & (c < t1) & (c.shift(1) < t1)
    # sıkışma kırılımı
    s = sikisma_serisi(d)
    sik = s["BANT_YUZDELIK"].shift(1) <= SIKISMA_YUZDELIK
    o["sikisma_yukari"] = sik & (c > d["BBu"]) & (c.shift(1) <= d["BBu"].shift(1))
    o["sikisma_asagi"] = sik & (c < d["BBl"]) & (c.shift(1) >= d["BBl"].shift(1))
    # RSI uyumsuzluğu (ikinci dip/tepe teyit edildiği gün)
    h, l_ = d["High"].to_numpy(float), d["Low"].to_numpy(float)
    r = d["RSI"].to_numpy(float)
    ph, pl = _pivotlar(h, l_, SWING_N)
    N = len(d)
    poz, neg = np.zeros(N, bool), np.zeros(N, bool)
    for dizi, fiy, hedef, yon in ((pl, l_, poz, 1), (ph, h, neg, -1)):
        for k in range(1, len(dizi)):
            i, j = dizi[k], dizi[k - 1]
            t = i + SWING_N
            if t >= N or not (5 <= i - j <= 80) or not (np.isfinite(r[i]) and np.isfinite(r[j])):
                continue
            if yon > 0 and fiy[i] < fiy[j] and r[i] > r[j] + 2:
                hedef[t] = True
            if yon < 0 and fiy[i] > fiy[j] and r[i] < r[j] - 2:
                hedef[t] = True
    o["uyumsuzluk_poz"], o["uyumsuzluk_neg"] = poz, neg
    out = pd.DataFrame({k: _seyrelt(pd.Series(v).fillna(False).to_numpy(bool)) for k, v in o.items()}, index=d.index)
    return out


OLAY_YON = {"bant_yukari": 1, "bant_yukari_hacimli": 1, "bant_asagi": -1, "choch_yukari": 1, "choch_asagi": -1,
            "bos_yukari": 1, "bos_asagi": -1, "sikisma_yukari": 1, "sikisma_asagi": -1, "uyumsuzluk_poz": 1, "uyumsuzluk_neg": -1,
            "tuzak_asagi": 1, "tuzak_yukari": -1, "geritest_yukari": 1, "geritest_asagi": -1, "supurme_dip": 1, "supurme_tepe": -1}
