"""Karne [8]: sayılar ve hisse kodları çıkarılınca iki hisse arasında aynı cümle oranı (%20'nin altında olmalı)."""
import itertools
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def iskelet(c):
    c = re.sub(r"[%+\-]?\d[\d.,]*", "#", c)
    c = re.sub(r"\b[A-ZÇĞİÖŞÜ]{4,6}\b(?=\s|:|$)", "KOD", c)
    return c.strip()


def oran(analizler):
    """Her hisse çifti için ortak iskelet cümle sayısı / cümle sayısı; ortalama."""
    ç = []
    for a, b in itertools.combinations(analizler, 2):
        sa, sb = [iskelet(x) for x in a.anlatim], {iskelet(x) for x in b.anlatim}
        ç.append(sum(1 for x in sa if x in sb) / max(len(sa), 1))
    return sum(ç) / len(ç) if ç else 0.0


def main(tarih=None):
    import analiz_motoru as AM
    from olcum.evren import BIST
    ev = AM.evren_yukle(canli=False)
    e = AM.onbellek_yukle("XU100.IS", canli=False)
    tarihler = [tarih] if tarih else ["2026-03-31", "2026-06-30", "2026-09-30", "2026-11-27"]
    sonuc = {}
    for t in tarihler:
        an = [AM.analiz_et(s, ev[s], e, ev, tarih=t, benzer=True) for s in BIST if s in ev]
        an = [a for a in an if a]
        sonuc[t] = oran(an)
        print(t, len(an), f"aynı cümle oranı %{sonuc[t] * 100:.1f}")
    return sonuc


if __name__ == "__main__":
    main()
