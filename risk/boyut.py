"""Pozisyon boyutu ve portföy risk sınırları.

Pozisyon (lot) = (sermaye × işlem riski %) / (giriş − stop). Varsayılan risk %0,5, üst sınır %1.
Toplam açık risk (bütün açık pozisyonların stopa kadar kaybı) ≤ sermayenin %4'ü. Aynı sektörde en fazla 2 pozisyon.
Düşüş freni: sermaye zirvesinden %10 düşüşte işlem riski yarıya iner; %15'te yeni işlem yok.
Kesirli (yarım) Kelly yalnız BİLGİ amaçlı gösterilir; boyut için kullanılmaz.
"""
import math

from risk.sektor import sektor

VARSAYILAN_RISK = 0.005
UST_RISK = 0.01
TOPLAM_RISK = 0.04
SEKTOR_MAKS = 2
FREN_YARI, FREN_DUR = 0.10, 0.15


def dusus_freni(sermaye, zirve):
    """Dönüş: (çarpan, durum, düşüş). çarpan 1 normal, 0,5 yarım risk, 0 yeni işlem yok."""
    if not zirve or zirve <= 0 or sermaye is None:
        return 1.0, "normal", 0.0
    d = max(0.0, 1 - sermaye / zirve)
    if d >= FREN_DUR:
        return 0.0, "dur", d
    if d >= FREN_YARI:
        return 0.5, "yarim", d
    return 1.0, "normal", d


