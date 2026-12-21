"""Kısa vade planlarının CANLI defteri ve karnesi (tepki_motoru). Geçmiş test (olcum/tepki_testi.py) avantaj göstermedi; asıl kanıt
bundan sonraki gerçek günlerden gelecek.

Defter (kisa_vade_defteri.csv): her akşam BIST 50 için o günkü kısa vade planlarını EKLER (veri_gunu + sembol + kod bir kez).
Satır silinmez, değiştirilmez; defter yalnız o gün bilineni tutar.
Karne (olcum/sonuclar/kisa_vade_karnesi.json): defterdeki her plan için sonraki günlere bakılır:
  - plan en çok 10 işlem günü geçerli; tetik: kapanış girişin üstünde ve hacim 20 günlük ortalamanın ≥1,2 katı;
    tepki: bölgeye değip bölgenin üstünde yeşil kapanış. Giriş ertesi gün açılışı.
  - çıkış: zarar kes, hedef (tepki: hedef1, tetik: hedef2) ya da 10 gün; maliyet dahil, R cinsinden (olcum/tepki_testi._sim).
Kullanım: python -m olcum.kisa_vade_defteri          (defter + karne)
          python -m olcum.kisa_vade_defteri --karne  (yalnız karne)
Yatırım tavsiyesi değildir.
"""
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
DEFTER = KOK / "kisa_vade_defteri.csv"
KARNE = KOK / "olcum" / "sonuclar" / "kisa_vade_karnesi.json"
ALAN = ["kayit", "veri_gunu", "sembol", "fiyat", "kod", "giris", "zarar_kes", "hedef1", "hedef2", "uygun", "etiket",
        "bolge_alt", "bolge_ust", "piyasa", "guc", "motor"]
MOTOR = "tepki_motoru v2 (21.12.2026)"           # v2: üst üste binen bantlar birleşik, hedefler sıralı
GECERLI, SURE = 10, 10


def _var(dosya):
    if not Path(dosya).exists():
        return set()
    with open(dosya, encoding="utf-8-sig", newline="") as fh:
        return {(r["veri_gunu"], r["sembol"], r["kod"]) for r in csv.DictReader(fh)}


def satirlar(a):
    s = lambda v: "" if v is None else f"{float(v):.4f}"
    out = []
    for p in (a.kisa_vade or {}).get("planlar", []):
        b = p.get("bolge") or {}
        out.append({"kayit": f"{datetime.now():%Y-%m-%d %H:%M}", "veri_gunu": f"{a.tarih:%Y-%m-%d}", "sembol": a.sembol,
                    "fiyat": s(a.fiyat), "kod": p["kod"], "giris": s(p["giris"]), "zarar_kes": s(p["zarar_kes"]),
                    "hedef1": s(p["hedef1"]), "hedef2": s(p["hedef2"]), "uygun": int(bool(p["uygun"])), "etiket": p["etiket"],
                    "bolge_alt": s(b.get("alt")), "bolge_ust": s(b.get("ust")), "piyasa": a.piyasa.get("isik") or "",
                    "guc": s(a.guc.get("puan")), "motor": MOTOR})
    return out


def yaz(rows, dosya=DEFTER):
    var = _var(dosya)
    yeni = [r for r in rows if (r["veri_gunu"], r["sembol"], r["kod"]) not in var]
    if not yeni:
        return 0
    bas = not Path(dosya).exists()
    with open(dosya, "a", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=ALAN)
        if bas:
            w.writeheader()
        w.writerows(yeni)
    return len(yeni)


def sonuc(r, d):
    """Bir defter satırının sonucu: {'durum': bekliyor|tetiklenmedi|sonuclandi|acik, 'R': ...}. d: o hissenin günlük verisi."""
    from olcum.tepki_testi import _sim
    t0 = pd.Timestamp(r["veri_gunu"])
    idx = d.index
    i0 = idx.searchsorted(t0, side="right")                   # planın ertesi günü
    o, h, l, c, v = (d[k].astype(float).values for k in ("Open", "High", "Low", "Close", "Volume"))
    vo = pd.Series(v).shift(1).rolling(20).mean().values
    g, zk = float(r["giris"]), float(r["zarar_kes"])
    hedef = float(r["hedef1"] if r["kod"] == "tepki" else r["hedef2"])
    ust = float(r["bolge_ust"]) if r["bolge_ust"] else g
    for t in range(i0, min(i0 + GECERLI, len(d))):
        if r["kod"] == "tepki":
            ok = l[t] <= ust and c[t] > ust and c[t] > o[t]
        else:
            ok = c[t] > g and vo[t] > 0 and v[t] >= 1.2 * vo[t]
        if ok:
            if t + 1 >= len(d):
                return {"durum": "acik", "tetik_gunu": f"{idx[t]:%Y-%m-%d}"}
            if len(d) - (t + 1) < SURE and not (l[t + 1:] <= zk).any() and not (h[t + 1:] >= hedef).any():
                return {"durum": "acik", "tetik_gunu": f"{idx[t]:%Y-%m-%d}"}
            R = _sim(o, h, l, c, t + 1, zk, hedef)
            return {"durum": "sonuclandi" if R is not None else "gecersiz", "tetik_gunu": f"{idx[t]:%Y-%m-%d}", "R": R}
    return {"durum": "bekliyor" if len(d) - i0 < GECERLI else "tetiklenmedi"}


