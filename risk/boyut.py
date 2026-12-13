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
