"""Analist yorumu planlarının (analist_yorum.plan) CANLI defteri ve karnesi. Kurallar ilk kayıttan önce PLAN.md madde 46'ya yazıldı.

Defter (analist_plan_defteri.csv): her akşam BIST 50 için hisse başına bir satır EKLER; satır silinmez, değiştirilmez.
Karne (olcum/sonuclar/analist_karnesi.json): hedef mi zarar kes mi önce geldi, R ve XU100'e göre fark.
Kullanım: python -m olcum.analist_defteri          (taze veri indir, kısa vade defteri + analist defteri + karneler)
Yatırım tavsiyesi değildir.
"""
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))
DEFTER = KOK / "analist_plan_defteri.csv"
KARNE = KOK / "olcum" / "sonuclar" / "analist_karnesi.json"
SURUM = "analist-v1"
ALAN = ["kayit", "veri_gunu", "sembol", "fiyat", "durum", "giris", "zarar_kes", "ilk_engel", "hedef", "oran", "karar", "piyasa", "surum"]
GECERLI, SURE, MIN_N, MIN_HAFTA = 10, 10, 30, 8
ENDEKS = "XU100.IS"


# ---------------------------------------------------------------- taze veri
def _cek(s):
    import yfinance as yf
    for _ in range(3):
        try:
            r = yf.Ticker(s).history(period="max", auto_adjust=False)
            r = r[r["Close"].notna()]
            if len(r):
                return _eksik_gun(r, s)
        except Exception:
            pass
    return None


def _eksik_gun(r, s):
    """Günlük tabloda son işlem günü yoksa anlık veriden tamamlar (Yahoo o günü bazen gece siler, ertesi gün geri koyar). Gün varsa dokunmaz."""
    try:
        from veri import bosluk_doldur
        return bosluk_doldur({s: r})[s]
    except Exception:
        return r


def eski_uyeler(simdi=None, dosyalar=None, gun=60) -> list[str]:
    """Son `gun` günde canlı defterlere yazılmış ama artık BIST 50'de olmayan hisseler. Yeni kayıt almazlar, açık kayıtları puanlanmaya devam eder; yoksa endeksten düşen (çoğu zaman zayıflayan) hisse
    karneden sessizce silinir ve sonuç olduğundan iyi görünür."""
    import analiz_motoru as M
    son = (pd.Timestamp(simdi) if simdi is not None else pd.Timestamp.now()).tz_localize(None) - pd.Timedelta(days=gun)
    kod, uye = set(), set(M.bist50())
    for f in dosyalar or (DEFTER, KOK / "kurum_defteri.csv", KOK / "kisa_vade_defteri.csv"):
        kod |= {r["sembol"] for r in oku(f) if r.get("sembol") and r.get("veri_gunu", "") >= f"{son:%Y-%m-%d}"}
    return sorted(kod - uye) if uye else []


def taze_veri(simdi, cek=_cek):
    """{sembol: (ham, düzeltilmiş)}: BIST 50 + XU100 (ve açık kaydı olan eski üyeler), kapanmamış mum atılmış. Son günü XU100 ile aynı olmayan hisse alınmaz."""
    import analiz_motoru as M
    from olcum.gunluk_defter import _kesinlesmemisi_at

    def al(s):
        r = cek(s)
        if r is None:
            return s, None
        r = _kesinlesmemisi_at(r, s, simdi)
        if r is None or not len(r):
            return s, None
        d = r[["Open", "High", "Low", "Close"]].mul(r["Adj Close"] / r["Close"], axis=0)
        d["Volume"] = r["Volume"]
        return s, (M.naif(r), M.naif(d.dropna()))
    with ThreadPoolExecutor(6) as p:
        v = {s: z for s, z in p.map(al, [ENDEKS] + M.bist50() + eski_uyeler(simdi)) if z is not None and len(z[1])}
    if ENDEKS not in v:
        return {}
    gun = v[ENDEKS][1].index[-1]
    return {s: z for s, z in v.items() if z[1].index[-1] == gun}


# ---------------------------------------------------------------- defter
def satir(a, ham):
    import analist_yorum as Y
    y = Y.olustur(a, ham)
    p = (y or {}).get("plan")
    s = lambda v: "" if v is None else f"{float(v):.4f}"
    p = p or {}
    return {"kayit": f"{datetime.now():%Y-%m-%d %H:%M}", "veri_gunu": f"{a.tarih:%Y-%m-%d}", "sembol": a.sembol, "fiyat": s(a.fiyat),
            "durum": "plan" if p else "plansiz" if y else "yorum_yok", "giris": s(p.get("giris")), "zarar_kes": s(p.get("stop")),
            "ilk_engel": s(p.get("ilk")), "hedef": s(p.get("hedef")), "oran": s(p.get("oran")), "karar": a.karar["giris"],
            "piyasa": a.piyasa.get("isik") or "", "surum": SURUM}