def karne(dosya=DEFTER, yukle=None, cikti=KARNE):
    import analiz_motoru as AM
    yukle = yukle or (lambda s: AM.naif(AM.onbellek_yukle(s)))
    if not Path(dosya).exists():
        ozet = {"kayit": 0, "metin": "Canlı defter henüz boş: ilk kayıt akşam görevinde yazılır."}
    else:
        with open(dosya, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        veri, sonuclar = {}, []
        for r in rows:
            if r["sembol"] not in veri:
                veri[r["sembol"]] = yukle(r["sembol"])
            d = veri[r["sembol"]]
            sonuclar.append(dict(r, **(sonuc(r, d) if d is not None else {"durum": "veri_yok"})))
        biten = [s for s in sonuclar if s["durum"] == "sonuclandi"]
        R = np.array([s["R"] for s in biten]) if biten else np.array([])
        kodlar = {k: {"n": int(sum(s["kod"] == k for s in biten)),
                      "ort_R": round(float(np.mean([s["R"] for s in biten if s["kod"] == k])), 3) if any(s["kod"] == k for s in biten) else None}
                  for k in ("tepki", "tetik")}
        ozet = {"kayit": len(rows), "ilk_gun": min(r["veri_gunu"] for r in rows), "son_gun": max(r["veri_gunu"] for r in rows),
                "sonuclandi": len(biten), "acik": sum(s["durum"] == "acik" for s in sonuclar),
                "bekliyor": sum(s["durum"] == "bekliyor" for s in sonuclar),
                "tetiklenmedi": sum(s["durum"] == "tetiklenmedi" for s in sonuclar),
                "ort_R": round(float(R.mean()), 3) if len(R) else None, "isabet": round(float((R > 0).mean()), 3) if len(R) else None,
                "kodlar": kodlar}
        ozet["metin"] = (f"Canlı defter ({ozet['ilk_gun']}'den beri): {ozet['kayit']} plan; {ozet['sonuclandi']} sonuçlandı"
                         + (f", ortalama {ozet['ort_R']:+.2f} R, kazanan %{ozet['isabet'] * 100:.0f}" if len(R) else "")
                         + f"; {ozet['acik']} açık, {ozet['bekliyor']} şart bekliyor, {ozet['tetiklenmedi']} tetiklenmedi."
                         + (" En az 30 sonuç olmadan karar verilmez." if len(R) < 30 else ""))
    ozet["guncelleme"] = f"{datetime.now():%Y-%m-%d %H:%M}"
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    Path(cikti).write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    return ozet


def karne_oku(dosya=KARNE):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def main(argv=None, veri=None):
    """veri: {sembol: düzeltilmiş günlük veri} (akşam görevi taze veriyi verir). Verilmezse arşiv okunur; arşiv eskiyse kayıt da eski kalır."""
    argv = sys.argv[1:] if argv is None else argv
    if veri is not None and "XU100.IS" not in veri:
        print("Kısa vade defteri yazılmadı: taze veri alınamadı.")
        return
    if "--karne" not in argv:
        import analiz_motoru as AM
        ev = AM.evren_yukle() if veri is None else {s: d for s, d in veri.items() if s != "XU100.IS"}
        e = AM.onbellek_yukle("XU100.IS") if veri is None else veri["XU100.IS"]
        rows = []
        for s in sorted(set(AM.bist50()) & set(ev)):
            a = AM.analiz_et(s, ev[s], e, ev, benzer=False)
            if a is not None:
                rows += satirlar(a)
        print(f"{yaz(rows)} kısa vade planı eklendi -> {DEFTER.name}")
    print(karne(yukle=None if veri is None else veri.get)["metin"])


if __name__ == "__main__":
    main()
