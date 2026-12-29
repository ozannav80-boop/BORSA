"""Hisse sayfasını kullanıcının gördüğü gibi okur: tekrar, fazla söz, eksik bölüm ve bölümler arası çelişki arar (29.12.2026, kullanıcı isteği: "aynı kelimeler her yerde, tarama yap").

python -m olcum.sayfa_tarama            BIST 50, büyük ABD hisseleri, altın, emtia, kripto, döviz, endeks (güncel veri)
python -m olcum.sayfa_tarama --gecmis   ayrıca BIST 50'nin 6 geçmiş günü ve son günün seans içi hali
kurum_tarama tek tek cümleleri ham fiyatla sınar; bu dosya bütün sayfaya bakar.
"""
from __future__ import annotations

import collections
import re
import sys

from kurum import kutu, pazar
from kurum.bicim import f

EN_COK_KELIME = 600                                                              # sayfadaki sözler (tablo ve grafik hariç); 29.12.2026'da ortalama 680 idi
BASLIK = ("##### Senaryolar", "##### Plan", "##### Destek ve direnç")
BOL = re.compile(r"(?<=[.!?;:])\s+|\n+|\s{2,}")
OTEKI = ("AAPL", "NVDA", "MSFT", "AMZN", "TSLA", "JPM", "KO", "XOM", "GC=F", "SI=F", "BZ=F", "NG=F", "BTC-USD", "ETH-USD", "USDTRY=X", "EURUSD=X", "XU100.IS", "^GSPC")


def _ekran(anahtar: str) -> None:
    import streamlit as st

    from kurum import ekran as E
    from olcum import sayfa_tarama as S
    E._saatlik = lambda s: None
    E._bilanco_gunu = E._temettu_gunu = lambda *k: None
    h, e, a = S.VERI[anahtar]
    asil = E._analiz
    try:
        E._analiz = lambda *k, **kw: a                                            # liste.coz ile aynı nesne: göreli güç ve genişlik de içinde
        E.teknik_ekrani(anahtar, h, e, {})
    finally:
        E._analiz = asil
    st.session_state["_bitti"] = True


VERI: dict = {}


def sayfa(sembol: str, gunluk, endeks, a: dict) -> list[str]:
    """Ekrandaki sözler. Sayfanın kendi kodu çalışır; ayrı bir kopya yazılmaz."""
    from streamlit.testing.v1 import AppTest
    VERI[sembol] = (gunluk, endeks, a)
    at = AppTest.from_function(_ekran, args=(sembol,), default_timeout=120).run()
    if at.exception:
        raise RuntimeError(at.exception[0].value)
    out: list[str] = []

    def gez(b):
        for k in sorted(getattr(b, "children", {})):
            c = b.children[k]
            if hasattr(c, "children"):
                gez(c)
            elif c.type in ("markdown", "caption", "info", "warning", "error"):
                out.append(str(c.value))
    gez(at.main)
    return out


def kelime(m: str) -> int:
    return len([w for w in re.sub(r":[a-z-]+\[|:material/\w+:|[*#\]]", " ", m).split() if any(c.isalnum() for c in w)])


