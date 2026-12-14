"""Aşama 6 özet raporu: olcum/RAPOR_<tarih>.md. Sayılar yalnız JSON sonuçlarından okunur (elle yazılmaz).

Kullanım: python -m olcum.rapor_ozet
"""
import json
from datetime import datetime
from pathlib import Path

import numpy as np

from olcum import deneme_kaydi as DK
from olcum.olasilik_testi import HEDEF_AD

KOK = Path(__file__).resolve().parent
S = KOK / "sonuclar"
DONEM = {"gelistirme": "Geliştirme 2018–2022", "dogrulama": "Doğrulama 2023–2024", "son_sinav": "Son sınav 2025–2026"}


def _j(ad):
    return json.loads((S / ad).read_text(encoding="utf-8"))


def _s(x, nd=2, yuzde=False, isaret=False):
    if x is None or not isinstance(x, (int, float)) or not np.isfinite(x):
        return "—"
    v = x * 100 if yuzde else x
    t = f"{v:+.{nd}f}" if isaret else f"{v:.{nd}f}"
    return ("%" if yuzde else "") + t.replace(".", ",").replace("-", "−")


def kural_tablosu(h):
    L = ["| Kural | Dönem | İşlem | İsabet | Beklenti R | XU100'e göre (işlem başı) | Rastgele yüzdelik | q (BH) | DSR | Sonuç |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for kod, k in h["kurallar"].items():
        for dn, ad in DONEM.items():
            d = k["donem"].get(dn) or {}
            n = d.get("n", 0)
            L.append(f"| {k['ad']} | {ad} | {n} | {_s(d.get('isabet'), 0, True) if n else '—'} | "
                     f"{_s(d.get('beklenti_R')) if n else '—'} | {_s(d.get('ort_fazla'), 2, True, True) if n else '—'} | "
                     f"{_s(d.get('rastgele_yuzdelik'), 0, True) if n else '—'} | "
                     f"{_s(d.get('q')) if dn == 'dogrulama' else ''} | {_s(d.get('dsr')) if dn == 'dogrulama' else ''} | "
                     f"{('**' + k['karar'] + '**') if dn == 'son_sinav' else ''} |")
    return L


def olasilik_tablosu(o):
    L = ["| Dönem | Örnek | Taban (üst önce) | Brier beceri | Yüksek dilim örnek | Yüksek dilim üst önce | Yüksek dilim net R | "
         "Yüksek dilim XU100'e göre | İlk-5 XU100'e göre |", "|---|---|---|---|---|---|---|---|---|"]
    for dn, ad in DONEM.items():
        d = o["donem"].get(dn)
        if not d:
            continue
        y = d["yuksek"]
        L.append(f"| {ad} | {d['n']} | {_s(d['oran'], 1, True)} | {_s(d['bss'], 3)} | {y['n']} | {_s(y['oran'], 1, True)} | "
                 f"{_s(y['net_R'], 3)} | {_s(y['fazla'], 2, True, True)} | {_s(d['ilk5'].get('fazla'), 2, True, True)} |")
    return L


def kalibrasyon_tablosu(o, dn):
    L = ["| Kutu | Örnek | Tahmin | Gerçekleşen |", "|---|---|---|---|"]
    for k, n, p, y in o["donem"][dn]["guvenilirlik"]:
        L.append(f"| {k} | {n} | {_s(p, 1, True)} | {_s(y, 1, True)} |")
    return L


def kantil_tablosu(o):
    L = ["| Aralık | Dönem | Kapsama (%10–%90) | Kayıp (model) | Kayıp (sabit) | Karar |", "|---|---|---|---|---|---|"]
    for h, kar in o["karar"].items():
        if h == "lojistik":
            continue
        for dn, ad in DONEM.items():
            d = (o["donem"].get(dn) or {}).get("kantil", {}).get(h)
            if not d:
                continue
            L.append(f"| {HEDEF_AD.get(h, h)} | {ad} | {_s(d['kapsama'], 1, True)} | {_s(d['pinball'], 5)} | "
                     f"{_s(d['pinball_sabit'], 5)} | {kar if dn == 'son_sinav' else ''} |")
    return L


def yaz():
    h, o, dn = _j("h_kurallar.json"), _j("olasilik.json"), _j("denetim.json")
    kilit = _j("son_sinav_kilidi.json")
    tarih = datetime.now()
    b = h["baz"]["ana"]
    L = [f"# RAPOR {tarih:%d.%m.%Y} — Olasılık + aralık motoruna geçiş: sonuçlar", "",
         f"Son sınav (2025–2026) {kilit['tarih']} tarihinde bir kez açıldı. Toplam deneme sayısı (deneme_kaydi.csv): "
         f"**{DK.deneme_sayisi()}**. Ayrıntı: RAPOR_29 (denetim), RAPOR_30 (kurallar), RAPOR_31 (olasılık). Ön kayıtlar: PLAN.md 31–33.",
         "", "## 1. Aşama 0 — denetim bulguları", "",
         f"- **Hayatta kalma yanlılığı vardı.** Eski ölçümler bugünün 31 büyük hissesiyle yapılmıştı. Yıl yıl likit-30 listesi "
         f"kuruldu (`olcum/evren_tarihce.csv`, {dn.get('tarihce_bist30_birlesim', '—')} farklı hisse). Momentum ilk-5 geliştirme "
         f"döneminde eski evrende yıllık {_s(h['baz']['eski31']['gelistirme']['ilk5_yillik'], 1, True, True)}, tarihsel evrende "
         f"{_s(b['gelistirme']['ilk5_yillik'], 1, True, True)} çıktı.",
         f"- **Bedelsiz / bölünme sıçramaları:** {len(dn.get('sicramalar', []))} şüpheli sıçrama bulundu; ölçüm kopyasında geriye "
         "doğru düzeltildi, fiyat adımı kayması gerçek fiyattan hesaplanıyor.",
         "- **Geleceği görme yok:** kesme sınamalarının hepsi geçti; pivotlar onay gününden sonra kullanılıyor; bütün ölçümler "
         "ertesi gün açılışta giriyor (maliyet + fiyat adımı).",
         "- **Haftalık okuma bitmemiş haftayı kullanıyor:** gün içinde değişebilir (yeniden boyama), geçmişe sızıntı değil.", "",
         "## 2. Aşama 2 — aday kurallar (H1–H5)", "", *kural_tablosu(h), "",
         f"Rastgele yüzdelik: kuralın işlem başı getirisinin, aynı sayıda rastgele girişin 1000 tekrarlık dağılımındaki yeri. "
         f"H4 rejim filtresi faydalı mı (ön kayıtlı ölçüt): **{'EVET' if h['h4'].get('faydali') else 'HAYIR'}**.", "",
         "Momentum ilk-5 (tarihsel evren, maliyet sonrası, yıllık) ve XU100:", "",
         "| Dönem | İlk-5 | XU100 | Aylık fark |", "|---|---|---|---|",
         *[f"| {DONEM[d]} | {_s(b[d]['ilk5_yillik'], 1, True, True)} | {_s(b[d]['xu100_yillik'], 1, True, True)} | "
           f"{_s(b[d]['ilk5_aylik_fazla'], 2, True, True)} |" for d in DONEM if d in b], "",
         "## 3. Aşama 3 — olasılık motoru", "", *olasilik_tablosu(o), "",
         f"**Olasılık kararı: {o['karar']['lojistik']}.**", "",
         "Kalibrasyon (son sınav, örneklem dışı):", "", *kalibrasyon_tablosu(o, "son_sinav"), "",
         "Aralık modelleri:", "", *kantil_tablosu(o), "",
         "## 4. Ekranda ne değişti", "",
         "- Yeni **Olasılık** görünümü (BIST hisseleri): İŞLEM YOK kutusu ve nedenleri; olasılık, TL aralığı ve senaryolar gri "
         "**HARİTA**; 5 günde BIST100'e göre fark aralığı **ONAYLI**; risk ve boyut kartı (sermayenin %0,5'i, en çok %1, toplam açık "
         "risk %4, sektörde en çok 2, düşüş freni %10 / %15); testi geçmeyen kurallar Harita bölümünde.",
         "- Bütün ekranların altında: \"Bu bir yatırım tavsiyesi değildir.\" motor.karar() ve canlı karne değişmedi.", ""]
    dosya = KOK / f"RAPOR_{tarih:%Y%m%d}.md"
    dosya.write_text("\n".join(L), encoding="utf-8")
    return dosya


if __name__ == "__main__":
    print(yaz())
