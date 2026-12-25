"""Piyasa rejimi: hissenin bugünkü koşulu ve o koşulda hangi okumanın önemli olduğu."""
from __future__ import annotations

AD = {"guclu_yukselis": "güçlü yükseliş", "zayif_yukselis": "zayıf yükseliş", "guclu_dusus": "güçlü düşüş", "zayif_dusus": "zayıf düşüş", "yatay": "yatay seyir",
      "sikisma": "sıkışma", "genisleme": "oynaklık patlaması", "donus": "olası trend dönüşü", "duzeltme": "yükseliş içinde düzeltme", "tepki": "düşüş içinde tepki",
      "yukari_aday": "yükselişe dönme çabası", "asagi_aday": "düşüşe dönme riski"}
# aile ağırlıkları: trendde yapı ve trend, yatayda bölgeler ve momentum, sıkışmada hacim öne çıkar
AGIRLIK = {"trend": dict(yapi=.3, trend=.3, momentum=.1, hacim=.1, goreli=.2), "yatay": dict(yapi=.2, trend=.1, momentum=.3, hacim=.2, goreli=.2),
           "gecis": dict(yapi=.35, trend=.1, momentum=.2, hacim=.2, goreli=.15)}


def belirle(ana: int, kisa: int, tr: dict, yp: dict, oy: dict) -> dict:
    """ana/kisa: teknik.yon. Dönüş: kod, ad, grup, neden, trend_guc (metinde yazılan trend gücü; neden ile çelişmez)."""
    son = yp["gunluk"]["son"]
    donus = son and son["tur"] in ("CHoCH", "MSS") and son["gecerli"] and not son["basarisiz"] and son["gun_once"] <= 15 and son["yon"] == -ana and ana != 0
    guclu = (tr["adx"] or 0) >= 25
    ters = guclu and ana * (tr["di_fark"] or 0) < 0                              # ADX yönü söylemez: hareket güçlü ama ana yönün tersine (BTC 25.12.2026: "trend gücü düşük" ile "trend güçlü" yan yana yazıyordu)
    if oy["sikisma"] and oy["sikisma_gun"] >= 3:
        k, n = "sikisma", f"fiyat {oy['sikisma_gun']} gündür dar bantta"
    elif oy["genisleme"] and oy["anormal"]:
        k, n = "genisleme", "günlük hareketler olağanın çok üstünde"
    elif donus:
        k, n = "donus", "ana yöne ters ilk kırılım geldi"
    elif ana > 0:
        k, n = ("duzeltme", "ana yön yukarı ama fiyat kısa ortalamaların altında") if kisa < 0 else ("guclu_yukselis", "ana yön yukarı ve trend güçlü") if guclu and tr["di_fark"] > 0 \
            else ("zayif_yukselis", "ana yön yukarı ama son haftalarda aşağı hamleler ağır basıyor" if ters else "ana yön yukarı ama trend güçlü değil")
    elif ana < 0:
        k, n = ("tepki", "ana yön aşağı, fiyat kısa ortalamaların üstüne çıktı") if kisa > 0 else ("guclu_dusus", "ana yön aşağı ve düşüş trendi güçlü") if guclu and tr["di_fark"] < 0 \
            else ("zayif_dusus", "ana yön aşağı ama son haftalarda yukarı hamleler ağır basıyor" if ters else "ana yön aşağı ama trend güçlü değil")
    elif kisa > 0 and yp["gunluk"]["yon"] > 0:
        k, n = "yukari_aday", "günlük yapı yukarı döndü ama uzun vadeli yön henüz onaylamadı"
    elif kisa < 0 and yp["gunluk"]["yon"] < 0:
        k, n = "asagi_aday", "günlük yapı aşağı döndü, uzun vadeli yön henüz bozulmadı"
    else:
        k, n = "yatay", "uzun vadeli yön net değil"
    grup = "yatay" if k == "yatay" else "gecis" if k in ("sikisma", "genisleme", "donus") else "trend"
    return dict(kod=k, ad=AD[k], neden=n, grup=grup, agirlik=AGIRLIK[grup], trend_guc="karışık" if ters else tr["guc"])
