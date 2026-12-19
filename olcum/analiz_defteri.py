"""Analiz motorunun ayrı canlı defteri (SARTNAME 7 [10]).

Her çalıştırmada BIST 50 (+ ölçüm evreni) için son kapanmış günün kararını analiz_defteri.csv'ye EKLER. Aynı (veri_gunu,
sembol) satırı varsa yazmaz; satır silmez, değiştirmez. Sonuç (5/20 gün sonra XU100'e göre) ayrı sütunlarda değil, ileride
ayrı bir karne betiğiyle hesaplanır: defter yalnız o gün bilineni tutar.

Kullanım: python -m olcum.analiz_defteri
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
DEFTER = KOK / "analiz_defteri.csv"
ALAN = ["kayit", "veri_gunu", "sembol", "fiyat", "hisse", "guc", "giris", "kurulum", "beklenen", "giris_fiyat",
        "zarar_kes", "hedef", "ro", "iptal_kisa", "iptal_uzun", "yon_gunluk", "yon_haftalik", "piyasa", "motor"]
MOTOR_SURUM = "analiz_motoru v2 (19.12.2026)"


def _var_olanlar(dosya):
    if not Path(dosya).exists():
        return set()
    with open(dosya, encoding="utf-8-sig", newline="") as fh:
        return {(r["veri_gunu"], r["sembol"]) for r in csv.DictReader(fh)}


def satir(a):
    k, r = a.karar, a.risk
    s = lambda v: "" if v is None else f"{float(v):.4f}"
    return {"kayit": f"{datetime.now():%Y-%m-%d %H:%M}", "veri_gunu": f"{a.tarih:%Y-%m-%d}", "sembol": a.sembol,
            "fiyat": s(a.fiyat), "hisse": k["hisse"], "guc": s(a.guc.get("puan")), "giris": k["giris"],
            "kurulum": a.kurulum["tur"], "beklenen": s(k.get("beklenen_fiyat")), "giris_fiyat": s(r["giris"]),
            "zarar_kes": s(r["zarar_kes"]), "hedef": s(r["hedef"]), "ro": s(r["ro"]), "iptal_kisa": s(k["iptal_kisa"]),
            "iptal_uzun": s(k["iptal_uzun"]), "yon_gunluk": a.yapi["gunluk"]["yon"] or "",
            "yon_haftalik": a.yapi["haftalik"]["yon"] or "", "piyasa": a.piyasa.get("isik") or "", "motor": MOTOR_SURUM}


def yaz(satirlar, dosya=DEFTER):
    var = _var_olanlar(dosya)
    yeni = [r for r in satirlar if (r["veri_gunu"], r["sembol"]) not in var]
    if not yeni:
        return 0
    bas = not Path(dosya).exists()
    with open(dosya, "a", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=ALAN)
        if bas:
            w.writeheader()
        w.writerows(yeni)
    return len(yeni)


def main():
    import analiz_motoru as AM
    ev = AM.evren_yukle()
    e = AM.onbellek_yukle("XU100.IS")
    rows = []
    for s in sorted(set(AM.bist50()) & set(ev)):
        a = AM.analiz_et(s, ev[s], e, ev, benzer=False)
        if a is not None:
            rows.append(satir(a))
    n = yaz(rows)
    print(f"{n} satır eklendi ({len(rows)} analiz) -> {DEFTER.name}")


if __name__ == "__main__":
    main()
