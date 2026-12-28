"""KURUM motorunun CANLI defteri ve karnesi. Kurallar ilk kayıttan önce PLAN.md madde 48'e yazıldı.

Defter (kurum_defteri.csv): her akşam BIST 50 için hisse başına bir satır EKLER; satır silinmez, değiştirilmez.
Karne (olcum/sonuclar/kurum_karnesi.json): GÖZLEM planlarının R'si, UZAK DUR'un endekse göre farkı, olağan alanın tutma payı.
Kullanım: python -m olcum.kurum_defteri     Yatırım tavsiyesi değildir.
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from olcum.kurum_testi import SURE, sim

KOK = Path(__file__).resolve().parents[1]
DEFTER, KARNE = KOK / "kurum_defteri.csv", KOK / "olcum" / "sonuclar" / "kurum_karnesi.json"
SURUM, ENDEKS, MIN_N, MIN_HAFTA, TEMEL_GUN = "kurum-v2", "XU100.IS", 30, 8, 6
ALAN = ["kayit", "veri_gunu", "sembol", "fiyat", "etiket", "neden", "kod", "stop", "hedef1", "hedef2", "guc", "rejim", "alan_alt", "alan_ust", "surum"]


def satir(a: dict) -> dict:
    s = lambda v: "" if v is None else f"{float(v):.4f}"
    k, c = a["karar"], a["senaryo"]["cekilme"]
    p = c if c and c.get("calisti") else None
    b = a["bant"].get(20)
    return dict(kayit=f"{datetime.now():%Y-%m-%d %H:%M}", veri_gunu=f"{a['tarih']:%Y-%m-%d}", sembol=a["sembol"], fiyat=s(a["fiyat"]), etiket=k["etiket"], neden=k["neden"], kod=k["kod"] or "",
                stop=s(p and p["stop"]), hedef1=s(p and p["h1"]), hedef2=s(p and p["h2"]), guc=s(a["puan"]), rejim=a["rejim"]["kod"], alan_alt=s(b and b[0]), alan_ust=s(b and b[1]), surum=SURUM)


def oku(dosya: Path = DEFTER) -> list[dict]:
    if not Path(dosya).exists():
        return []
    with open(dosya, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def yaz(rows: list[dict], dosya: Path = DEFTER) -> int:
    var = {(r["veri_gunu"], r["sembol"], r["surum"]) for r in oku(dosya)}
    yeni = [r for r in rows if (r["veri_gunu"], r["sembol"], r["surum"]) not in var]
    if yeni:
        bas = not Path(dosya).exists()
        with open(dosya, "a", encoding="utf-8-sig" if bas else "utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=ALAN)
            if bas:
                w.writeheader()
            w.writerows(yeni)
    return len(yeni)


def _hukum(n: int, hafta: int, gecti: bool) -> str:
    return "karar verilmez" if n < MIN_N or hafta < MIN_HAFTA else "geçti" if gecti else "geçmedi"


def karne(veri: dict, dosya: Path = DEFTER, cikti: Path | None = KARNE) -> dict:
    """veri: {sembol: (ham, düzeltilmiş)}. Seviyeler plan gününün düzeltme oranıyla ölçeklenir (temettü, bedelsiz)."""
    rows = [r for r in oku(dosya) if r["surum"] == SURUM]
    e = veri[ENDEKS][1]["Close"]
    fark = lambda g0, g1: float(e.asof(g1) / e.asof(g0) - 1)
    islem, uzak, alan, bitis, gorulen, acik = [], [], [], {}, set(), 0
    for r in sorted(rows, key=lambda q: q["veri_gunu"]):
        if r["sembol"] not in veri:
            continue
        d, t = veri[r["sembol"]][1], pd.Timestamp(r["veri_gunu"])
        if t not in d.index:
            continue
        i, hafta = d.index.get_loc(t), f"{t.to_period('W')}"
        k = float(d["Close"].iloc[i]) / float(r["fiyat"])
        if r["stop"] and r["etiket"] in ("GÖZLEM", "AL") and bitis.get(r["sembol"], -1) < i:
            if i + 1 + SURE > len(d):
                acik += 1
                bitis[r["sembol"]] = len(d)
            else:
                o, h, l, c = (d[q].to_numpy(float) for q in ("Open", "High", "Low", "Close"))
                z = sim(o, h, l, c, np.ones(len(d)), i + 1, *(k * float(r[q]) for q in ("stop", "hedef1", "hedef2")))
                bitis[r["sembol"]] = i + SURE
                if z:
                    islem.append(dict(hafta=hafta, net=z[0], R=z[1], fark=z[0] - fark(t, d.index[i + SURE])))
        if (r["sembol"], hafta) in gorulen:
            continue
        gorulen.add((r["sembol"], hafta))
        if i + SURE < len(d):
            g = float(d["Close"].iloc[i + SURE] / d["Close"].iloc[i] - 1)
            uzak.append(dict(hafta=hafta, etiket=r["etiket"], getiri=g, fark=g - fark(t, d.index[i + SURE])))
            if r["alan_alt"]:
                alan.append(dict(hafta=hafta, ic=float(r["alan_alt"]) * k <= float(d["Close"].iloc[i + SURE]) <= float(r["alan_ust"]) * k))
    out: dict = dict(kayit=len(rows), ilk_gun=min((r["veri_gunu"] for r in rows), default=None), son_gun=max((r["veri_gunu"] for r in rows), default=None), acik=acik)
    R, H = [q["R"] for q in islem], len({q["hafta"] for q in islem})
    out["gozlem"] = dict(n=len(R), hafta=H, ort_R=float(np.mean(R)) if R else None, fark=float(np.mean([q["fark"] for q in islem])) if R else None)
    out["gozlem"]["hukum"] = _hukum(len(R), H, bool(R) and out["gozlem"]["ort_R"] > 0 and out["gozlem"]["fark"] > 0)
    u = pd.DataFrame(uzak, columns=["hafta", "etiket", "getiri", "fark"])
    u["evren"] = u["getiri"] - u.groupby("hafta")["getiri"].transform("mean")
    u = u[u["etiket"] == "UZAK DUR"]
    out["uzak"] = dict(n=len(u), hafta=int(u["hafta"].nunique()), fark=float(u["fark"].mean()) if len(u) else None, evren=float(u["evren"].mean()) if len(u) else None)
    out["uzak"]["hukum"] = _hukum(len(u), out["uzak"]["hafta"], bool(len(u)) and out["uzak"]["fark"] < 0 and out["uzak"]["evren"] < 0)
    pay = float(np.mean([q["ic"] for q in alan])) if alan else None
    out["alan"] = dict(n=len(alan), hafta=len({q["hafta"] for q in alan}), pay=pay)
    out["alan"]["hukum"] = _hukum(len(alan), out["alan"]["hafta"], pay is not None and .63 <= pay <= .73)
    out["guncelleme"] = f"{datetime.now():%Y-%m-%d %H:%M}"
    if cikti:
        Path(cikti).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def karne_oku(dosya: Path = KARNE) -> dict | None:
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def calis(veri: dict, dosya: Path = DEFTER, cikti: Path | None = KARNE, yazdir=print) -> dict | None:
    """veri: olcum.analist_defteri.taze_veri çıktısı. Taze veri yoksa hiçbir şey yazılmaz."""
    from kurum import canli, motor
    if ENDEKS not in veri or len(veri) < 21:
        yazdir("KURUM defteri yazılmadı: taze veri alınamadı.")
        return None
    from olcum.analist_defteri import eski_uyeler
    cikan = set(eski_uyeler())                                                 # endeksten çıkanlar yalnız karnede; listeye, güç sırasına ve yeni kayda girmez
    ham = {s: z[0] for s, z in veri.items() if s not in cikan}
    e = ham.pop(ENDEKS)
    dz = {s: z[1] for s, z in veri.items() if s != ENDEKS and s not in cikan}                      # göreli güç temettüsü düzeltilmiş fiyatla: sınavlardaki ve hisse sayfasındaki hesap
    guc, gen, rows, hepsi = canli.guc_puanlari(dz, e), canli.genislik(dz), [], []
    for s in sorted(ham):
        a = motor.analiz(ham[s], e, None, {"guc": guc.get(s)}, s, genislik=gen)
        if a["gecerli"]:
            rows.append(satir(a))
            hepsi.append(a)
    if cikti:                                                                  # Bugün sayfasının listesi; denemelerde (cikti=None) yazılmaz
        from kurum import liste
        liste.yaz(hepsi)
    yazdir(f"{yaz(rows, dosya)} KURUM kaydı eklendi -> {Path(dosya).name}")
    k = karne(veri, dosya, cikti)
    yazdir(f"KURUM karnesi: alım kuralı {k['gozlem']['n']} sonuç ({k['gozlem']['hukum']}), uzak dur {k['uzak']['n']} sonuç ({k['uzak']['hukum']}).")
    return k


def temel_tazele(yazdir=print) -> bool:
    """Temel veri TEMEL_GUN günden eskiyse yeniden toplar (Yahoo)."""
    from kurum import temel_veri as T
    try:
        yas = (date.today() - date.fromisoformat(json.loads(T.DOSYA.read_text(encoding="utf-8"))["tarih"])).days
    except (OSError, ValueError, KeyError):
        yas = 999
    if yas < TEMEL_GUN:
        return False
    T.main()
    T.main(abd=True)
    yazdir("Temel veri yenilendi.")
    return True


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from olcum.analist_defteri import taze_veri
    from olcum.gunluk_defter import _simdi
    calis(taze_veri(_simdi()))