def oku(dosya=DEFTER):
    if not Path(dosya).exists():
        return []
    with open(dosya, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def yaz(rows, dosya=DEFTER):
    var = {(r["veri_gunu"], r["sembol"], r["surum"]) for r in oku(dosya)}
    yeni = [r for r in rows if (r["veri_gunu"], r["sembol"], r["surum"]) not in var]
    if yeni:
        bas = not Path(dosya).exists()
        with open(dosya, "a", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=ALAN)
            if bas:
                w.writeheader()
            w.writerows(yeni)
    return len(yeni)


# ---------------------------------------------------------------- sonuç
def sonuc(r, d, e=None):
    """Bir planın sonucu. d: düzeltilmiş günlük veri, e: XU100. durum: bekliyor | girilmedi | gecersiz | acik | hedef | zarar_kes | sure."""
    from olcum.maliyet import net_getiri
    t0 = pd.Timestamp(r["veri_gunu"])
    if t0 not in d.index:
        return {"durum": "veri_yok"}
    i0 = d.index.get_loc(t0) + 1
    olcek = float(d["Close"].iloc[i0 - 1]) / float(r["fiyat"])          # sonradan gelen temettü / bedelsiz düzeltmesi
    g, zk, hd = (float(r[k]) * olcek for k in ("giris", "zarar_kes", "hedef"))
    o, h, l, c = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))
    n = len(d)
    i = next((t for t in range(i0, min(i0 + GECERLI, n)) if l[t] <= g), None)
    if i is None:
        bitti = n - i0 >= GECERLI
        return {"durum": "girilmedi" if bitti else "bekliyor", "bitis": d.index[i0 + GECERLI - 1] if bitti else None}
    giris = min(o[i], g)
    if giris <= zk:
        return {"durum": "gecersiz", "bitis": d.index[i]}
    son = i + SURE - 1
    for j in range(i, min(son + 1, n)):
        if l[j] <= zk:
            durum, cikis = "zarar_kes", (zk if j == i else min(o[j], zk))
            break
        if j > i and h[j] >= hd:
            durum, cikis = "hedef", max(o[j], hd)
            break
    else:
        if son >= n:
            return {"durum": "acik", "giris_gunu": d.index[i], "bitis": None}
        j, durum, cikis = son, "sure", c[son]
    net = float(net_getiri(giris, cikis))
    out = {"durum": durum, "giris_gunu": d.index[i], "bitis": d.index[j], "net": net, "R": net / ((giris - zk) / giris), "fark": None}
    if e is not None and d.index[i] in e.index and d.index[j] in e.index:
        k = e.index.get_loc(d.index[i])
        if k > 0:                                                       # endeks: giriş gününden önceki kapanıştan çıkış gününe
            out["fark"] = net - (float(e["Close"].loc[d.index[j]]) / float(e["Close"].iloc[k - 1]) - 1)
    return out