def pozisyon(sermaye, giris, stop, risk=VARSAYILAN_RISK, zirve=None, acik=None, sembol=None):
    """Önerilen lot ve gerekçeler. acik: [{sembol, giris, stop, lot}] açık pozisyonlar.
    Dönüş: {lot, risk_orani, risk_tl, pozisyon_tl, engel (None ya da neden), notlar[]}."""
    notlar = []
    risk = min(max(float(risk), 0.0), UST_RISK)
    if risk != VARSAYILAN_RISK:
        notlar.append(f"İşlem riski %{risk * 100:.2f}".replace(".", ","))
    carpan, durum, d = dusus_freni(sermaye, zirve)
    if durum == "dur":
        return {"lot": 0, "risk_orani": 0.0, "risk_tl": 0.0, "pozisyon_tl": 0.0,
                "engel": f"Düşüş freni: sermaye zirveden %{d * 100:.1f} aşağıda (≥ %15) — yeni işlem yok".replace(".", ","),
                "notlar": notlar}
    if durum == "yarim":
        risk *= carpan
        notlar.append(f"Düşüş freni: zirveden %{d * 100:.1f} aşağıda, risk yarıya indi".replace(".", ","))
    if not (giris and stop) or giris <= stop:
        return {"lot": 0, "risk_orani": risk, "risk_tl": 0.0, "pozisyon_tl": 0.0, "engel": "Stop girişin altında olmalı",
                "notlar": notlar}
    acik = acik or []
    if sembol and sum(1 for p in acik if sektor(p["sembol"]) == sektor(sembol) and sektor(sembol) != "Diğer") >= SEKTOR_MAKS:
        return {"lot": 0, "risk_orani": risk, "risk_tl": 0.0, "pozisyon_tl": 0.0,
                "engel": f"Aynı sektörde ({sektor(sembol)}) zaten {SEKTOR_MAKS} pozisyon var", "notlar": notlar}
    mevcut = toplam_acik_risk(acik)
    kalan = max(0.0, TOPLAM_RISK * sermaye - mevcut)
    risk_tl = min(sermaye * risk, kalan)
    if risk_tl <= 0:
        return {"lot": 0, "risk_orani": risk, "risk_tl": 0.0, "pozisyon_tl": 0.0,
                "engel": "Toplam açık risk sınırı (%4) dolu", "notlar": notlar}
    if risk_tl < sermaye * risk:
        notlar.append("Toplam açık risk sınırına (%4) göre küçültüldü")
    lot = int(math.floor(risk_tl / (giris - stop)))
    if lot * giris > sermaye:
        lot = int(sermaye // giris)
        notlar.append("Pozisyon sermayeyi aşacağı için küçültüldü (kaldıraç yok)")
    return {"lot": lot, "risk_orani": risk, "risk_tl": lot * (giris - stop), "pozisyon_tl": lot * giris, "engel": None,
            "notlar": notlar}


def toplam_acik_risk(acik):
    return float(sum(max(0.0, (p["giris"] - p["stop"])) * p.get("lot", 0) for p in acik or []))


def yarim_kelly(isabet, ort_kazanc_R, ort_kayip_R):
    """Bilgi: yarım Kelly oranı (R cinsinden kazanç/kayıp ile). Kenar yoksa 0. Boyut için KULLANILMAZ."""
    if not (ort_kazanc_R and ort_kayip_R) or ort_kayip_R >= 0 or ort_kazanc_R <= 0:
        return 0.0
    b = ort_kazanc_R / abs(ort_kayip_R)
    f = isabet - (1 - isabet) / b
    return max(0.0, f / 2)


# ------------------------------------------------------------------ PLAN.md 36: risk hesabı (Decimal, maliyetli)
# Tahmin yapmaz; girilen fiyatların aritmetiğidir. Maliyet tarayıcı ve RAPOR_32 ile aynı: alış = (fiyat + 1 adım) ×
# (1 + komisyon), satış = max(fiyat − 1 adım, 1 adım) × (1 − komisyon). BIST dışı: adım/kayma yok, yalnız komisyon.
from decimal import ROUND_DOWN, Decimal  # noqa: E402

KOMISYON_D = Decimal("0.0015")
RISK_SECENEK = (Decimal("0.0025"), Decimal("0.005"), Decimal("0.01"))
TABAN = Decimal("0.10")          # BIST günlük alt sınır (kötü gün satırı)
YOGUN = Decimal("0.25")          # pozisyon sermayenin %25'inden büyükse uyarı
RR_UYARI = Decimal("1.5")        # masraf sonrası R/Ö bunun altındaysa uyarı
MASRAF_UYARI = Decimal("0.20")   # masraf hisse başı kaybın %20'sinden büyükse uyarı
YAKIN_ADIM = 2                   # zarar kes girişe 2 fiyat adımından yakınsa uyarı
KESIR = Decimal("0.000001")      # kripto lot hassasiyeti


def _dz(x):
    if x is None:
        return None
    d = x if isinstance(x, Decimal) else Decimal(str(x))
    return d if d.is_finite() else None


def _yz(x, h=1):
    return ("%" + f"{x * 100:.{h}f}").replace(".", ",")


def yz_ek(x, h=1):
    """Yüzde ve iyelik eki: %25'i, %22'si, %0,50'si (söylenen son sayıya göre)."""
    from tarayici import _sira_ek
    m = _yz(x, h)
    tam, _, kes = m[1:].partition(",")
    n = int(kes) if kes and int(kes) else int(tam)
    return m + "'" + _sira_ek(n).split("'", 1)[1]


def risk_hesabi(sermaye, giris, stop, hedef=None, risk=Decimal("0.005"), zirve=None, acik=None, sembol=None,
                bist=True, komisyon=KOMISYON_D, kesirli=False, hedef2=None):
    """Kaç lot alınmalı? Dönüş (Decimal alanlar): engel (None ya da neden), lot, risk_orani, risk_butce, giris, stop,
    hedef (BIST'te fiyat adımına yuvarlanmış), alis_birim, satis_birim, birim_kayip, pozisyon_tl, sermaye_payi,
    stop_kayip, stop_oran, hedef_kazanc, rr_net, masraf_payi, taban_kayip, notlar[], uyarilar[].
    PLAN.md 37: hedef2 (TP2) verilirse hedef2_kazanc ve rr2_net; kalite = 'dusuk' (masraf sonrası R/Ö < 1,5: pas),
    'yeterli' ya da 'yok' (hedef yok)."""
    from tarayici import adima_yuvarla, fiyat_adimi
    S, g, s, h = _dz(sermaye), _dz(giris), _dz(stop), _dz(hedef)
    k = _dz(komisyon)
    r = min(max(_dz(risk) or Decimal(0), Decimal(0)), Decimal(str(UST_RISK)))
    out = {"engel": None, "lot": Decimal(0), "risk_orani": r, "risk_butce": Decimal(0), "giris": g, "stop": s, "hedef": h,
           "alis_birim": None, "satis_birim": None, "birim_kayip": None, "pozisyon_tl": Decimal(0),
           "sermaye_payi": Decimal(0), "stop_kayip": Decimal(0), "stop_oran": Decimal(0), "hedef_kazanc": None,
           "rr_net": None, "masraf_payi": None, "taban_kayip": None, "notlar": [], "uyarilar": [],
           "hedef2": _dz(hedef2), "hedef2_kazanc": None, "rr2_net": None, "kalite": "yok"}
    notlar, uy = out["notlar"], out["uyarilar"]

    def engel(neden):
        out["engel"] = neden
        return out

    if not S or S <= 0:
        return engel("Sermaye girilmedi")
    if not g or not s or g <= 0 or s <= 0:
        return engel("Giriş ve zarar kes fiyatı girilmeli")
    if bist:
        g2, s2 = adima_yuvarla(g), adima_yuvarla(s)
        h2 = adima_yuvarla(h) if h else h
        if (g2, s2, h2) != (g, s, h):
            notlar.append("Fiyatlar Borsa İstanbul fiyat adımına yuvarlandı")
        g, s, h = g2, s2, h2
        out.update(giris=g, stop=s, hedef=h)
        if out["hedef2"]:
            out["hedef2"] = adima_yuvarla(out["hedef2"])
    if s >= g:
        return engel("Zarar kes, giriş fiyatından düşük olmalı")
    # düşüş freni, sektör ve toplam açık risk: pozisyon() ile aynı kurallar
    carpan, durum, d = dusus_freni(float(S), zirve)
    if durum == "dur":
        return engel(f"Düşüş freni: sermaye zirveden {_yz(d)} aşağıda (≥ %15), yeni işlem yok")
    if durum == "yarim":
        r = r / 2
        notlar.append(f"Düşüş freni: sermaye zirveden {_yz(d)} aşağıda, risk yarıya indi")
    out["risk_orani"] = r
    acik = acik or []
    if sembol and sektor(sembol) != "Diğer" and sum(1 for p in acik if sektor(p["sembol"]) == sektor(sembol)) >= SEKTOR_MAKS:
        return engel(f"Aynı sektörde ({sektor(sembol)}) zaten {SEKTOR_MAKS} açık pozisyon var")
    kalan = max(Decimal(str(TOPLAM_RISK)) * S - Decimal(str(toplam_acik_risk(acik))), Decimal(0))
    butce = min(S * r, kalan)
    if butce <= 0:
        return engel("Açık işlemlerin toplam riski sınırda (sermayenin %4'ü), yeni işlem yok")
    if butce < S * r:
        notlar.append("Açık işlemlerin toplam riski %4 sınırına yakın; bütçe küçültüldü")
    out["risk_butce"] = butce

    def alis(p):
        a = fiyat_adimi(p) if bist else Decimal(0)
        return (p + a) * (1 + k)

    def satis(p):
        a = fiyat_adimi(p) if bist else Decimal(0)
        return max(p - a, a) * (1 - k)

    al, sat = alis(g), satis(s)
    bk = al - sat
    out.update(alis_birim=al, satis_birim=sat, birim_kayip=bk)
    q = KESIR if kesirli else Decimal(1)
    lot = (butce / bk).quantize(q, rounding=ROUND_DOWN)
    if lot * al > S:
        lot = (S / al).quantize(q, rounding=ROUND_DOWN)
        notlar.append("Pozisyon sermayeyi aşacağı için küçültüldü (kaldıraç yok); gerçek risk daha düşük")
    if lot <= 0:
        return engel("Bu risk bütçesiyle 1 lot bile fazla: zarar kes girişe göre çok uzak ya da sermaye küçük")
    out["lot"] = lot
    out["pozisyon_tl"] = lot * al
    out["sermaye_payi"] = lot * al / S
    out["stop_kayip"] = lot * bk
    out["stop_oran"] = lot * bk / S
    out["masraf_payi"] = (bk - (g - s)) / bk
    if h and h > g:
        out["hedef_kazanc"] = lot * (satis(h) - al)
        out["rr_net"] = out["hedef_kazanc"] / out["stop_kayip"]
        out["kalite"] = "dusuk" if out["rr_net"] < RR_UYARI else "yeterli"
    h2 = out["hedef2"]
    if h2 and h2 > g:
        out["hedef2_kazanc"] = lot * (satis(h2) - al)
        out["rr2_net"] = out["hedef2_kazanc"] / out["stop_kayip"]
    if s > g * (1 - TABAN):
        out["taban_kayip"] = lot * (al - satis(g * (1 - TABAN)))
    # uyarılar (PLAN.md 36'daki sabit eşikler)
    if out["sermaye_payi"] > YOGUN:
        uy.append(f"Sermayenin {yz_ek(out['sermaye_payi'], 0)} tek hisseye gidiyor. Hisse zarar kesin altında açılırsa "
                  "kayıp planlanandan büyük olur.")
    if h is not None and h <= g:
        uy.append("Hedef, girişin üstünde değil.")
    elif out["rr_net"] is not None and out["rr_net"] < RR_UYARI:
        uy.append("Hedef riske göre küçük: masraf sonrası kazanç, zarar kesteki kaybın 1,5 katından az.")
    if out["masraf_payi"] > MASRAF_UYARI:
        uy.append(f"Masraf, zarar kesteki kaybın {yz_ek(out['masraf_payi'], 0)}: zarar kes girişe çok yakın.")
    if bist and g - s < YAKIN_ADIM * fiyat_adimi(s):
        uy.append("Zarar kes girişe 2 fiyat adımından yakın; küçük bir dalgalanmada çalışır.")
    return out