def denetle(a: dict, m: list[str]) -> list[str]:
    """Sayfanın sorunları (boş olmalı)."""
    t, out = "\n".join(m), []
    ekle = lambda k, s: out.append(s) if k else None
    ekle(t.count("Yatırım tavsiyesi değildir") != 1, f"uyarı {t.count('Yatırım tavsiyesi değildir')} kez yazıyor")
    if not a["gecerli"]:
        return out
    pazar.ayarla(a)
    ekle(kelime(t) > EN_COK_KELIME, f"sayfa uzun: {kelime(t)} kelime")
    say = collections.Counter(q for z in BOL.split(re.sub(r"\*\*|:[a-z-]+\[|\]|^- ", "", t)) if len((q := z.strip(" -.;:").lower()).split()) >= 5 and " riske " not in q and "stopta kayıp" not in q)      # iki planın oranı ya da kaybı aynı çıkabilir
    out += [f"aynı söz {n} kez: {q[:90]}" for q, n in say.items() if n > 1]
    ekle(re.search(r"\bNone\b|\bnan\b|\{|\}|  \.|\.\.(?!\.)|,,", t), "bozuk söz")
    out += [f"bölüm yok: {b}" for b in BASLIK if b not in t]
    ekle("cümle ham fiyatla uyuşmadığı" in t or a.get("cumle_hatasi"), f"ham fiyatla uyuşmayan cümle {a.get('cumle_hatasi')}")
    ekle("Tutarlılık kontrolü kaldı" in t, "tutarlılık kontrolü kaldı")
    # bölümler arası: aynı şey iki yerde yazıyorsa aynı olmalı
    n, k = a["anlam"], a["karar"]
    plan, uzak = [p for p, _ in kutu.plan_kartlari(a)], k["karar"] == "UZAK DUR"
    ekle(uzak and plan, "UZAK DUR ama plan yazıyor")
    ekle(bool(plan) == ("**Alım:** şu an yok" in t), "Plan kutusu ile planlar uyuşmuyor")
    ekle("Trade planı" in t and not plan, "kartta trade planı var, Plan bölümünde yok")
    ekle(plan and "Trade planı" not in t, "Plan var, kart söylemiyor")
    ekle(re.search(r"(kazanç yeri|kazancı).*(dar|yok)", k["neden"]) and any(p["yakin"] for p in plan) and "bu fiyattan" not in k["neden"], "başlık yer yok diyor, Plan var")
    for ad, kalip, deger in (("kırılım yeri", r"kırılım yeri ([\d.,]*\d)", n["kilit"]["ust"] and n["kilit"]["ust"]["fiyat"]), ("yukarı", r"\*\*Yukarıda ([\d.,]*\d)", n["kilit"]["ust"] and n["kilit"]["ust"]["fiyat"]),
                             ("aşağı", r"\*\*Aşağıda ([\d.,]*\d)", n["kilit"]["alt"] and n["kilit"]["alt"]["fiyat"]), ("zararı sınırla", r"Zararı sınırla:\*\* ([\d.,]*\d)", n["kilit"]["alt"] and n["kilit"]["alt"]["fiyat"]),
                             ("ilk direnç", r"ilk direnç ([\d.,]*\d)", n["ilk_direnc"] and n["ilk_direnc"]["alt"])):
        for v in re.findall(kalip, t):
            ekle(deger is None or v != f(deger), f"{ad}: {v} yazıyor, motorda {deger}")
    if n["sebep"]:
        ekle(set(re.findall(r"Alım sebe(?:pleri|bi yok) \(?(\d)/8", t)) - {str(n["sebep"]["n"])}, "sebep sayısı iki yerde farklı")
        ekle("böyle günlerde alınan" in t, "sebep geçmişi hangi günlere ait, belli değil")      # ölçüm yalnız dört ve üstü sebep için (RAPOR_55)
        kr, d = n["kirilim"], a["sebep"]
        y = re.search(r"Direnci hacimle kırdı:\*\* \S+(?: günü)? ([\d.,]*\d) üstüne", t)
        ekle(kr and y and kr["tarih"] == d["gun"]["kirilim"] and abs(kr["seviye"] - d["yer"]["kirilim"]) <= .5 * a["okuma"]["atr"] and y[1] != f(kr["seviye"]), "aynı kırılım iki fiyatla yazıyor")
        ekle(kr and kr["hal"] in ("yalanci", "bozuldu") and y and y[1] == f(kr["seviye"]), "kırılım hem sebep hem yalancı")
    gd = n["guclu"]
    ekle(bool(gd) != ("Güçlü destek planı" in t), "güçlü destek planı kartla uyuşmuyor")
    ekle(gd and a["guclu"]["sis"], "şişmiş hissede güçlü destek planı")
    ekle(gd and any(p["kod"] != "yukari" and abs(p["tetik"] - gd["giris"]) < 1e-9 for p in plan), "aynı desteğe iki plan")
    ekle("Güçlü destek planı" in t and "Kısa trade aralığı:" in t and n["aralik"] and abs(n["aralik"]["alis"]["ust"] - gd["giris"]) < 1e-9, "aynı destek için iki ayrı çıkış")
    q = n["aralik"]
    ekle(q and plan and any(p["kod"] != "yukari" and q["alis"]["alt"] - 1e-9 <= p["tetik"] <= q["alis"]["ust"] + 1e-9 for p in plan) and "Kısa trade aralığı" in t, "aynı destek hem planda hem aralıkta")
    return out


def _is(arg) -> tuple[str, int, list[str], str]:
    s, h, e, g, gen, ek = arg
    from kurum import motor
    try:
        a = motor.analiz(h, e, None, {"guc": g}, s, genislik=gen, bist=pazar.bul(s) == "bist", **ek)
        m = sayfa(s, h, e, a)
        return s, kelime("\n".join(m)), denetle(a, m), a["karar"]["etiket"]
    except Exception as x:
        return s, 0, [f"sayfa açılmadı: {type(x).__name__}: {str(x)[:150]}"], "-"


def main() -> list:
    from concurrent.futures import ProcessPoolExecutor

    import yfinance as yf

    from kurum import liste
    from olcum import sayfa_tarama as S                                        # AppTest alt süreçte __main__'i değiştirir; işlev modül adıyla gönderilir
    t = liste.topla()
    al = lambda s: yf.Ticker(s).history(period="5y", auto_adjust=False).dropna(subset=["Close"])
    L = [(s, h, t["endeks"], t["guc"].get(s), t["genislik"], {}) for s, h in t["fiyat"].items()]
    sp = al("^GSPC")
    L += [(s, al(s), sp if pazar.bul(s) == "abd" else None, None, None, {}) for s in OTEKI]
    if "--gecmis" in sys.argv:
        import pandas as pd
        for s, h in t["fiyat"].items():
            gun = lambda i, saat: h.index[i].tz_localize(None) + pd.Timedelta(hours=saat)
            L += [(s, h.iloc[:-k], t["endeks"], t["guc"].get(s), t["genislik"], dict(simdi=gun(-k - 1, 21).to_pydatetime())) for k in (3, 8, 21, 60, 120, 250) if len(h) > k + 320]
            L.append((s, h, t["endeks"], t["guc"].get(s), t["genislik"], dict(simdi=gun(-1, 14.5).to_pydatetime(), canli=True, an=gun(-1, 14.25).tz_localize("Europe/Istanbul"))))
    with ProcessPoolExecutor(10) as ex:
        R = list(ex.map(S._is, L, chunksize=2))
    n = [k for _, k, _, _ in R if k]
    print("Kararlar:", dict(collections.Counter(e for *_, e in R)))
    print(f"{len(R)} sayfa, ortalama {sum(n) / max(1, len(n)):.0f}, en çok {max(n, default=0)} kelime; sorunlu {sum(bool(q) for _, _, q, _ in R)}")
    for s, k, q, e in R:
        for z in q:
            print(f"  {s} ({e}, {k}): {z}")
    return R


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
