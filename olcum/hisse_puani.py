"""BIST 50'nin her hissesi için "bu okumaya ne kadar güvenilir?" karnesi. Karar, alım yeri ya da ihtimal ÜRETMEZ; uygulama bunu okumaz.

python -m olcum.hisse_puani [fiyat.pkl]     çıktı: olcum/RAPOR_49_HISSE_PUANI.md

Puan (100), eşikleri bakmadan önce yazıldı, hiçbiri kazanç ölçmez:
  hesap 30   göstergeler ham mumdan ayrı hesapla aynı (15), grafikteki mumlar ham veriyle aynı (15)
  veri 15    motorun kendi veri notu: iyi 15, orta 8, zayıf 0
  metin 20   ham fiyatla uyuşmayan cümle ve kalan tutarlılık maddesi yok
  harita 20  iki yanda da 2,5 günlük oynama içinde sınanmış (yeni uç olmayan) bölge: yan başına 10
  uyum 15    beş kanıt ailesinin aynı yönü göstermesi: 15 x |uyum| / 100
Ayrıca "yön sözü geçmişte": 20 günde bir, ana yön aşağı / yukarı denince sonraki 20 günde endekse göre o yöne gitme payı. Hisse başına örnek azdır; puana girmez.
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

RAPOR = Path(__file__).with_name("RAPOR_49_HISSE_PUANI.md")
UFUK = 20
_V: tuple = ()


def _kur(yol: str) -> None:
    global _V
    from kurum import canli
    d = pd.read_pickle(yol)
    v = {s: d[s].dropna(subset=["Close"]) for s in d.columns.get_level_values(0).unique()}
    e = v.pop("XU100.IS")
    dz = {s: canli.duzeltilmis(x) for s, x in v.items()}
    _V = v, e, dz, canli.guc_puanlari(dz, e), canli.genislik(dz)


def _gosterge_farki(a: dict) -> float:
    """Motorun yazdığı değerler ile kapanışlardan ayrıca kurulanların en büyük göreli farkı."""
    c, o = a["x"]["Close"], a["okuma"]["ort"]
    q = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    f, m, s = c.diff(), c.tail(20).mean(), c.tail(20).std(ddof=0)
    u, d = (z.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1] for z in (f.clip(lower=0), -f.clip(upper=0)))
    fark = [o[f"S{n}"] / c.tail(n).mean() - 1 for n in (20, 50, 100, 200)] + [o["BBU"] / (m + 2 * s) - 1, o["BBL"] / (m - 2 * s) - 1, (a["momentum"]["rsi"] - (100 - 100 / (1 + u / d))) / 100,
            (a["momentum"]["macd"] - q.iloc[-1]) / c.iloc[-1]]
    return float(max(map(abs, fark)))


def _yon_payi(x: pd.DataFrame, e: pd.DataFrame) -> tuple[int, int]:
    """(tutan, deneme): birbirine binmeyen 20 günlük pencerelerde yön sözü endekse göre tuttu mu?"""
    c = x["Close"]
    s50, s200, b = c.rolling(50).mean(), c.rolling(200).mean(), e["Close"].reindex(c.index).ffill()
    n = t = 0
    for i in range(200, len(c) - UFUK, UFUK):
        yon = 1 if c.iloc[i] > s200.iloc[i] and s50.iloc[i] > s200.iloc[i] else -1 if c.iloc[i] <= s200.iloc[i] and s50.iloc[i] <= s200.iloc[i] else 0
        if yon:
            n += 1
            t += (c.iloc[i + UFUK] / c.iloc[i] - b.iloc[i + UFUK] / b.iloc[i]) * yon > 0
    return t, n


def puanla(s: str) -> dict:
    from kurum import anlatim, canli, grafik, islem_plani, kilit, kutu, motor, saglama, sorular, yorum
    v, e, dz, guc, gen = _V
    a = motor.analiz(v[s], e, None, {"guc": guc.get(s)}, s, sektor_kapanis=canli.sektor_kapanis(s, dz), genislik=gen)
    if not a["gecerli"]:
        return dict(kod=s[:-3], karar="VERİ YETERSİZ", puan=0)
    for m in (yorum.kisa, yorum.oz, yorum.ayrinti, anlatim.anlat, anlatim.oz, kilit.satirlar, kutu.satirlar, sorular.cevaplar, islem_plani.adimlar):
        m(a)
    g, x = grafik.veri(a), a["x"]
    n = len(g["c"])
    cizim = max(float(np.nanmax(np.abs(np.array(g[k], float) / x[u].tail(n).to_numpy(float) - 1))) for k, u in (("o", "Open"), ("h", "High"), ("l", "Low"), ("c", "Close")))
    hata = len(a.get("cumle_hatasi", [])) + sum(not q["tamam"] for q in saglama.kontrol(a))
    yan = [any(b["atr_uzaklik"] <= 2.5 and b["gelis"] and not b["yeni"] and not b["eski"] for b in a["seviyeler"][q]) for q in ("destek", "direnc")]
    p = dict(hesap=15 * (_gosterge_farki(a) < 1e-4) + 15 * (cizim < 1e-3), veri={"iyi": 15, "orta": 8}.get(a["veri"]["kalite"], 0), metin=max(0, 20 - 10 * hata), harita=10 * sum(yan), uyum=round(.15 * abs(a["kanit"]["uyum"])))
    t, k = _yon_payi(dz[s], e)
    not_ = [m for m, var in (("altta sınanmış yakın destek yok", not yan[0]), ("üstte sınanmış yakın direnç yok", not yan[1]), ("göstergeler çelişiyor", abs(a["kanit"]["uyum"]) < 25), ("veri notu var", a["veri"]["kalite"] != "iyi")) if var]
    return dict(kod=s[:-3], karar=a["karar"]["etiket"], puan=sum(p.values()), **p, tutan=t, deneme=k, not_="; ".join(not_) or "—", gun=f"{a['tarih']:%d.%m.%Y}")


def main() -> None:
    from analiz_motoru import bist50
    if len(sys.argv) > 1:
        yol = sys.argv[1]
    else:
        import tempfile

        import yfinance as yf
        yol = str(Path(tempfile.gettempdir()) / "hisse_puani.pkl")
        yf.download(bist50() + ["XU100.IS"], period="5y", auto_adjust=False, group_by="ticker", threads=True, progress=False).to_pickle(yol)
    _kur(yol)
    with ProcessPoolExecutor(8, initializer=_kur, initargs=(yol,)) as h:
        r = sorted(h.map(puanla, list(_V[0])), key=lambda q: (-q["puan"], q["kod"]))
    ort = lambda k: sum(q[k] for q in r) / len(r)
    t, n = sum(q["tutan"] for q in r), sum(q["deneme"] for q in r)
    sig = 100 * np.sqrt(.25 / (n / len(r)))
    pay = [100 * q["tutan"] / q["deneme"] for q in r if q["deneme"]]
    m = [f"# RAPOR 49 — BIST 50 okuma karnesi ({r[0]['gun']} kapanışı)", "", "Bu puan **okumanın temizliğini** ölçer: hesap doğru mu, veri sağlam mı, yazı tutarlı mı, haritada yer var mı, göstergeler aynı şeyi mi söylüyor.",
         "Hissenin yükseleceğini ya da planın kazandıracağını ÖLÇMEZ. Yatırım tavsiyesi değildir.", "",
         f"Ortalama {ort('puan'):.0f}/100 (hesap {ort('hesap'):.0f}/30, veri {ort('veri'):.0f}/15, metin {ort('metin'):.0f}/20, harita {ort('harita'):.0f}/20, uyum {ort('uyum'):.0f}/15).", "",
         f"Yön sözü geçmişte: {len(r)} hissede {n} denemenin {t} tanesinde (%{100 * t / n:.0f}) sonraki {UFUK} günde endekse göre söylenen yöne gidildi; yazı tura %50. Hisse başına yaklaşık {n / len(r):.0f} deneme var, yalnız şansla bile sonuç "
         f"%{50 - 2 * sig:.0f}–%{50 + 2 * sig:.0f} arasında gezer (görülen: %{min(pay):.0f}–%{max(pay):.0f}). Bu yüzden tek hissenin payına bakıp \"bu hissede motor iyi çalışıyor\" denmez.", "",
         "| Hisse | Karar | Puan | Hesap /30 | Veri /15 | Metin /20 | Harita /20 | Uyum /15 | Yön sözü tuttu | Zayıf yanı |", "|---|---|---|---|---|---|---|---|---|---|"]
    m += [f"| {q['kod']} | {q['karar']} | **{q['puan']}** | {q['hesap']} | {q['veri']} | {q['metin']} | {q['harita']} | {q['uyum']} | {q['tutan']}/{q['deneme']} | {q['not_']} |" for q in r]
    RAPOR.write_text("\n".join(m) + "\n", encoding="utf-8")
    print("\n".join(m))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