def karne_hesapla(rows, veri, endeks):
    """Bağımsız sayım: aynı hissede önceki plan bitmeden verilen plan 'cakisan' sayılır, sonuçlara katılmaz."""
    say, biten = {}, []
    planlar = sorted((r for r in rows if r["durum"] == "plan" and r["surum"] == SURUM), key=lambda r: (r["sembol"], r["veri_gunu"]))
    mesgul, kim = None, None
    for r in planlar:
        if r["sembol"] != kim:
            kim, mesgul = r["sembol"], None
        if mesgul is not None and pd.Timestamp(r["veri_gunu"]) < mesgul:
            say["cakisan"] = say.get("cakisan", 0) + 1
            continue
        d = veri.get(r["sembol"])
        z = sonuc(r, d, endeks) if d is not None else {"durum": "veri_yok"}
        say[z["durum"]] = say.get(z["durum"], 0) + 1
        if z["durum"] != "veri_yok":
            mesgul = z.get("bitis") or pd.Timestamp.max
        if "R" in z:
            biten.append(z)
    R = np.array([z["R"] for z in biten])
    F = np.array([z["fark"] for z in biten if z["fark"] is not None])
    hafta = len({z["giris_gunu"].to_period("W") for z in biten})
    out = {"surum": SURUM, "kayit": len(rows), "plan": len(planlar), "ilk_gun": min((r["veri_gunu"] for r in rows), default=None),
           "son_gun": max((r["veri_gunu"] for r in rows), default=None), "sayim": say, "sonuclanan": len(biten), "hafta": hafta,
           "ort_R": round(float(R.mean()), 3) if len(R) else None, "ort_fark": round(float(F.mean()), 4) if len(F) else None}
    yeter = len(biten) >= MIN_N and hafta >= MIN_HAFTA
    out["hukum"] = None if not yeter else "gecti" if out["ort_R"] > 0 and (out["ort_fark"] or 0) > 0 else "avantaj_yok"
    x = lambda k: say.get(k, 0)
    if not rows:
        m = "Canlı defter henüz boş."
    else:
        m = (f"Canlı defter ({pd.Timestamp(out['ilk_gun']):%d.%m.%Y} gününden beri): {len(planlar)} plan yazıldı, {len(biten)} sonuçlandı"
             f" ({x('hedef')} hedef, {x('zarar_kes')} zarar kes, {x('sure')} süre doldu); {x('acik')} açık, {x('bekliyor')} girişi bekliyor, "
             f"{x('girilmedi')} girilmedi")
        if len(R):
            m += (f". Ortalama {out['ort_R']:+.2f} R" + (f", XU100'e göre %{100 * out['ort_fark']:+.2f}" if len(F) else "")).replace(".", ",").replace(",", ".", 1)
        m += {None: f". Karar için en az {MIN_N} sonuç ve {MIN_HAFTA} ayrı hafta gerekir.", "gecti": ". Şimdilik ön kayıttaki şartı geçiyor (gözlem).",
              "avantaj_yok": ". Şart tutmadı: avantaj yok."}[out["hukum"]]
    out["metin"] = m
    return out


def karne_oku(dosya=KARNE):
    try:
        return json.loads(Path(dosya).read_text(encoding="utf-8"))
    except Exception:
        return None


def calis(veri, dosya=DEFTER, cikti=KARNE, yazdir=print):
    """veri: taze_veri çıktısı. Bugünün planlarını yazar, karneyi günceller."""
    import analiz_motoru as M
    if ENDEKS not in veri:
        yazdir("Analist defteri yazılmadı: taze veri alınamadı.")
        return None
    e = veri[ENDEKS][1]
    ev, cikan = {s: z[1] for s, z in veri.items() if s != ENDEKS}, set(eski_uyeler())
    rows = []
    for s in sorted(set(ev) - cikan):
        try:
            a = M.analiz_et(s, ev[s], e, ev, benzer=False)
            if a is not None:
                rows.append(satir(a, veri[s][0]))
        except Exception as ex:
            yazdir(f"Analist defteri {s} atlandı ({type(ex).__name__}: {str(ex)[:80]}).")
    n = yaz(rows, dosya)
    k = karne_hesapla(oku(dosya), ev, e)
    k["guncelleme"] = f"{datetime.now():%Y-%m-%d %H:%M}"
    Path(cikti).write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
    yazdir(f"Analist defteri ({SURUM}): {n} yeni satır, veri günü {e.index[-1]:%d.%m.%Y}. {k['metin']}")
    return k


def aksam(simdi, yazdir=print):
    """Akşam adımı: tek indirme, iki defter. Biri hata verirse öteki yine çalışır."""
    veri = taze_veri(simdi)
    try:
        from olcum import kisa_vade_defteri as KVD
        KVD.main([], veri={s: z[1] for s, z in veri.items()})
    except Exception as ex:
        yazdir(f"Kısa vade defteri yazılamadı: {ex}")
    try:                                                      # KURUM motorunun defteri (PLAN.md 48) aynı indirmeyi kullanır
        from olcum import kurum_defteri as KD
        KD.calis(veri, yazdir=yazdir)
        KD.temel_tazele(yazdir)
    except Exception as ex:
        yazdir(f"KURUM defteri yazılamadı: {ex}")
    k = calis(veri, yazdir=yazdir)
    try:                                                      # 26.12.2026: enflasyon, bilanço listesi ve ABD listesi (bilanco/); en sonda, defterleri bekletmesin
        from bilanco import tazele as BT
        BT.aksam(yazdir)
    except Exception as ex:
        yazdir(f"Temel liste yenilenemedi: {ex}")
    return k


if __name__ == "__main__":
    from olcum.gunluk_defter import _simdi
    aksam(_simdi())
